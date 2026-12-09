"""M6 task T6a: Level 4 wired to the model, the database and the budget (D74, D78, D79).

No test calls Bedrock: the runtime is a fake with a converse() method. No database: the searches
are fakes.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import termsearch as ts  # noqa: E402
from procrisk.agent import graph4, router4, wiring4  # noqa: E402
from procrisk.agent.budget import RunBudget, RunCapReached  # noqa: E402

ALIASES = json.loads((ROOT / "config/companies.json").read_text(encoding="utf-8"))["aliases"]
FILINGS = [{"accession": f["accession"], "ticker": f["ticker"], "fiscal_year": int(f["report_date"][:4])}
           for f in json.loads((ROOT / "data/filing_list.json").read_text(encoding="utf-8"))]
PRICES = {"m": {"input_per_million": 0.6386, "output_per_million": 1.9055}}


class Runtime:
    """A fake Bedrock runtime: converse() returns one fixed reply and counts the calls."""
    def __init__(self, text, error=None):
        self.text, self.error, self.calls = text, error, 0

    def converse(self, **kw):
        self.calls += 1
        if self.error:
            raise self.error
        return {"output": {"message": {"content": [{"text": self.text}]}},
                "usage": {"inputTokens": 950, "outputTokens": 40}, "stopReason": "end_turn"}


def reply(path="many", relation=None, terms=("drought",)):
    return json.dumps({"path": path, "tickers": [], "fiscal_years": [], "relation": relation, "terms": list(terms)})


# --- the router call -------------------------------------------------------------------------

def test_the_router_call_is_priced_and_counted_once():
    budget = RunBudget(1.0, prices=PRICES)
    route = wiring4.make_route4(Runtime(reply()), "m", budget, ALIASES, FILINGS, on_error="raise")
    d = route("Which companies discuss drought?")
    assert d.route.path == "many" and d.terms == ("drought",) and d.router == "ai4"
    # The budget counts whole micro-dollars, so the price is rounded to 1e-6.
    assert d.cost_usd == pytest.approx((950 * 0.6386 + 40 * 1.9055) / 1e6, abs=1e-6)
    assert budget.spent_usd == pytest.approx(d.cost_usd)


def test_a_router_error_falls_back_for_a_visitor_with_its_cost_and_stops_a_run():
    budget = RunBudget(1.0, prices=PRICES)
    route = wiring4.make_route4(Runtime("", error=RuntimeError("timeout")), "m", budget, ALIASES, FILINGS,
                                on_error="fallback")
    d = route("q?")
    assert d.fallback == "router call failed" and d.error.startswith("RuntimeError") and d.cost_usd > 0
    route = wiring4.make_route4(Runtime("", error=RuntimeError("timeout")), "m", RunBudget(1.0, prices=PRICES),
                                ALIASES, FILINGS, on_error="raise")
    with pytest.raises(RuntimeError) as e:
        route("q?")
    assert e.value.cost_usd > 0


def test_a_budget_refusal_is_raised_never_a_fallback():
    route = wiring4.make_route4(Runtime(reply()), "m", RunBudget(0.000001, prices=PRICES), ALIASES, FILINGS,
                                on_error="fallback")
    with pytest.raises(RunCapReached):
        route("q?")


# --- the dependencies ------------------------------------------------------------------------

class Conn:
    """A fake connection for the word search and the fetch."""
    def __init__(self):
        self.sql = []

    def execute(self, sql, params=None):
        self.sql.append(sql)
        return self

    def fetchall(self):
        return []


def test_build_deps4_wires_the_word_search_and_the_cost_stop():
    conn = Conn()
    deps = wiring4.build_deps4(conn, lambda text: "[0]", 1024, 8, ALIASES, FILINGS, {}, Runtime(reply()), "m",
                               RunBudget(1.0, prices=PRICES), on_error="fallback", cost_stop=wiring4.api_cost_stop)
    assert isinstance(deps, graph4.Level4Deps) and deps.cost_stop is wiring4.api_cost_stop
    assert deps.term_search("A", ["drought"]) == ts.TermSearch((), {"drought": 0})
    assert deps.fetch_chunks([]) == []
    assert any("regexp_count" in s for s in conn.sql)


def test_the_api_cost_stop_is_the_exact_question_limit_only():
    # D78: the month, period and time limits are subclasses, and they must stop the question.
    class Sub(RunCapReached):
        pass
    assert wiring4.api_cost_stop(RunCapReached("question cap"))
    assert not wiring4.api_cost_stop(Sub("month cap")) and not wiring4.api_cost_stop(RuntimeError("x"))


# --- the free estimate -----------------------------------------------------------------------

def fake_search(text, accession):
    return [{"chunk_id": f"{accession}:1", "accession": accession, "ticker": "X", "fiscal_year": 0,
             "item": "1A", "text": "x" * 1000}]


def test_the_estimate_is_a_range_from_level2_to_the_new_path_at_its_cap():
    e = wiring4.estimate4("Which companies discuss drought?", ALIASES, FILINGS, fake_search, lambda t: "y" * 400, k=8)
    assert e["path"] == "level4_range"
    assert e["first_calls"] == 2                                       # the Level 2 call plus the router
    assert e["max_calls"] == router4.CALL_CAP_MANY_TWO_YEARS + 1       # 50 calls plus the router


def test_the_high_end_counts_every_judge_call_at_the_largest_chunks():
    # PR #149 review, finding 1: a second look sees up to 4 new term hits and k keyword chunks,
    # each up to the largest size, so every one of the 50 calls counts k + 4 of the largest chunks.
    def small(text, accession):
        return [{"chunk_id": f"{accession}:1", "accession": accession, "ticker": "X", "fiscal_year": 0,
                 "item": "1A", "text": "x"}]
    e = wiring4.estimate4("q?", ALIASES, FILINGS, small, lambda t: "y", k=8)
    per_call = (len(graph4.nodes.JUDGE_SYSTEM)
                + (8 + max(ts.FIRST, ts.SECOND)) * (wiring4.MAX_CHUNK_CHARS + wiring4.LABEL_CHARS)) // 4
    assert e["max_input_tokens"] >= router4.CALL_CAP_MANY_TWO_YEARS * per_call


def test_the_estimate_table_has_the_level4_row():
    e = wiring4.estimate4("q?", ALIASES, FILINGS, fake_search, lambda t: "y", k=8)
    rows, total = wiring4.estimate_table4({"level4_range": {**e, "questions": 1}}, PRICES["m"])
    assert rows[0]["path"] == "level4_range" and total["questions"] == 1 and total["usd_max"] > total["usd_first"]


# --- the run loop ----------------------------------------------------------------------------

def test_a_run_logs_level_4_with_terms_and_relation():
    lines = []

    def fake_call(q, deps):
        return wiring4.Level4Call(q["qid"], q["qtype"], {
            "path": "many", "reason": "r", "accessions": [], "router": "ai4", "fallback": "", "reply": {},
            "quotes": [], "filings_searched": [], "steps": [], "step_count": 0, "cost_usd": 0.0,
            "terms": ["drought"], "relation": ""})
    status, calls, note = wiring4.run_questions4([{"qid": "Q1", "qtype": "D", "question": "q?"}], None,
                                                 51, 150, lines.append, "m", 1024, 8, call_fn=fake_call)
    rec = json.loads(lines[0])
    assert status == 0 and rec["level"] == 4 and rec["terms"] == ["drought"] and rec["router"] == "ai4"


def test_a_run_stops_at_the_first_error_and_logs_it_as_level_4():
    lines = []

    def boom(q, deps):
        raise RuntimeError("ThrottlingException")
    status, _, note = wiring4.run_questions4([{"qid": "Q1", "qtype": "D", "question": "q?"}, {"qid": "Q2"}], None,
                                             51, 150, lines.append, "m", 1024, 8, call_fn=boom)
    assert status == 1 and len(lines) == 1 and json.loads(lines[0])["level"] == 4 and "Q1" in note


def test_a_run_stops_before_a_question_that_could_pass_max_calls():
    status, calls, note = wiring4.run_questions4([{"qid": "Q1", "qtype": "D", "question": "q?"}], None,
                                                 51, 50, lambda line: None, "m", 1024, 8)
    assert status == 2 and calls == 0


# ---- PR #149 review fixes ----

def test_the_question_limit_in_runs_is_the_apis():
    # Finding 2: SC-004 and FR-005, the USD 0.25 per question holds in every run.
    import importlib.util
    if importlib.util.find_spec("fastapi") is None:
        pytest.skip("the API is not installed")
    from procrisk import api
    assert wiring4.QUESTION_CAP_USD == api.API_LEVEL3_CAP_USD


def test_the_question_budget_raises_its_own_class_and_the_run_cap_still_stops():
    run = RunBudget(1.0, prices=PRICES)
    q = wiring4.QuestionBudget(run, 0.0005)
    with pytest.raises(wiring4.QuestionCapReached):
        with q.reserve("m", 10_000, 400):
            pass
    assert wiring4.run_cost_stop(wiring4.QuestionCapReached("q")) and not wiring4.run_cost_stop(RunCapReached("run"))
    small_run = wiring4.QuestionBudget(RunBudget(0.000001, prices=PRICES), 0.25)
    with pytest.raises(RunCapReached) as e:
        with small_run.reserve("m", 10_000, 400):
            pass
    assert type(e.value) is RunCapReached                     # the run cap is never stopped gracefully


def test_the_question_budget_counts_only_its_question():
    run = RunBudget(1.0, prices=PRICES)
    q1 = wiring4.QuestionBudget(run, 0.25)
    with q1.reserve("m", 1000, 100) as r:
        r.record(500, 50)
    q2 = wiring4.QuestionBudget(run, 0.25)
    assert q1.spent_usd > 0 and q2.spent_usd == 0 and run.spent_usd == pytest.approx(q1.spent_usd)


class JudgeRuntime(Runtime):
    """The router replies first, then every judge call says no."""
    def converse(self, **kw):
        self.calls += 1
        text = self.text if self.calls == 1 else '{"mentions": false, "chunk_id": null, "quote": ""}'
        return {"output": {"message": {"content": [{"text": text}]}},
                "usage": {"inputTokens": 950, "outputTokens": 40}, "stopReason": "end_turn"}


def fake_deps(budget, runtime, cap_stop=None):
    from procrisk.agent import nodes
    return graph4.Level4Deps(
        aliases=ALIASES, filings=FILINGS, filing_texts={f["accession"]: "x" for f in FILINGS},
        make_search=lambda q: fake_search, keyword_search=lambda q, a: [],
        make_call=lambda counter: nodes.make_call(runtime, "m", budget, counter),
        level2_answer=None, route_question=wiring4.make_route4(runtime, "m", budget, ALIASES, FILINGS, "raise"),
        term_search=lambda a, t: ts.TermSearch((), {x: 0 for x in t}), fetch_chunks=lambda ids: [],
        cost_stop=cap_stop)


def test_a_run_end_to_end_counts_the_router_and_logs_the_real_cost():
    # Finding 4b: graph4 with the real budget, router call and judge calls, on fakes.
    run = RunBudget(1.0, prices=PRICES)
    rt = JudgeRuntime(reply("many"))
    lines = []

    def per_question():
        return fake_deps(wiring4.QuestionBudget(run, 0.25), rt, wiring4.run_cost_stop)
    status, calls, _ = wiring4.run_questions4([{"qid": "Q1", "qtype": "D", "question": "Which companies discuss x?"}],
                                              per_question, 51, 2500, lines.append, "m", 1024, 8)
    rec = json.loads(lines[0])
    assert status == 0 and rec["calls"] == rt.calls == calls == 21          # the router plus 20 judge calls
    assert rec["cost_usd"] == pytest.approx(run.spent_usd, abs=1e-6)


def test_the_question_limit_stops_a_run_question_gracefully():
    run = RunBudget(1.0, prices=PRICES)
    rt = JudgeRuntime(reply("many"))
    lines = []

    def per_question():
        return fake_deps(wiring4.QuestionBudget(run, 0.01), rt, wiring4.run_cost_stop)
    status, _, _ = wiring4.run_questions4([{"qid": "Q1", "qtype": "D", "question": "Which companies discuss x?"}],
                                          per_question, 51, 2500, lines.append, "m", 1024, 8)
    rec = json.loads(lines[0])
    assert status == 0 and not rec["failed"]
    assert any(graph4.COST_NOTE in f["note"] for f in rec["filings_searched"])
    assert rec["cost_usd"] <= 0.01


def test_the_new_path_record_has_the_pairs_and_the_model_path():
    # Finding 6: T8 reads them from the top of the record.
    fake = wiring4.Level4Call("Q", "D", {
        "path": "many_two_years", "reason": "r", "accessions": [], "router": "ai4", "fallback": "", "reply": {},
        "quotes": [], "filings_searched": [], "steps": [{"kind": "route", "outputs": {"model_path": "many_two_years"}}],
        "step_count": 1, "cost_usd": 0.0, "terms": [], "relation": "both", "pairs": [["A", "a1", "a2"]]})
    rec = wiring4.level4_record(fake, "m", 1024, 8, 0.0)
    assert rec["pairs"] == [["A", "a1", "a2"]] and rec["model_path"] == "many_two_years"


STALE = [{"chunk_id": "a1:00001", "quote": "A quote the refusing model gave anyway.", "status": "exact"}]


def checked_no_call(used):
    steps = [{"kind": "route", "outputs": {"model_path": "level2"}},
             {"kind": "answer", "outputs": {"quotes": STALE, "retrieved": ["a1:00001"]}},
             {"kind": "checked_no", "inputs": {"accession": "a1", "terms": ["lithium"]},
              "outputs": {"matches": {"lithium": 0 if used else 2}, "used": used}}]
    return wiring4.Level4Call("Q", "L", {
        "path": "level2", "reason": "r", "accessions": [], "router": "ai4", "fallback": "",
        "reply": {"answer": "None of these words ...", "quotes": [], "refused": False, "checked_no": True}
        if used else {"answer": "No.", "quotes": [], "refused": True},
        "quotes": [], "filings_searched": [], "steps": steps, "step_count": 3, "cost_usd": 0.0,
        "terms": ["lithium"], "relation": "", "pairs": []})


def test_a_checked_no_record_drops_the_refusing_models_quotes():
    # M6 task T7, PR #151 review finding 4: Level 3's record takes quotes from the answer step.
    rec = wiring4.level4_record(checked_no_call(True), "m", 1024, 8, 0.0)
    assert rec["quotes"] == [] and rec["reply"]["checked_no"] is True
    assert rec["retrieved"] == ["a1:00001"]              # what Level 2 retrieved is still logged
    rec = wiring4.level4_record(checked_no_call(False), "m", 1024, 8, 0.0)
    assert rec["quotes"] == STALE                         # a kept refusal keeps its quotes, as in Level 3
