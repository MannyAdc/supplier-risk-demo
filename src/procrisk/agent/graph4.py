"""The Level 4 loop over filings (M6, specs/005-level3-search research R2 and R3, D74, D77).

Level 4 runs Level 3's loop over filings, with Level 3's search, judge and answer steps, and two
changes:
- First look at a filing: the first search is Level 3's hybrid search (meaning, plus Level 2's
  full-text query of the question's words), unchanged, so Level 4 differs from Level 3 only by what
  M6 adds. The judge also sees up to 4 chunks found by the exact word search for the router's terms
  (`termsearch`), with no repeats.
- Second search, after a "no" or "unclear": the next 4 term hits, plus Level 2's full-text search
  for the terms joined by "or". This search uses no query from the question's words and no
  `mention_query` (spec FR-002). With no terms, there is no second search. Each half can fail on its
  own: the other half is still used, and the failure is logged.
- A failed first search leaves the filing "not_searched", and no word search runs for it, as in
  Level 3. A failed word search is logged, and the filing is still judged on the first search.

Level 3's files are not changed: this module calls them. The router is `router4` (one call), the
call caps and the order of calls are Level 3's (research R6 of M2), and a model error stops the
question with its trace, as in Level 3.

The many-companies two-year path (task T5, research R4, D78) judges each company's two filings in
the same loop, with a call cap of 50 (`router4.CALL_CAP_MANY_TWO_YEARS`), and `assemble4` builds the
answer for the relation.

On the Level 2 path, a model's refusal can become a checked "no" (task T7, D81): when the question
text and the router both name the same one company and one year, and none of the router's words
appear anywhere in that filing's text, counted loosely. See `checked_no`.

The question's cost limit (USD 0.25 in the API) stops judging gracefully when `cost_stop` says an
error is that limit (the owner's choice A, D78): the filings not yet judged become "not_searched"
with COST_NOTE, a filing already judged once keeps that verdict, and the question still gets an
answer. Every other error, including the month and period limits and a run's limit, stops the
question as in Level 3.
"""
import time
from collections.abc import Callable
from dataclasses import dataclass, replace

from langgraph.graph import END, START, StateGraph

from procrisk import quotecheck
from procrisk import termsearch as ts
from procrisk.agent import assemble, assemble4, nodes, router4
from procrisk.agent.budget import CallCounter
from procrisk.agent.graph import LoopState, recursion_limit
from procrisk.retrieve import extract_filters

COST_NOTE = assemble4.COST_NOTE
CAP_SKIP_NOTE = "second search skipped: call cap reached"   # research R4: every such filing is logged
JUDGES = ("m6", "m7", "m9")   # M6's judge and quote check, with M7's changes (specs/006-judge-fix/plan.md), and M9's note
                              # on time and status with M7's quote check (specs/014-judge-year-check/spec.md)


# M7's one-filing note, as tested on 9 filings in D89. The judge sees one filing, so it decides only
# whether that filing mentions the topic. Code applies the years and the relation (assemble4).
JUDGE_NOTE = ("You see one filing only. Decide only whether this filing mentions what the question is about. "
              "Do not judge conditions about other years, other filings or other companies: the tool checks "
              "those itself.")

# M9's note (FR-001): a general rule on time and status, in place of JUDGE_NOTE. The prompt names the filing's fiscal year.
JUDGE_NOTE_M9 = ("You see one filing only, for the fiscal year named above. Decide only whether this filing shows what the "
                 "question is about for that fiscal year. If the question asks about an event or an action, say true only "
                 "if the filing states that it was completed during this filing's fiscal year. Say false if the filing "
                 "shows it only in another year, or only as planned, pending, agreed but not completed, proposed or under "
                 "review. If the question asks whether a topic is mentioned or discussed, a mention in this filing is "
                 "enough. Do not judge conditions about other filings or other companies: the tool checks those itself.")


def _check_judge(judge: str) -> None:
    if judge not in JUDGES:
        raise ValueError(f"judge must be one of {', '.join(JUDGES)}, not {judge!r}")


def quote_rules(judge: str):
    """The quote check for the judge: M6's, or M7's, which also joins a sentence across a page header."""
    _check_judge(judge)
    return quotecheck.check_quote if judge == "m6" else quotecheck.check_quote_m7


def judge_question(question_text: str, judge: str) -> str:
    """The question the per-filing judge gets: the question as asked, plus JUDGE_NOTE for "m7" or JUDGE_NOTE_M9 for "m9"."""
    _check_judge(judge)
    if judge == "m6":
        return question_text
    return f"{question_text}\n\n{JUDGE_NOTE_M9 if judge == 'm9' else JUDGE_NOTE}"


def judge_of(steps: list) -> str:
    """The judge a run used, from its route step. A log line from before M7 holds none: "m6"."""
    route = next((s for s in steps if s.get("kind") == "route"), {})
    return route.get("outputs", {}).get("judge", "m6")


def _add_note(old: str, new: str) -> str:
    """Keep an earlier note and add the new one (PR #148 review)."""
    return f"{old} | {new}" if old else new


def cost_sentence(n: int) -> str:
    return (f"The question's cost limit was reached, so {n} filing{'s' if n != 1 else ''} "
            f"{'were' if n != 1 else 'was'} not searched.")


class Level4Counter(CallCounter):
    """Level 3's call counter, plus the new path's cap, which lives in router4 (budget.py is frozen)."""
    def __init__(self, path: str):
        if path == "many_two_years":
            self.cap, self.used = router4.CALL_CAP_MANY_TWO_YEARS, 0
        else:
            super().__init__(path)


@dataclass(frozen=True)
class Level4Deps:
    """What Level 4 needs besides the question text. The first seven fields are as in Level3Deps.

    - `route_question` makes the router's one model call and returns a `router4.Decision4`.
    - `term_search(accession, terms)` and `fetch_chunks(ids)` make no paid call.
    """
    aliases: dict
    filings: list
    filing_texts: dict
    make_search: Callable          # question text -> search(question_text, accession)
    keyword_search: Callable       # (query, accession) -> chunks
    make_call: Callable            # CallCounter -> call(prompt), the judge model call
    level2_answer: Callable        # (question_text, CallCounter) -> (reply, step)
    route_question: Callable       # question_text -> router4.Decision4
    term_search: Callable          # (accession, terms) -> termsearch.TermSearch
    fetch_chunks: Callable         # chunk ids -> chunks, in that order
    # error -> True when it is the question's cost limit, which stops judging gracefully (D78).
    # None means every error stops the question, as in Level 3 (an evaluation run's choice).
    cost_stop: Callable | None = None
    # "m6" is the judge and quote check of M6, "m7" adds M7's changes (quote_rules, judge_question). The default is
    # "m7", since M7 passed (D128).
    judge: str = "m7"


def term_query(terms) -> str:
    """The full-text query for the second search: the terms as phrases, joined by "or".

    A double quote inside a term would split the phrase, so it becomes a space, and a term left
    empty is dropped (PR #147 review).
    """
    phrases = [" ".join(t.replace('"', " ").split()) for t in terms]
    return " or ".join(f'"{p}"' for p in phrases if p)


def checked_no(question_text, r, d, terms, reply, step, deps, clock, add) -> dict:
    """The Level 2 reply, or a checked "no" in its place (M6 task T7, the owner's choice B, D81).

    Only a refusal by the model is ever replaced: never an answer it gave, a reply in the wrong form,
    or a refusal written by code with no model call (step kind "refuse"). The check runs only when:
    - the router's reply was used, and code dropped no company or year it named
    - the route holds exactly one company and one year, and one filing matches them
    - the question text names that same company and year (`retrieve.extract_filters`), so a company
      or year the model invents cannot pick the filing
    - the router gave usable words
    Each word is then counted loosely in that filing's whole text (`termsearch.loose_count`), with no
    model call, and the step is logged. When no word appears, the reply becomes
    `assemble4.checked_no`. When one does, the refusal stays (PR #151 review).
    """
    words = ts.usable(terms)
    if not reply.get("refused") or reply.get("format_error") or step.get("kind") != "answer":
        return reply
    if d.fallback or d.dropped or not words or len(r.tickers) != 1 or len(r.years) != 1:
        return reply
    asked = extract_filters(question_text, deps.aliases)
    if list(asked.tickers) != list(r.tickers) or list(asked.fiscal_years) != list(r.years):
        return reply
    match = [f for f in deps.filings if f["ticker"] == r.tickers[0] and f["fiscal_year"] == r.years[0]]
    if len(match) != 1:
        return reply
    acc, t0 = match[0]["accession"], clock()
    counts = {w: ts.loose_count(deps.filing_texts[acc], w) for w in words}
    used = not any(counts.values())
    add(_step("checked_no", {"accession": acc, "terms": words}, {"matches": counts, "used": used}, t0, clock))
    return assemble4.checked_no(r.tickers[0], r.years[0], words) if used else reply


checked_no_used = assemble4.checked_no_used


def run_graph4(question_text: str, deps: Level4Deps, clock=time.monotonic) -> dict:
    trace: list[dict] = []

    def add(step: dict) -> None:
        trace.append({**step, "step_no": len(trace) + 1})

    try:
        return _run(question_text, deps, clock, add, trace)
    except Exception as e:
        e.trace = list(trace)
        raise


def _step(kind, inputs, outputs, t0, clock, ok=True, error=""):
    return {"kind": kind, "inputs": inputs, "outputs": outputs, "input_tokens": 0, "output_tokens": 0,
            "cost_usd": 0.0, "seconds": round(clock() - t0, 3), "ok": ok, "error": error}


def _run(question_text, deps, clock, add, trace) -> dict:
    t0 = clock()
    inputs = {"question_text": question_text, "filings_known": len(deps.filings)}
    try:
        d = deps.route_question(question_text)
    except Exception as e:   # a model error in an evaluation run, or a spending cap: log, then stop
        add({"kind": "route", "inputs": inputs, "outputs": {"router": "ai4", "judge": deps.judge}, "input_tokens": 0,
             "output_tokens": 0, "cost_usd": getattr(e, "cost_usd", 0.0), "seconds": round(clock() - t0, 3),
             "ok": False, "error": f"{type(e).__name__}: {e}"})
        raise
    r, terms = d.route, list(d.terms)
    add({"kind": "route", "inputs": inputs,
         "outputs": {"path": r.path, "reason": r.reason, "call_cap": r.call_cap, "accessions": list(r.accessions),
                     "router": d.router, "fallback": d.fallback, "model_path": d.model_path,
                     "tickers": list(r.tickers), "fiscal_years": list(r.years), "terms": terms,
                     "relation": d.relation, "judge": deps.judge},
         "input_tokens": d.input_tokens, "output_tokens": d.output_tokens, "cost_usd": d.cost_usd,
         "seconds": round(clock() - t0, 3), "ok": not d.error, "error": d.error})
    result = {"path": r.path, "reason": r.reason, "accessions": list(r.accessions), "reply": None,
              "router": d.router, "fallback": d.fallback, "tickers": list(r.tickers),
              "fiscal_years": list(r.years), "terms": terms}
    if r.path == "outside":
        reply = assemble.outside(r, deps.filings)
        add({"kind": "refuse", "inputs": {"years": list(r.years), "tickers": list(r.tickers)},
             "outputs": {"answer": reply["answer"]}, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0,
             "seconds": 0.0, "ok": True, "error": ""})
        return {**result, "reply": reply, "quotes": [], **nodes.summarize([], trace), "steps": trace}
    if r.path not in ("level2", "two_years", "many", "many_two_years"):
        raise ValueError(f"unknown route path {r.path!r}")
    result["relation"] = d.relation
    result["pairs"] = [list(p) for p in d.pairs]      # for the run log (PR #149 review)
    counter = Level4Counter(r.path)

    if r.path == "level2":
        try:
            reply, step = deps.level2_answer(question_text, counter)
        except Exception as e:
            if hasattr(e, "step"):
                add(e.step)
            raise
        add(step)
        reply = checked_no(question_text, r, d, terms, reply, step, deps, clock, add)
        return {**result, "reply": reply, **nodes.summarize([], trace), "steps": trace}

    meta = {f["accession"]: f for f in deps.filings}
    findings = [nodes.Finding(a, meta[a]["ticker"], meta[a]["fiscal_year"]) for a in r.accessions]
    search = deps.make_search(question_text)
    call = deps.make_call(counter)
    check = quote_rules(deps.judge)
    judged_question = judge_question(question_text, deps.judge)   # the per-filing judge only
    query = term_query(terms)
    hits: dict = {}      # accession -> TermSearch, or None when the word search failed
    stop = {"on": False}  # set when the question's cost limit was reached (D78)

    def judge(f, chunks):
        t1 = clock()
        try:
            f, step = nodes.judge_filing(judged_question, f, chunks, deps.filing_texts[f.accession], call, clock,
                                         check=check)
        except Exception as e:   # a model error, or a spending cap: log, then stop or stop judging
            if hasattr(e, "step"):
                add(e.step)
            if deps.cost_stop is not None and deps.cost_stop(e):
                stop["on"] = True
                add(_step("cost_stop", {"accession": f.accession}, {"reason": f"{type(e).__name__}: {e}"}, t1, clock))
                verdict = f.verdict if f.searches > 1 else "not_searched"   # a second look keeps the first verdict
                return replace(f, verdict=verdict, note=_add_note(f.note, COST_NOTE))
            raise
        add(step)
        return f

    def first_term_chunks(f):
        """Up to 4 term hits not yet shown, with a "terms" step. A failed word search is logged."""
        t1 = clock()
        step_in = {"accession": f.accession, "terms": terms}
        try:
            res = deps.term_search(f.accession, terms)
        except Exception as e:   # reported, and the filing is still judged on the first search
            hits[f.accession] = None
            add(_step("terms", step_in, {}, t1, clock, ok=False, error=f"{type(e).__name__}: {e}"))
            return []
        hits[f.accession] = res      # kept for the second search, even if the fetch below fails
        ids = ts.pick(res, ts.FIRST, exclude=f.seen)
        try:
            chunks = deps.fetch_chunks(list(ids)) if ids else []
        except Exception as e:
            add(_step("terms", step_in, {"term_hits": dict(res.term_hits), "shown": []}, t1, clock,
                      ok=False, error=f"{type(e).__name__}: {e}"))
            return []
        add(_step("terms", step_in, {"term_hits": dict(res.term_hits),
                                     "shown": [c["chunk_id"] for c in chunks]}, t1, clock))
        return chunks

    def put(state, f):
        findings = list(state["findings"])
        findings[state["cursor"]] = f
        return {"findings": findings}

    def first(state: LoopState):
        f = state["findings"][state["cursor"]]
        if stop["on"]:
            return put(state, replace(f, verdict="not_searched", note=COST_NOTE))
        if counter.left <= 0:
            return put(state, replace(f, verdict="not_searched", note="call cap reached"))
        f, chunks, step = nodes.search_filing(question_text, f, search, clock)
        add(step)
        if chunks is None:
            return put(state, f)
        extra = first_term_chunks(f) if terms else []
        if extra:
            f = replace(f, seen=f.seen + tuple(c["chunk_id"] for c in extra))
        f = judge(f, chunks + extra)
        # A filing that wants a second search but has no spare call is logged (research R4).
        not_yet_judged = len(state["findings"]) - state["cursor"] - 1
        if wants_second(f) and counter.left <= not_yet_judged:
            f = replace(f, note=_add_note(f.note, CAP_SKIP_NOTE))
            add(_step("research_skipped", {"accession": f.accession},
                      {"calls_left": counter.left, "filings_not_yet_judged": not_yet_judged}, clock(), clock))
        return put(state, f)

    def wants_second(f):
        return bool(terms) and not stop["on"] and nodes.needs_research(f)

    def research(state: LoopState):
        f = state["findings"][state["cursor"]]
        t1 = clock()
        step_in = {"accession": f.accession, "query": query}
        errors, extra, new = [], [], []
        res = hits.get(f.accession)
        ids = ts.pick(res, ts.SECOND, exclude=f.seen) if res else ()
        try:   # each half fails on its own (PR #147 review)
            extra = deps.fetch_chunks(list(ids)) if ids else []
        except Exception as e:
            errors.append(f"{type(e).__name__}: {e}")
        seen = f.seen + tuple(c["chunk_id"] for c in extra)
        try:
            new = [c for c in deps.keyword_search(query, f.accession) if c["chunk_id"] not in seen]
        except Exception as e:
            errors.append(f"{type(e).__name__}: {e}")
        chunks = extra + new
        # The second search counts as used, so it is never tried twice.
        f = replace(f, searches=2, seen=seen + tuple(c["chunk_id"] for c in new),
                    note="re-search failed" if len(errors) == 2 else f.note)
        add(_step("research", step_in, {"chunk_ids": [c["chunk_id"] for c in chunks],
                                        "term_chunk_ids": [c["chunk_id"] for c in extra], "errors": errors},
                  t1, clock, ok=not errors, error=" | ".join(errors)))
        if chunks:
            f = judge(f, chunks)
        return put(state, f)

    def advance(state: LoopState):
        return {"cursor": state["cursor"] + 1}

    def after_first(state: LoopState):
        f = state["findings"][state["cursor"]]
        not_yet_judged = len(state["findings"]) - state["cursor"] - 1
        return "research" if wants_second(f) and counter.left > not_yet_judged else "advance"

    def after_advance(state: LoopState):
        return "first" if state["cursor"] < len(state["findings"]) else END

    g = StateGraph(LoopState)
    g.add_node("first", first)
    g.add_node("research", research)
    g.add_node("advance", advance)
    g.add_edge(START, "first")
    g.add_conditional_edges("first", after_first, ["research", "advance"])
    g.add_edge("research", "advance")
    g.add_conditional_edges("advance", after_advance, ["first", END])
    final = g.compile().invoke({"findings": findings, "cursor": 0},
                               config={"recursion_limit": recursion_limit(len(findings))})
    t1 = clock()
    if r.path == "two_years":
        reply, quotes = assemble.two_years(r.years, final["findings"], deps.filing_texts, check)
    elif r.path == "many_two_years":
        reply, quotes = assemble4.many_two_years(d.relation, tuple(r.years), d.pairs, d.not_compared,
                                                 final["findings"], deps.filing_texts, check)
    else:
        reply, quotes = assemble.many(final["findings"], deps.filing_texts, check)
        reply = {**reply, "answer": " ".join(x for x in (reply["answer"], assemble.no_filing(r, deps.filings), d.note) if x)}
    stopped = sum(1 for f in final["findings"] if f.verdict == "not_searched" and COST_NOTE in f.note)
    if stopped:   # the answer says why those filings were not searched (PR #148 review)
        reply = {**reply, "answer": f"{reply['answer']} {cost_sentence(stopped)}"}
    add({"kind": "assemble", "inputs": {"verdicts": [f.verdict for f in final["findings"]]},
         "outputs": {"answer": reply["answer"], "companies": reply["companies"], "refused": reply["refused"]},
         "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "seconds": round(clock() - t1, 3),
         "ok": True, "error": ""})
    result = {**result, "reply": reply, "quotes": quotes}
    return {**result, **nodes.summarize(final["findings"], trace), "steps": trace}
