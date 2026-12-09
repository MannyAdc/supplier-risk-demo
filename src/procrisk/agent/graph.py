"""Level 3 graph: route, then a sequential loop over filings (specs/001 research R1 and R6).

The router runs first: the keyword router, or the AI router when `deps.route_question` is set
(M5, specs/004-ai-router research R5). The AI router's call is logged in the route step with
its tokens and cost, and has its own call counter. The Level 2 path makes its one answer call. The two multi-filing
paths run a LangGraph StateGraph that visits one filing at a time:

    first (search, then judge) -> research (only with a spare call) -> advance -> first ...

Call caps (research R6):
- Every filing gets its first judgement before any spare call is used. A re-search runs
  only if the calls left are more than the filings not yet judged. So with 20 filings and
  a cap of 30, every filing is judged once and at most 10 are re-searched.
- If the cap is reached anyway, the filings left are "not_searched", never "no".

Errors:
- A failed search makes that filing "not_searched", and the loop goes on. Searches make
  no paid call (see Level3Deps), so this never hides a model error.
- A model error stops the question. Its failed step is logged, and the error is raised
  again with the steps so far attached as `error.trace`. Nothing is retried. LangGraph
  runs a node once when it has no retry policy [tested, LangGraph 1.2.24, 25 Nov 2026].
- CapReached from a judge call is always the run's spending cap, because the loop never
  calls the judge without a call left in the question cap. It is logged and raised again,
  so the run stops.

Every step gets a step number in order (FR-006).
"""
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from procrisk.agent import assemble, nodes, router
from procrisk.agent.budget import CallCounter


@dataclass(frozen=True)
class Level3Deps:
    """What Level 3 needs besides the question text. No field holds anything stored with a question.

    Rules for the callables:
    - `make_search` and `keyword_search` make no paid call. The question vector is made
      once, before the loop (nodes.make_search takes it ready-made).
    - `make_call` and `level2_answer` make one model call each time, with no retries. On a
      model error they raise, with the failed step attached as `error.step` when they can.
    """
    aliases: dict                  # company names, from config/companies.json
    filings: list                  # accession, ticker, fiscal_year of each filing (filings table)
    filing_texts: dict             # accession -> full filing text, for the quote check
    make_search: Callable          # question text -> search(question_text, accession)
    keyword_search: Callable       # (query, accession) -> chunks
    make_call: Callable            # CallCounter -> call(prompt), the judge model call
    level2_answer: Callable        # (question_text, CallCounter) -> (reply, step)
    # M5: question_text -> ai_router.AiDecision. None means the keyword router (the measured
    # baseline. The API's default is the AI router since M5 S11, D71). It makes one model call, with
    # its own counter, and raises on a model error only in an evaluation run (research R3, R5).
    route_question: Callable | None = None


class LoopState(TypedDict):
    findings: list
    cursor: int


def recursion_limit(n_filings: int) -> int:
    """At most three graph steps per filing (first, research, advance), plus room to spare."""
    return 3 * n_filings + 10


def run_graph(question_text: str, deps: Level3Deps, clock=time.monotonic) -> dict:
    trace: list[dict] = []

    def add(step: dict) -> None:
        trace.append({**step, "step_no": len(trace) + 1})

    try:
        return _run(question_text, deps, clock, add, trace)
    except Exception as e:
        e.trace = list(trace)
        raise


def _run(question_text, deps, clock, add, trace) -> dict:
    t0 = clock()
    inputs = {"question_text": question_text, "filings_known": len(deps.filings)}
    if deps.route_question is None:
        r = router.route(question_text, deps.aliases, deps.filings)
        who, fallback, model_path, tin, tout, cost, note = "keyword", "", "", 0, 0, 0.0, ""
        error = ""
    else:
        try:
            d = deps.route_question(question_text)
        except Exception as e:   # a model error in an evaluation run, or a spending cap: log, then stop
            add({"kind": "route", "inputs": inputs, "outputs": {"router": "ai"}, "input_tokens": 0,
                 "output_tokens": 0, "cost_usd": getattr(e, "cost_usd", 0.0), "seconds": round(clock() - t0, 3),
                 "ok": False, "error": f"{type(e).__name__}: {e}"})
            raise
        r = d.route
        who, fallback, model_path, tin, tout, cost = "ai", d.fallback, d.model_path, d.input_tokens, d.output_tokens, d.cost_usd
        error, note = d.error, d.note
    # The recorded path is the path of the route that came back (D59). A router request that was
    # sent and failed (a visitor's fallback) is logged as a failed step with its cost, so
    # count_calls counts it (PR #120 review, finding 3).
    add({"kind": "route", "inputs": inputs,
         "outputs": {"path": r.path, "reason": r.reason, "call_cap": r.call_cap, "accessions": list(r.accessions),
                     "router": who, "fallback": fallback, "model_path": model_path,
                     "tickers": list(r.tickers), "fiscal_years": list(r.years)},
         "input_tokens": tin, "output_tokens": tout, "cost_usd": cost, "seconds": round(clock() - t0, 3),
         "ok": not error, "error": error})
    result = {"path": r.path, "reason": r.reason, "accessions": list(r.accessions), "reply": None,
              "router": who, "fallback": fallback, "tickers": list(r.tickers), "fiscal_years": list(r.years)}
    if r.path == "outside":   # a year outside the 40 filings: refuse with no search and no call
        reply = assemble.outside(r, deps.filings)
        add({"kind": "refuse", "inputs": {"years": list(r.years), "tickers": list(r.tickers)},
             "outputs": {"answer": reply["answer"]}, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0,
             "seconds": 0.0, "ok": True, "error": ""})
        return {**result, "reply": reply, "quotes": [], **nodes.summarize([], trace), "steps": trace}
    if r.path not in ("level2", "two_years", "many"):
        raise ValueError(f"unknown route path {r.path!r}")   # before any search or model call
    counter = CallCounter(r.path)

    if r.path == "level2":
        try:
            reply, step = deps.level2_answer(question_text, counter)
        except Exception as e:
            if hasattr(e, "step"):
                add(e.step)
            raise
        add(step)
        return {**result, "reply": reply, **nodes.summarize([], trace), "steps": trace}

    meta = {f["accession"]: f for f in deps.filings}
    findings = [nodes.Finding(a, meta[a]["ticker"], meta[a]["fiscal_year"]) for a in r.accessions]
    search = deps.make_search(question_text)
    call = deps.make_call(counter)
    queries = nodes.research_queries(question_text, deps.aliases)

    def judge(f, chunks):
        try:
            f, step = nodes.judge_filing(question_text, f, chunks, deps.filing_texts[f.accession], call, clock)
        except Exception as e:   # a model error, or CapReached for the run cap: log, then stop
            if hasattr(e, "step"):
                add(e.step)
            raise
        add(step)
        return f

    def put(state, f):
        findings = list(state["findings"])
        findings[state["cursor"]] = f
        return {"findings": findings}

    def first(state: LoopState):
        f = state["findings"][state["cursor"]]
        if counter.left <= 0:
            return put(state, replace(f, verdict="not_searched", note="call cap reached"))
        f, chunks, step = nodes.search_filing(question_text, f, search, clock)
        add(step)
        if chunks is None:
            return put(state, f)
        return put(state, judge(f, chunks))

    def research(state: LoopState):
        f = state["findings"][state["cursor"]]
        f, chunks, step = nodes.research_filing(f, queries, deps.keyword_search, clock)
        add(step)
        if chunks:
            f = judge(f, chunks)
        return put(state, f)

    def advance(state: LoopState):
        return {"cursor": state["cursor"] + 1}

    def after_first(state: LoopState):
        f = state["findings"][state["cursor"]]
        not_yet_judged = len(state["findings"]) - state["cursor"] - 1
        return "research" if nodes.needs_research(f) and counter.left > not_yet_judged else "advance"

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
        reply, quotes = assemble.two_years(r.years, final["findings"], deps.filing_texts)
    elif r.path == "many":
        reply, quotes = assemble.many(final["findings"], deps.filing_texts)
        reply = {**reply, "answer": " ".join(x for x in (reply["answer"], assemble.no_filing(r, deps.filings), note) if x)}
    else:
        raise ValueError(f"no answer step for path {r.path!r}")
    add({"kind": "assemble", "inputs": {"verdicts": [f.verdict for f in final["findings"]]},
         "outputs": {"answer": reply["answer"], "companies": reply["companies"], "refused": reply["refused"]},
         "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0, "seconds": round(clock() - t1, 3),
         "ok": True, "error": ""})
    result = {**result, "reply": reply, "quotes": quotes}
    return {**result, **nodes.summarize(final["findings"], trace), "steps": trace}
