"""Level 3 wiring for scripts/run_answers.py (task T010).

- `check_filings`: the live filings table must match data/filing_list.json before any model
  call (owner's decision on the PR #14 review).
- `make_level2_answer` and `build_deps`: the real search, model and budget wiring.
- `make_ai_route`: the AI router's call through the budget, with its own counter (M5).
- `estimate_question`: a free dry-run estimate per question, from real searches and prompts.
  With the AI router it is a range and makes no call (M5).
- `level3_record` and `failed_record`: one log line per question, with the fields that
  scripts/score_answers.py reads.
"""
import hashlib
import json
import time
from dataclasses import replace

from procrisk import answer, search_text
from procrisk.agent import ai_router, level3_call, nodes, router
from procrisk.agent.budget import CallCounter, CapReached, RunCapReached
from procrisk.agent.graph import Level3Deps
from procrisk.quotecheck import check_quote

LEVEL2_MAX_TOKENS = 800    # the same output limit as Levels 0 to 2 (answer.call_model default)
CALL_KINDS = ("judge", "answer", "route")   # "route": the AI router's call (M5). The keyword router sends none.
ROUTERS = ("keyword", "ai")


def check_filings(live: list[dict], listed: list[dict]) -> list[str]:
    """Differences between the filings table and the committed list. Empty means they match.

    The list has no fiscal year, so it is taken from the report date, as
    scripts/build_chunks.py does when it loads the table.
    """
    want = {f["accession"]: (f["ticker"], int(f["report_date"][:4])) for f in listed}
    have = {f["accession"]: (f["ticker"], f["fiscal_year"]) for f in live}
    problems = [f"{a} is in data/filing_list.json but not in the filings table" for a in sorted(want.keys() - have.keys())]
    problems += [f"{a} is in the filings table but not in data/filing_list.json" for a in sorted(have.keys() - want.keys())]
    problems += [f"{a}: filings table has {have[a]}, the list gives {want[a]}"
                 for a in sorted(want.keys() & have.keys()) if want[a] != have[a]]
    return problems


def vector_key(dimensions: int, question_text: str) -> str:
    """The key of a question vector in data/processed/question_vectors.json (made by eval_retrieval.py)."""
    return f"{dimensions}:{hashlib.sha256(question_text.encode()).hexdigest()[:16]}"


CAP_ERRORS = ("CapReached:", "RunCapReached:")   # refused before any request was sent


def count_calls(steps: list[dict]) -> int:
    """Model calls in a trace.

    A judge step with no passages made no call (0 input tokens). A failed step whose
    request was sent counts as a call. A cap refusal sent nothing, so it does not count.
    """
    def is_call(s):
        if s.get("kind") not in CALL_KINDS:
            return False
        if s.get("input_tokens", 0) > 0:
            return True
        return s.get("ok") is False and not str(s.get("error", "")).startswith(CAP_ERRORS)
    return sum(1 for s in steps if is_call(s))


def make_level2_answer(conn, vector_for, dimensions, k, aliases, runtime, model_id, budget, filing_texts,
                       corpus_years: tuple | None = None, quote_checker=None):
    """The Level 2 path of Level 3: the same search, prompt and checks as Level 2, plus the cap and budget.

    Two differences from Level 2 (task T016, User Story 4):
    - No excerpts found: refuse with no call. The answer prompt would ask the model to use its
      own knowledge, which is a guess.
    - The model refuses: the answer also names the filings the excerpts came from.
    corpus_years (first, last) adds a sentence on the years the 40 filings cover.
    quote_checker (reply, chunks by id, filing texts) -> quotes: the API passes the bounded check of
    Levels 0 to 2 (at most 10 quotes, one cleaned copy per filing, specs/011-api-guards-every-level).
    With None, every quote is checked as before, so evaluation runs do not change.
    """
    def level2_answer(question_text: str, counter):
        t0 = time.monotonic()
        chunks, filters = search_text.level2_text(conn, question_text, vector_for(question_text), dimensions, k, aliases,
                                                  exact=True)
        if not chunks:
            scope = (f"companies: {', '.join(filters.tickers) or 'any'}; "
                     f"fiscal years: {', '.join(str(y) for y in filters.fiscal_years) or 'any'}")
            text = f"No excerpts matched this question in the filings searched ({scope})."
            if corpus_years:
                text += f" The 40 filings cover fiscal {corpus_years[0]} to {corpus_years[1]}."
            text = router.why_no_filing(conn, filters) or text
            reply = {"answer": text,
                     "value": None, "companies": [], "quotes": [], "refused": True, "format_error": False}
            step = {"kind": "refuse", "inputs": {"filters": scope}, "outputs": {"answer": reply["answer"]},
                    "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0,
                    "seconds": round(time.monotonic() - t0, 3), "ok": True, "error": ""}
            return reply, step
        prompt = answer.build_prompt(question_text, chunks)
        ids = [c["chunk_id"] for c in chunks]
        call = nodes.make_call(runtime, model_id, budget, counter, max_tokens=LEVEL2_MAX_TOKENS,
                               system=answer.SYSTEM)
        try:
            res = call(prompt)
        except Exception as e:
            e.step = {"kind": "answer", "inputs": {"chunk_ids": ids}, "outputs": {}, "input_tokens": 0,
                      "output_tokens": 0, "cost_usd": 0.0, "seconds": round(time.monotonic() - t0, 3),
                      "ok": False, "error": f"{type(e).__name__}: {e}"}
            raise
        reply = answer.parse_reply(res["text"])
        if reply.get("refused"):
            searched = sorted({(c["ticker"], c["fiscal_year"]) for c in chunks})
            names = ", ".join(f"{t} fiscal {y}" for t, y in searched)
            reply = {**reply, "answer": f"{str(reply.get('answer') or '').strip()} Excerpts came from: {names}.".strip()}
        # Each quote is checked in the filing of the chunk it cites.
        by_id = {c["chunk_id"]: c for c in chunks}
        quotes = (answer.check_quotes(reply, by_id, filing_texts, check_quote) if quote_checker is None
                  else quote_checker(reply, by_id, filing_texts))
        step = {"kind": "answer", "inputs": {"chunk_ids": ids},
                "outputs": {"retrieved": ids, "quotes": quotes, "raw": res["text"],
                            "refused": bool(reply.get("refused")), "format_error": bool(reply.get("format_error"))},
                "input_tokens": res["input_tokens"], "output_tokens": res["output_tokens"],
                "cost_usd": res["cost_usd"], "seconds": round(time.monotonic() - t0, 3), "ok": True, "error": ""}
        return reply, step
    return level2_answer


def make_ai_route(runtime, model_id, budget, aliases, filings, on_error: str):
    """The AI router for one question at a time (M5, specs/004-ai-router research R5).

    Each question gets its own router counter of one call, apart from the path's call cap. The
    call reserves its worst case in the budget first, as every other call does, so it counts
    against the run cap (or, in the API, the per-question, per-switch-on and per-month limits).
    A budget refusal is raised, never turned into a fallback.

    A request that was sent and then failed (a time-out, say) costs its worst case in the
    budget, because no tokens are recorded. That cost and the error are kept: in the decision
    for a visitor's fallback, and on the exception (`cost_usd`) when the error stops a run
    (PR #120 review, finding 3).
    """
    def route_question(question_text: str):
        counter = CallCounter("route")
        priced = {}

        def call(system, prompt):
            if counter.left <= 0:
                raise CapReached(f"router call cap of {counter.cap} reached for this question")
            worst_input = len(system) + len(prompt)
            with budget.reserve(model_id, worst_input, ai_router.MAX_TOKENS) as r:
                counter.take()
                try:
                    res = answer.call_model(runtime, model_id, prompt, max_tokens=ai_router.MAX_TOKENS, system=system)
                except Exception as e:
                    priced["usd"] = budget.cost_micro(model_id, worst_input, ai_router.MAX_TOKENS) / 1_000_000
                    priced["error"] = f"{type(e).__name__}: {e}"
                    raise
                r.record(res["input_tokens"], res["output_tokens"])
                priced["usd"] = budget.cost_micro(model_id, res["input_tokens"], res["output_tokens"]) / 1_000_000
            return res

        try:
            d = ai_router.ai_route(question_text, aliases, filings, call, on_error=on_error)
        except Exception as e:
            if not hasattr(e, "cost_usd"):
                e.cost_usd = priced.get("usd", 0.0)
            raise
        return replace(d, cost_usd=priced.get("usd", 0.0), error=priced.get("error", ""))
    return route_question


def build_deps(conn, vector_for, dimensions, k, aliases, filings, filing_texts, runtime, model_id, budget,
               router_name: str = "keyword", on_error: str = "fallback", quote_checker=None):
    """Level 3's dependencies. `router_name` is "keyword" (the measured baseline, this function's
    default for the evaluation scripts) or "ai" (the API's default since M5 S11, D71). `on_error` is
    "fallback" for a visitor and "raise" for an evaluation run (research R3). `quote_checker` goes to
    the Level 2 path (make_level2_answer): the API's bounded check, or None in an evaluation run."""
    if router_name not in ROUTERS:
        raise ValueError(f"unknown router {router_name!r}")
    route_question = (make_ai_route(runtime, model_id, budget, aliases, filings, on_error)
                      if router_name == "ai" else None)
    return Level3Deps(
        aliases=aliases, filings=filings, filing_texts=filing_texts,
        make_search=lambda question_text: nodes.make_search(conn, vector_for(question_text), dimensions, k, aliases),
        keyword_search=nodes.make_keyword_search(conn, k),
        make_call=lambda counter: nodes.make_call(runtime, model_id, budget, counter),
        level2_answer=make_level2_answer(conn, vector_for, dimensions, k, aliases, runtime, model_id, budget,
                                         filing_texts, corpus_years=(min(f["fiscal_year"] for f in filings),
                                                                     max(f["fiscal_year"] for f in filings)),
                                         quote_checker=quote_checker),
        route_question=route_question,
    )


def estimate_question(question_text, aliases, filings, search, level2_prompt, router_name: str = "keyword") -> dict:
    """Tokens for one question, from real searches and prompts (characters / 4). No model call.

    first: one judgement per filing (or the one Level 2 call). max: the question's call cap,
    with every extra call as large as the largest judge prompt. Output tokens are the upper
    limit per call, not a typical reply.

    With the AI router the path is not known without a paid call, so the estimate is a range
    (path "ai_range", research R5): "first" is the low end, the Level 2 path, and "max" is the
    high end, the many-companies path at its cap. Both add the router call.
    """
    if router_name == "ai":
        tokens = (len(ai_router.SYSTEM) + len(ai_router.build_prompt(question_text, aliases, filings))) // 4
        low = _estimate_route(router.build_route("level2", (), (), filings), question_text, filings, search,
                              level2_prompt)
        high = _estimate_route(router.build_route("many", (), (), filings), question_text, filings, search,
                               level2_prompt)
        return {"path": "ai_range", "first_calls": low["first_calls"] + 1, "max_calls": high["max_calls"] + 1,
                "first_input_tokens": low["first_input_tokens"] + tokens,
                "max_input_tokens": high["max_input_tokens"] + tokens,
                "first_output_tokens": low["first_output_tokens"] + ai_router.MAX_TOKENS,
                "max_output_tokens": high["max_output_tokens"] + ai_router.MAX_TOKENS}
    return _estimate_route(router.route(question_text, aliases, filings), question_text, filings, search,
                           level2_prompt)


def _estimate_route(r, question_text, filings, search, level2_prompt) -> dict:
    if r.path == "level2":
        tokens = (len(answer.SYSTEM) + len(level2_prompt(question_text))) // 4
        return {"path": r.path, "first_calls": 1, "max_calls": 1, "first_input_tokens": tokens,
                "max_input_tokens": tokens, "first_output_tokens": LEVEL2_MAX_TOKENS,
                "max_output_tokens": LEVEL2_MAX_TOKENS}
    meta = {f["accession"]: f for f in filings}
    sizes = []
    for a in r.accessions:
        f = nodes.Finding(a, meta[a]["ticker"], meta[a]["fiscal_year"])
        sizes.append(len(nodes.JUDGE_SYSTEM) + len(nodes.judge_prompt(question_text, f, search(question_text, a))))
    first = sum(sizes) // 4
    extra = max(0, r.call_cap - len(sizes)) * (max(sizes, default=0) // 4)
    max_calls = max(r.call_cap, len(sizes))
    return {"path": r.path, "first_calls": len(sizes), "max_calls": max_calls, "first_input_tokens": first,
            "max_input_tokens": first + extra, "first_output_tokens": len(sizes) * nodes.JUDGE_MAX_TOKENS,
            "max_output_tokens": max_calls * nodes.JUDGE_MAX_TOKENS}


PATHS = ("outside", "level2", "two_years", "many", "ai_range")


def estimate_table(totals: dict, price: dict) -> tuple[list[dict], dict]:
    """Rows per path and a total row, priced in USD from tokens per million."""
    def usd(tin, tout):
        return tin * price["input_per_million"] / 1e6 + tout * price["output_per_million"] / 1e6

    rows = [{"path": p, "questions": totals[p]["questions"], "first_calls": totals[p]["first_calls"],
             "max_calls": totals[p]["max_calls"],
             "usd_first": usd(totals[p]["first_input_tokens"], totals[p]["first_output_tokens"]),
             "usd_max": usd(totals[p]["max_input_tokens"], totals[p]["max_output_tokens"])}
            for p in PATHS if p in totals]
    total = {"path": "total"}
    for key in ("questions", "first_calls", "max_calls", "usd_first", "usd_max"):
        total[key] = sum(r[key] for r in rows)
    return rows, total


def run_questions(questions, deps, route_cap, max_calls, write, model_id, dimensions, k, call_fn=level3_call,
                  clock=time.monotonic):
    """Level 3 over the questions, one log line each. Returns (exit code, model calls, note).

    Exit codes: 0 all done, 1 stopped by an error or the run cap (the question is logged as
    failed), 2 stopped early before a question whose call cap could pass max_calls.
    Only qid, qtype and the question text reach Level 3 (call_fn is level3_call; tests pass a fake).
    """
    calls = 0
    for q in questions:
        cap = route_cap(q["question"])
        if calls + cap > max_calls:
            return 2, calls, f"stopped early before {q['qid']}: its call cap ({cap}) could pass --max-calls {max_calls}"
        t0 = clock()
        try:
            call = call_fn(q, deps=deps)
        except Exception as e:   # a model error or the run cap: log the question as failed, then stop
            rec = failed_record(q["qid"], q["qtype"], e, getattr(e, "trace", []), model_id, dimensions, k)
            write(json.dumps(rec) + "\n")
            why = "the run cap" if isinstance(e, RunCapReached) else "an error"
            return 1, calls + rec["calls"], f"stopped at {q['qid']} by {why}: {rec['error']}"
        rec = level3_record(call, model_id, dimensions, k, clock() - t0)
        write(json.dumps(rec) + "\n")
        calls += rec["calls"]
    return 0, calls, ""


def _answer_step(steps):
    return next((s for s in steps if s.get("kind") == "answer"), None)


def level3_record(call, model_id: str, dimensions: int, k: int, seconds: float) -> dict:
    """One log line for a question that finished.

    Quotes come from the Level 2 answer step, or from the assembled answer of a multi-filing
    path (tasks T012 and T014).
    """
    r = call.result
    ans = _answer_step(r["steps"])
    return {
        "qid": call.qid, "qtype": call.qtype, "level": 3, "model": model_id, "dims": dimensions, "k": k,
        "one_company_text": search_text.LIMIT,
        "path": r["path"], "reason": r["reason"], "accessions": r["accessions"],
        "router": r.get("router", "keyword"), "fallback": r.get("fallback", ""),
        "reply": r["reply"] if r["reply"] is not None else {},
        "quotes": ans["outputs"]["quotes"] if ans else r.get("quotes", []),
        "retrieved": ans["outputs"]["retrieved"] if ans else [],
        "filings_searched": r["filings_searched"], "steps": r["steps"], "step_count": r["step_count"],
        "calls": count_calls(r["steps"]), "cost_usd": r["cost_usd"],
        "input_tokens": sum(s.get("input_tokens", 0) for s in r["steps"]),
        "output_tokens": sum(s.get("output_tokens", 0) for s in r["steps"]),
        "seconds": round(seconds, 2), "failed": False,
    }


def failed_record(qid, qtype, error, trace, model_id, dimensions, k) -> dict:
    """One log line for a question stopped by an error. The run stops after it."""
    return {
        "qid": qid, "qtype": qtype, "level": 3, "model": model_id, "dims": dimensions, "k": k,
        "one_company_text": search_text.LIMIT,
        "reply": {}, "quotes": [], "steps": trace, "calls": count_calls(trace),
        "cost_usd": round(sum(s.get("cost_usd", 0.0) for s in trace), 6),
        "input_tokens": sum(s.get("input_tokens", 0) for s in trace),
        "output_tokens": sum(s.get("output_tokens", 0) for s in trace),
        "failed": True, "error": f"{type(error).__name__}: {error}",
    }
