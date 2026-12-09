"""Level 3 node functions (specs/001 research R4 to R6, data model).

Each function does one step for one filing and returns a step record (FR-006). The graph
(task T009) decides the order. Every function gets the question text only (FR-011), plus
the filing it works on.

Verdicts for one filing:
- "yes": the model says the filing mentions it, and its quote passes the quote check.
- "no": the model says it does not, or the search found no passages.
- "unclear": the reply was not in the asked form, or the model said yes but its quote
  failed the check. It is never counted as "no" or "yes".
- "not_searched": the search failed, or a cap was reached first. It is never counted as "no".

The answer for each path is built later (tasks T012 and T014). This module gives the
common parts: a summary of the findings, and a refusal that names the filings.
"""
import re
import time
from dataclasses import dataclass, replace

from procrisk import answer, quotecheck, retrieve
from procrisk.agent.budget import CapReached
from procrisk.quotecheck import check_quote

JUDGE_MAX_TOKENS = 400

JUDGE_SYSTEM = (
    "You check excerpts from one SEC 10-K filing against a question. "
    "You explain what the filing says. You never give investment advice, price targets or "
    "recommendations to buy, sell or hold.\n"
    "Decide whether the excerpts show that this one filing mentions what the question asks about.\n"
    "Reply with one JSON object and nothing else:\n"
    '{"mentions": true or false,\n'
    ' "chunk_id": "id of the excerpt that shows it", or null,\n'
    ' "quote": "words copied exactly from that excerpt", or ""}\n'
    "Say true only if an excerpt states it. Copy the quote word for word from one excerpt. "
    "Copy a full clause of at least 25 characters, not a single word."
)

MENTION = re.compile(r"\bmentions?\s+(.+?)\s+in\s+(?:their|its)\b", re.I)


@dataclass(frozen=True)
class Finding:
    accession: str
    ticker: str
    fiscal_year: int
    verdict: str = "not_searched"
    quote: str = ""
    chunk_id: str = ""
    searches: int = 0
    note: str = ""
    seen: tuple = ()          # chunk ids already shown for this filing


def _step(kind, inputs, outputs, t0, clock, ok=True, error="", input_tokens=0, output_tokens=0, cost_usd=0.0):
    return {"kind": kind, "inputs": inputs, "outputs": outputs, "input_tokens": input_tokens,
            "output_tokens": output_tokens, "cost_usd": cost_usd, "seconds": round(clock() - t0, 3),
            "ok": ok, "error": error}


# --- search ---------------------------------------------------------------------------

def search_filing(question_text: str, finding: Finding, search, clock=time.monotonic):
    """First search of one filing. On an error the filing stays "not_searched"."""
    t0 = clock()
    try:
        chunks = search(question_text, finding.accession)
    except Exception as e:   # a failed search is reported, never counted as "no"
        return finding, None, _step("search", {"accession": finding.accession}, {}, t0, clock,
                                    ok=False, error=f"{type(e).__name__}: {e}")
    ids = tuple(c["chunk_id"] for c in chunks)
    finding = replace(finding, searches=1, seen=ids)
    return finding, chunks, _step("search", {"accession": finding.accession}, {"chunk_ids": list(ids)}, t0, clock)


def mention_query(question_text: str) -> str | None:
    """A full-text query for the term the question asks about, built by code (no model).

    "mention X in their ..." gives X as a phrase. "or" in X, and a short note in brackets,
    give more phrases. A bracket note with commas is a description, so it is left out.
    """
    m = MENTION.search(question_text)
    if not m:
        return None
    term = re.sub(r"^the term\s+", "", m.group(1).strip(), flags=re.I)
    bracket = re.search(r"\(([^)]*)\)", term)
    alternatives = re.split(r"\s+or\s+", re.sub(r"\s*\([^)]*\)", "", term).strip())
    if bracket and "," not in bracket.group(1):
        alternatives += re.split(r"\s+or\s+", bracket.group(1))
    cleaned = []
    for a in alternatives:
        a = re.sub(r"^(?:a|an|the)\s+", "", a.strip().strip("\"“”").strip(), flags=re.I)
        if a and a not in cleaned:
            cleaned.append(a)
    return " or ".join(f'"{a}"' for a in cleaned) if cleaned else None


def research_queries(question_text: str, aliases: dict) -> list[str]:
    """Queries for the one re-search: the term first, then the Level 2 keyword words."""
    out = [q for q in (mention_query(question_text), retrieve._keyword_query(question_text, aliases)) if q]
    return list(dict.fromkeys(out))


def research_filing(finding: Finding, queries: list[str], keyword_search, clock=time.monotonic):
    """The one re-search of a filing: keyword queries in order, until one finds unseen chunks.

    No model call. On an error the filing keeps its first verdict, and the re-search still
    counts as used, so it is never tried twice.
    """
    t0 = clock()
    tried, new = [], []
    try:
        for q in queries:
            tried.append(q)
            new = [c for c in keyword_search(q, finding.accession) if c["chunk_id"] not in finding.seen]
            if new:
                break
    except Exception as e:
        return replace(finding, searches=2, note="re-search failed"), None, _step(
            "research", {"accession": finding.accession, "queries": tried}, {}, t0, clock,
            ok=False, error=f"{type(e).__name__}: {e}")
    ids = tuple(c["chunk_id"] for c in new)
    finding = replace(finding, searches=2, seen=finding.seen + ids)
    return finding, new, _step("research", {"accession": finding.accession, "queries": tried},
                               {"chunk_ids": list(ids)}, t0, clock)


def needs_research(finding: Finding) -> bool:
    return finding.verdict in ("no", "unclear") and finding.searches == 1


# --- judge ----------------------------------------------------------------------------

def judge_prompt(question_text: str, finding: Finding, chunks: list[dict]) -> str:
    head = f"Filing: {finding.ticker} 10-K for fiscal year {finding.fiscal_year} (accession {finding.accession}).\n\n"
    return head + answer.build_prompt(question_text, chunks)


RAW_LOG_CHARS = 500   # how much of a rejected reply or quote is kept in the log


def clean_chunk_id(written: str) -> str:
    """The chunk id the model meant, when it copied more of the excerpt label (D25).

    The label is "[chunk_id: <id> | <ticker> | fiscal year <year> | Item <item>]". The model
    sometimes copies all of it. Only the part before the first "|" is the id. The id must still
    be one of the excerpts given, so this cannot let in a chunk the model was not shown.
    """
    s = written.strip().strip("[]").strip()
    if s.lower().startswith("chunk_id:"):
        s = s[len("chunk_id:"):].strip().strip("[]")   # also "chunk_id: [<id>]"
    return s.split("|", 1)[0].strip()


def _rejection_reason(chunk_given: bool, in_filing, in_chunk: str | None, quote: str = "") -> str:
    """Why a "yes" was not used, in plain words for the log. in_filing is a QuoteResult."""
    if not chunk_given:
        return "cited chunk was not among the excerpts"
    if in_filing.status == "too_short":
        return quotecheck.too_short_reason(quote) or f"quote too short (under {quotecheck.MIN_CHARS} characters)"
    if not in_filing.found:
        return "quote not found in the filing"
    return "quote is in the filing but not in the cited chunk"


def _merge(old: str, new: str) -> str:
    """A second judgement can add a "yes", but never turns "unclear" into "no"."""
    if new == "yes" or old not in ("unclear", "no"):
        return new
    return "unclear" if "unclear" in (old, new) else "no"


def judge_filing(question_text: str, finding: Finding, chunks: list[dict], filing_text: str, call,
                 clock=time.monotonic, check=check_quote):
    """One model call: does this filing mention it?

    A "yes" needs a quote that passes the quote check in the filing and is also inside the
    chunk it cites, so the model cannot quote text it was not shown. A model error is
    raised again, with a failed step attached as `error.step`, so the run stops and the
    trace keeps the step.

    `check` is Level 4's M7 quote check (quotecheck.check_quote_m7). Its default keeps the
    old rule, which Level 3 uses.
    """
    t0 = clock()
    inputs = {"accession": finding.accession, "chunk_ids": sorted(c["chunk_id"] for c in chunks)}
    if not chunks:
        f = replace(finding, verdict=_merge(finding.verdict, "no") if finding.searches > 1 else "no",
                    note=finding.note or "no passages found")
        return f, _step("judge", inputs, {"verdict": "no", "final_verdict": f.verdict}, t0, clock)

    try:
        res = call(judge_prompt(question_text, finding, chunks))
    except Exception as e:
        e.step = _step("judge", inputs, {}, t0, clock, ok=False, error=f"{type(e).__name__}: {e}")
        raise
    reply = answer.parse_reply(res["text"])
    by_id = {c["chunk_id"]: c for c in chunks}
    quote, cid, note = "", "", ""
    rejected = {}   # extra trace fields: a reply that is not used (D24), or a chunk id that was cleaned (D25)
    if reply.get("format_error") or not isinstance(reply.get("mentions"), bool):
        verdict, note = "unclear", "reply not in the asked form"
        rejected = {"raw": res["text"][:RAW_LOG_CHARS]}
    elif not reply["mentions"]:
        verdict = "no"
    else:
        q, written = str(reply.get("quote") or ""), str(reply.get("chunk_id") or "")
        c = clean_chunk_id(written)
        in_filing = check(q, filing_text)
        in_chunk = check(q, by_id[c]["text"]) if c in by_id else None
        if in_chunk is not None and in_filing.found and in_chunk.found:
            verdict, quote, cid = "yes", q, c
            if written != c:   # the id was cleaned: keep what the model wrote, for the trace
                rejected = {"model_chunk_id": written[:RAW_LOG_CHARS]}
        else:
            verdict, note = "unclear", "the model said yes, but its quote failed the quote check"
            chunk_status = in_chunk.status if in_chunk is not None else None
            rejected = {"model_quote": q[:RAW_LOG_CHARS], "model_chunk_id": written[:RAW_LOG_CHARS],
                        "filing_check": in_filing.status,
                        "chunk_check": chunk_status,
                        "reason": _rejection_reason(in_chunk is not None, in_filing, chunk_status, q)}

    merged = _merge(finding.verdict, verdict) if finding.searches > 1 else verdict
    if merged == "yes":
        f = replace(finding, verdict="yes", quote=quote, chunk_id=cid, note="")
    else:
        f = replace(finding, verdict=merged, note=note or finding.note)
    step = _step("judge", inputs,
                 {"verdict": verdict, "final_verdict": merged, "chunk_id": cid, "quote": quote, "note": note,
                  **rejected},
                 t0, clock, input_tokens=res["input_tokens"], output_tokens=res["output_tokens"],
                 cost_usd=res["cost_usd"])
    return f, step


# --- summary and refusal --------------------------------------------------------------

def summarize(findings: list[Finding], steps: list[dict]) -> dict:
    return {
        "filings_searched": [{"accession": f.accession, "ticker": f.ticker, "fiscal_year": f.fiscal_year,
                              "verdict": f.verdict, "quote": f.quote, "chunk_id": f.chunk_id,
                              "searches": f.searches, "note": f.note} for f in findings],
        "step_count": len(steps),
        "cost_usd": round(sum(s.get("cost_usd", 0.0) for s in steps), 6),
    }


def refuse(findings: list[Finding]) -> dict:
    """A refusal that names every filing by what happened to it (FR-004)."""
    def names(fs):
        return ", ".join(f"{f.ticker} fiscal {f.fiscal_year}" for f in fs)

    text = "The excerpts found do not answer this question."
    for label, verdict in (("No mention found in", "no"), ("Unclear", "unclear"), ("Not searched", "not_searched")):
        group = [f for f in findings if f.verdict == verdict]
        if group:
            text += f" {label}: {names(group)}."
    return {"answer": text, "value": None, "companies": [], "quotes": [], "refused": True, "format_error": False}


# --- wiring to the real model and database --------------------------------------------

def make_call(runtime, model_id: str, budget, counter, max_tokens: int = JUDGE_MAX_TOKENS,
              system: str = JUDGE_SYSTEM):
    """A model call that takes one from the question's call cap and goes through the run budget.

    The default is the judge prompt. The Level 2 path passes the answer prompt.

    Order: check the call cap, reserve the worst case in the budget, then take the call. So a
    budget refusal never uses up a call. The worst case counts 1 character per input token,
    which is more than any text needs, and the full output limit.
    """
    def call(prompt: str) -> dict:
        if counter.left <= 0:
            raise CapReached(f"call cap of {counter.cap} reached for this question")
        worst_input = len(system) + len(prompt)
        with budget.reserve(model_id, worst_input, max_tokens) as r:
            counter.take()
            res = answer.call_model(runtime, model_id, prompt, max_tokens=max_tokens, system=system)
            r.record(res["input_tokens"], res["output_tokens"])
        res["cost_usd"] = budget.cost_micro(model_id, res["input_tokens"], res["output_tokens"]) / 1_000_000
        return res
    return call


def make_search(conn, qvec: str, dimensions: int, k: int, aliases: dict):
    """Level 2 search limited to one filing. The question vector is made once and reused."""
    def search(question_text: str, accession: str) -> list[dict]:
        chunks, _ = retrieve.level2(conn, question_text, qvec, dimensions, k, aliases, exact=True,
                                    corpus=[accession])
        return chunks
    return search


def make_keyword_search(conn, k: int):
    def keyword_search(query: str, accession: str) -> list[dict]:
        return retrieve.keyword_search(conn, query, k, retrieve.Filters(accessions=[accession]))
    return keyword_search
