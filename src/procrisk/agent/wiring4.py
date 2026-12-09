"""Level 4 wired to the model, the database and the budget (M6 task T6a, D74, D78, D79).

Level 3's wiring (`wiring.py`) is frozen, so Level 4 has its own. It reuses Level 3's searches, its
Level 2 answer and its judge call unchanged, and adds:
- `make_route4`: router4's one call, priced and counted like Level 3's AI router call
- `build_deps4`: graph4's dependencies, with the word search and the fetch on the database
- `api_cost_stop`: the API's rule for the graceful stop (D78): only the exact question limit
- `estimate4` and `estimate_table4`: the free cost estimate (a range, as for Level 3's AI router)
- `run_questions4`: an evaluation run that logs level 4, with the terms and the relation

FR-011 as in Level 3: only the question text reaches the router, the searches and the prompts.
"""
import json
import os
import time
from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import Any

from procrisk import answer, termsearch
from procrisk.agent import graph4, nodes, router4, wiring
from procrisk.agent.budget import CallCounter, CapReached, RunCapReached

MAX_CHUNK_CHARS = 3000   # the largest chunk in the corpus (D78) [tested: data/processed/chunks.jsonl]
LABEL_CHARS = 100        # the label the judge prompt puts before each chunk (chunk id, ticker, year, item)
PATH = "level4_range"
QUESTION_CAP_USD = 0.25  # the API's Level 3 and 4 question limit (api.API_LEVEL3_CAP_USD), held in runs too


class QuestionCapReached(RunCapReached):
    """A call could pass the question's limit in an evaluation run. Its own class, so the run's
    limit (the exact RunCapReached) still stops the run (PR #149 review, D79)."""


class QuestionBudget:
    """One question's limit on top of the run's budget, for evaluation runs (SC-004, FR-005, D79).

    Each call is checked against the question's own spending first, then reserved in the run's
    budget as before. The run's cap and its errors are unchanged. budget.py is frozen, so this
    wraps it instead.
    """
    def __init__(self, inner, cap_usd: float):
        self.inner, self._cap, self._spent = inner, round(cap_usd * 1_000_000), 0

    @property
    def spent_usd(self) -> float:
        return self._spent / 1_000_000

    @contextmanager
    def reserve(self, model: str, worst_input: int, worst_output: int):
        worst = self.inner.cost_micro(model, worst_input, worst_output)
        if self._spent + worst > self._cap:
            raise QuestionCapReached(f"a {model} call could pass the question cap of USD {self._cap / 1e6:.2f} "
                                     f"(spent USD {self.spent_usd:.6f})")
        before = self.inner.spent_usd
        try:
            with self.inner.reserve(model, worst_input, worst_output) as r:
                yield r
        finally:
            self._spent += round((self.inner.spent_usd - before) * 1_000_000)

    def __getattr__(self, name):
        return getattr(self.inner, name)


def run_cost_stop(e: Exception) -> bool:
    """In an evaluation run, only the question's limit stops judging gracefully (D79)."""
    return type(e) is QuestionCapReached


def make_route4(runtime, model_id, budget, aliases, filings, on_error: str):
    """router4's one call per question, through the budget, with its own counter of one call.

    As in Level 3 (`wiring.make_ai_route`): a budget refusal is raised, never turned into a
    fallback, and a request that was sent and failed keeps its worst-case cost and its error.
    """
    def route_question(question_text: str):
        counter = CallCounter("route")
        priced = {}

        def call(system, prompt):
            if counter.left <= 0:
                raise CapReached(f"router call cap of {counter.cap} reached for this question")
            worst_input = len(system) + len(prompt)
            with budget.reserve(model_id, worst_input, router4.MAX_TOKENS) as r:
                counter.take()
                try:
                    res = answer.call_model(runtime, model_id, prompt, max_tokens=router4.MAX_TOKENS, system=system)
                except Exception as e:
                    priced["usd"] = budget.cost_micro(model_id, worst_input, router4.MAX_TOKENS) / 1_000_000
                    priced["error"] = f"{type(e).__name__}: {e}"
                    raise
                r.record(res["input_tokens"], res["output_tokens"])
                priced["usd"] = budget.cost_micro(model_id, res["input_tokens"], res["output_tokens"]) / 1_000_000
            return res

        try:
            d = router4.ai_route4(question_text, aliases, filings, call, on_error=on_error)
        except Exception as e:
            if not hasattr(e, "cost_usd"):
                e.cost_usd = priced.get("usd", 0.0)
            raise
        return replace(d, cost_usd=priced.get("usd", 0.0), error=priced.get("error", ""))
    return route_question


def api_cost_stop(e: Exception) -> bool:
    """True only for the question's cost limit in the API (D78). The month, period and time limits
    are subclasses of RunCapReached, so they still stop the question."""
    return type(e) is RunCapReached


def level4_judge(environ=None) -> str:
    """The LEVEL4_JUDGE setting for an evaluation run: "m7" (the default since M7 passed, M7's judge note and
    quote check), "m9" (M9's note on time and status, specs/014-judge-year-check) or "m6" (the judge and quote check of M6). Any other value stops the run. The API does not
    read it and follows build_deps4's default, "m7" (D128)."""
    env = os.environ if environ is None else environ
    value = (env.get("LEVEL4_JUDGE") or "").strip() or "m7"
    if value not in graph4.JUDGES:
        raise ValueError(f"LEVEL4_JUDGE must be one of {', '.join(graph4.JUDGES)}, not {value!r}")
    return value


def build_deps4(conn, vector_for, dimensions, k, aliases, filings, filing_texts, runtime, model_id, budget,
                on_error: str = "fallback", cost_stop=None, judge: str = "m7", quote_checker=None):
    """graph4's dependencies. `on_error` is "fallback" for a visitor and "raise" for an evaluation
    run. `cost_stop` is `api_cost_stop` in the API and None in an evaluation run (D78). `judge` is
    "m7" (the default since M7 passed, D128) or "m6" (the judge of M6, see level4_judge).
    `quote_checker` goes to the Level 2 path, as in wiring.build_deps."""
    return graph4.Level4Deps(
        aliases=aliases, filings=filings, filing_texts=filing_texts,
        make_search=lambda question_text: nodes.make_search(conn, vector_for(question_text), dimensions, k, aliases),
        keyword_search=nodes.make_keyword_search(conn, k),
        make_call=lambda counter: nodes.make_call(runtime, model_id, budget, counter),
        level2_answer=wiring.make_level2_answer(conn, vector_for, dimensions, k, aliases, runtime, model_id, budget,
                                                filing_texts, corpus_years=(min(f["fiscal_year"] for f in filings),
                                                                            max(f["fiscal_year"] for f in filings)),
                                                quote_checker=quote_checker),
        route_question=make_route4(runtime, model_id, budget, aliases, filings, on_error),
        term_search=lambda accession, terms: termsearch.search(conn, accession, terms),
        fetch_chunks=lambda ids: termsearch.fetch(conn, ids),
        cost_stop=cost_stop,
        judge=judge,
    )


def estimate4(question_text, aliases, filings, search, level2_prompt, k: int = 8) -> dict:
    """Tokens for one question at Level 4 (characters / 4). No model call.

    The path is not known without the router's paid call, so the estimate is a range, as for Level
    3's AI router. Both ends add the router call, and output tokens are the limit per call.
    - The low end is the Level 2 path, from the real Level 2 prompt. It is not a floor: a refused
      question costs only the router call, and a "which companies" question likely costs far more.
    - The high end is a true upper bound before the question limit: the call cap of 50 (the largest of
      any path), with every judge call seeing k chunks plus 4 term hits, all of the largest chunk size
      with their labels (PR #149 review). A second look sees up to 4 new term hits and k keyword
      chunks, so the first search's real chunks (`search`) cannot bound it, and `search` is not used.
    The question limit (USD 0.25, QUESTION_CAP_USD) then stops a question earlier (D78, D79).
    """
    router_tokens = (len(router4.SYSTEM) + len(router4.build_prompt(question_text, aliases, filings))) // 4
    low = (len(answer.SYSTEM) + len(level2_prompt(question_text))) // 4
    sample = nodes.Finding(filings[0]["accession"], filings[0]["ticker"], filings[0]["fiscal_year"])
    head = len(nodes.judge_prompt(question_text, sample, []))
    per_call = (len(nodes.JUDGE_SYSTEM) + head
                + (k + max(termsearch.FIRST, termsearch.SECOND)) * (MAX_CHUNK_CHARS + LABEL_CHARS))
    cap = router4.CALL_CAP_MANY_TWO_YEARS
    return {"path": PATH, "first_calls": 1 + 1, "max_calls": cap + 1,
            "first_input_tokens": low + router_tokens, "max_input_tokens": cap * per_call // 4 + router_tokens,
            "first_output_tokens": wiring.LEVEL2_MAX_TOKENS + router4.MAX_TOKENS,
            "max_output_tokens": cap * nodes.JUDGE_MAX_TOKENS + router4.MAX_TOKENS}


def estimate_table4(totals: dict, price: dict) -> tuple[list[dict], dict]:
    """Rows and a total row for Level 4, priced in USD (as `wiring.estimate_table`, for the Level 4 path)."""
    def usd(tin, tout):
        return tin * price["input_per_million"] / 1e6 + tout * price["output_per_million"] / 1e6

    rows = [{"path": p, "questions": t["questions"], "first_calls": t["first_calls"], "max_calls": t["max_calls"],
             "usd_first": usd(t["first_input_tokens"], t["first_output_tokens"]),
             "usd_max": usd(t["max_input_tokens"], t["max_output_tokens"])} for p, t in totals.items()]
    total = {"path": "total"}
    for key in ("questions", "first_calls", "max_calls", "usd_first", "usd_max"):
        total[key] = sum(r[key] for r in rows)
    return rows, total


@dataclass(frozen=True)
class Level4Call:
    qid: str
    qtype: str
    result: Any


def level4_call(record, deps) -> Level4Call:
    """One stored question through Level 4, passing only its text, as `level3_call` does (FR-011)."""
    qid, qtype, text = record["qid"], record["qtype"], record["question"]
    if type(text) is not str or not text.strip():
        raise ValueError("Level 4 takes the question text as a plain, non-blank str")
    return Level4Call(qid=qid, qtype=qtype, result=graph4.run_graph4(text, deps))


def level4_record(call, model_id: str, dimensions: int, k: int, seconds: float) -> dict:
    """Level 3's log line, marked level 4, with the terms and the relation.

    Level 3's line takes the quotes of the Level 2 path from the answer step (`wiring.py`, frozen).
    After a checked "no", those are the refusing model's quotes, so they are dropped here: the reply
    has none (D81, PR #151 review finding 4). What Level 2 retrieved is still logged.
    """
    rec = wiring.level3_record(call, model_id, dimensions, k, seconds)
    r = call.result
    if graph4.checked_no_used(r["steps"]):
        rec = {**rec, "quotes": []}
    route = next((s for s in r["steps"] if s.get("kind") == "route"), {})
    return {**rec, "level": 4, "terms": list(r.get("terms") or []), "relation": r.get("relation", ""),
            "pairs": [list(p) for p in r.get("pairs") or []],
            "model_path": route.get("outputs", {}).get("model_path", ""),
            "judge": graph4.judge_of(r["steps"])}


def run_questions4(questions, deps, route_cap: int, max_calls: int, write, model_id, dimensions, k,
                   call_fn=level4_call, clock=time.monotonic):
    """Level 4 over the questions, one log line each, as `wiring.run_questions` does for Level 3.

    Exit codes: 0 all done, 1 stopped by an error or the run cap, 2 stopped before a question whose
    worst case (`route_cap` calls) could pass max_calls. `deps` is graph4's dependencies, or a
    function that makes them for each question (each with its own question limit, D79).
    """
    calls = 0
    for q in questions:
        if calls + route_cap > max_calls:
            return 2, calls, f"stopped early before {q['qid']}: its call cap ({route_cap}) could pass --max-calls {max_calls}"
        t0 = clock()
        per_question = None
        try:
            per_question = deps() if callable(deps) and not isinstance(deps, graph4.Level4Deps) else deps
            call = call_fn(q, deps=per_question)
        except Exception as e:   # a model error or the run cap: log the question as failed, then stop
            trace = getattr(e, "trace", [])
            # The judge of the deps when they were made, else whatever the trace recorded (M7, D93).
            judge = per_question.judge if isinstance(per_question, graph4.Level4Deps) else graph4.judge_of(trace)
            rec = {**wiring.failed_record(q["qid"], q["qtype"], e, trace, model_id, dimensions, k),
                   "level": 4, "judge": judge}
            write(json.dumps(rec) + "\n")
            why = "the run cap" if isinstance(e, RunCapReached) else "an error"
            return 1, calls + rec["calls"], f"stopped at {q['qid']} by {why}: {rec['error']}"
        rec = level4_record(call, model_id, dimensions, k, clock() - t0)
        write(json.dumps(rec) + "\n")
        calls += rec["calls"]
    return 0, calls, ""
