"""Level 3 wiring for the run script (M2, task T010).

Fakes only: no database, no paid call.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import answer, retrieve  # noqa: E402
from procrisk.agent import Level3Call, nodes, wiring  # noqa: E402
from procrisk.agent.budget import CallCounter, RunBudget  # noqa: E402
from procrisk.agent.graph import Level3Deps  # noqa: E402

ALIASES = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
LISTED = json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))
FILINGS = [{"accession": f["accession"], "ticker": f["ticker"], "fiscal_year": int(f["report_date"][:4])}
           for f in LISTED]
PRICES = {"m": {"input_per_million": 1.0, "output_per_million": 2.0}}
ACC = FILINGS[0]["accession"]
TEXT = "Item 7. We had approximately 164,000 full-time equivalent employees at the end of the year."
LEVEL2_Q = "How many employees did Apple report in its 10-K for fiscal year 2026?"
TWO = "Which of Intel's 10-Ks for fiscal year 2024 and fiscal year 2025 mention Intel 14A in their Risk Factors?"
MANY = "Which of the companies in this corpus mention Ukraine in their most recent 10-K?"


def load_script():
    spec = importlib.util.spec_from_file_location("run_answers", ROOT / "scripts" / "run_answers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeRuntime:
    def __init__(self, text=None, fail=False):
        self.text, self.fail, self.kwargs = text, fail, []

    def converse(self, **kwargs):
        self.kwargs.append(kwargs)
        if self.fail:
            raise RuntimeError("ThrottlingException")
        return {"output": {"message": {"content": [{"text": self.text}]}},
                "usage": {"inputTokens": 1000, "outputTokens": 50}, "stopReason": "end_turn"}


# --- filings check --------------------------------------------------------------------

def test_check_filings_passes_when_the_table_matches_the_list():
    assert wiring.check_filings(FILINGS, LISTED) == []


def test_check_filings_names_every_difference():
    live = [dict(f) for f in FILINGS[1:]]                       # one filing missing
    live[0] = {**live[0], "fiscal_year": live[0]["fiscal_year"] + 1}   # one year changed
    live.append({"accession": "0000000000-26-000001", "ticker": "ZZZ", "fiscal_year": 2026})   # one extra
    problems = wiring.check_filings(live, LISTED)
    assert len(problems) == 3
    assert any(FILINGS[0]["accession"] in p for p in problems)
    assert any("0000000000-26-000001" in p for p in problems)
    assert any(live[0]["accession"] in p for p in problems)


# --- small helpers --------------------------------------------------------------------

def test_vector_key_is_the_cache_key_of_the_question_vectors():
    assert wiring.vector_key(1024, "abc") == "1024:" + hashlib.sha256(b"abc").hexdigest()[:16]


def test_count_calls_counts_model_calls_only():
    steps = [{"kind": "route", "input_tokens": 0}, {"kind": "search", "input_tokens": 0},
             {"kind": "judge", "input_tokens": 900}, {"kind": "judge", "input_tokens": 0},   # no passages, no call
             {"kind": "answer", "input_tokens": 800}]
    assert wiring.count_calls(steps) == 2


def test_count_calls_counts_a_failed_request_but_not_a_cap_refusal():
    steps = [{"kind": "judge", "input_tokens": 900, "ok": True},
             {"kind": "judge", "input_tokens": 0, "ok": False, "error": "ClientError: ThrottlingException"},
             {"kind": "judge", "input_tokens": 0, "ok": False, "error": "RunCapReached: a call could pass the cap"},
             {"kind": "answer", "input_tokens": 0, "ok": False, "error": "CapReached: call cap of 1 reached"}]
    assert wiring.count_calls(steps) == 2


def test_make_call_takes_a_system_prompt():
    runtime = FakeRuntime('{"mentions": false}')
    call = nodes.make_call(runtime, "m", RunBudget(3.0, PRICES), CallCounter("level2"), max_tokens=800,
                           system=answer.SYSTEM)
    call("p")
    assert runtime.kwargs[0]["system"] == [{"text": answer.SYSTEM}]
    assert runtime.kwargs[0]["inferenceConfig"]["maxTokens"] == 800


# --- the Level 2 path inside Level 3 --------------------------------------------------

def fake_level2(monkeypatch, seen):
    def level2(conn, question, qvec, dims, k, aliases, exact=False, corpus=None):
        seen.update(question=question, qvec=qvec, dims=dims, k=k, exact=exact, corpus=corpus)
        return [{"chunk_id": f"{ACC}:4", "accession": ACC, "ticker": "AAPL", "fiscal_year": 2026, "item": "7",
                 "text": TEXT}], None
    monkeypatch.setattr(retrieve, "level2", level2)


def test_level2_answer_matches_level2_and_goes_through_cap_and_budget(monkeypatch):
    seen = {}
    fake_level2(monkeypatch, seen)
    reply_text = json.dumps({"answer": "About 164,000", "value": 164000, "companies": [], "refused": False,
                             "quotes": [{"chunk_id": f"{ACC}:4",
                                         "quote": "approximately 164,000 full-time equivalent employees"}]})
    runtime = FakeRuntime(reply_text)
    budget = RunBudget(3.0, PRICES)
    level2_answer = wiring.make_level2_answer("conn", lambda text: "[0.5]", 1024, 8, ALIASES, runtime, "m",
                                              budget, {ACC: TEXT})
    counter = CallCounter("level2")
    reply, step = level2_answer(LEVEL2_Q, counter)
    # A question about one company looks at 100 candidates and fills 24,000 characters (D110).
    assert seen == {"question": LEVEL2_Q, "qvec": "[0.5]", "dims": 1024, "k": 100, "exact": True, "corpus": None}
    assert reply["value"] == 164000 and counter.used == 1
    assert runtime.kwargs[0]["system"] == [{"text": answer.SYSTEM}]
    assert runtime.kwargs[0]["inferenceConfig"]["maxTokens"] == wiring.LEVEL2_MAX_TOKENS == 800
    assert step["kind"] == "answer" and step["ok"]
    assert step["outputs"]["retrieved"] == [f"{ACC}:4"]
    assert step["outputs"]["quotes"][0]["status"] == "exact" and step["outputs"]["quotes"][0]["in_cited_chunk"]
    assert (step["input_tokens"], step["output_tokens"]) == (1000, 50)
    assert step["cost_usd"] == pytest.approx(0.0011) and budget.spent_usd == pytest.approx(0.0011)


def test_level2_answer_model_error_carries_a_failed_step(monkeypatch):
    fake_level2(monkeypatch, {})
    level2_answer = wiring.make_level2_answer("conn", lambda text: "[0.5]", 1024, 8, ALIASES,
                                              FakeRuntime(fail=True), "m", RunBudget(3.0, PRICES), {ACC: TEXT})
    with pytest.raises(RuntimeError) as e:
        level2_answer(LEVEL2_Q, CallCounter("level2"))
    assert e.value.step["kind"] == "answer" and not e.value.step["ok"]
    assert "ThrottlingException" in e.value.step["error"]


def test_level2_answer_with_no_excerpts_refuses_without_a_call(monkeypatch):
    # Without excerpts the answer prompt asks the model to use its own knowledge: a guess (User Story 4).
    monkeypatch.setattr(retrieve, "level2", lambda *a, **k: ([], retrieve.Filters(["AAPL"], [2026])))
    runtime = FakeRuntime("unused")
    counter = CallCounter("level2")
    monkeypatch.setattr(wiring.router, "load_filings", lambda conn: FILINGS)
    level2_answer = wiring.make_level2_answer("conn", lambda text: "[0.5]", 1024, 8, ALIASES, runtime, "m",
                                              RunBudget(3.0, PRICES), {ACC: TEXT})
    reply, step = level2_answer(LEVEL2_Q, counter)
    assert runtime.kwargs == [] and counter.used == 0
    assert reply["refused"] is True and step["kind"] == "refuse" and step["input_tokens"] == 0
    assert "No excerpts matched" in reply["answer"] and "AAPL" in reply["answer"] and "2026" in reply["answer"]
    assert "[" not in reply["answer"]   # plain text, not a Python list


def test_the_no_excerpts_refusal_names_the_years_the_filings_cover(monkeypatch):
    monkeypatch.setattr(retrieve, "level2", lambda *a, **k: ([], retrieve.Filters(["AAPL"], [2019])))
    level2_answer = wiring.make_level2_answer("conn", lambda text: "[0.5]", 1024, 8, ALIASES, FakeRuntime("unused"),
                                              "m", RunBudget(3.0, PRICES), {ACC: TEXT}, corpus_years=(2024, 2026))
    monkeypatch.setattr(wiring.router, "load_filings", lambda conn: FILINGS)
    reply, _ = level2_answer("How many employees did Apple report in its 10-K for fiscal year 2019?",
                             CallCounter("level2"))
    assert reply["answer"].startswith("AAPL has no filing for fiscal 2019") and "fiscal 2025 and 2026" in reply["answer"]      # not "cover fiscal 2024 to 2026"


def test_build_deps_passes_the_corpus_years(monkeypatch):
    # No company in the filters: for one company, the refusal names its own filings instead.
    monkeypatch.setattr(retrieve, "level2", lambda *a, **k: ([], retrieve.Filters([], [2019])))
    deps = wiring.build_deps("conn", lambda text: "[0.7]", 1024, 8, ALIASES, FILINGS, {ACC: TEXT},
                             FakeRuntime("unused"), "m", RunBudget(3.0, PRICES))
    reply, _ = deps.level2_answer("How many employees did Apple report in its 10-K for fiscal year 2019?",
                                  CallCounter("level2"))
    assert "The 40 filings cover fiscal 2024 to 2026." in reply["answer"]


def test_the_outside_path_costs_nothing_in_the_estimate():
    q = "Which of Walmart's 10-Ks for fiscal year 2024 and fiscal year 2025 mention climate change?"
    e = wiring.estimate_question(q, ALIASES, FILINGS, fake_search, lambda text: "unused")
    assert e["path"] == "outside" and e["first_calls"] == e["max_calls"] == 0 and e["max_input_tokens"] == 0


def test_an_outside_question_does_not_stop_the_run_and_logs_a_refusal():
    def outside_call(q, deps):
        steps = [{"kind": "route", "input_tokens": 0, "output_tokens": 0},
                 {"kind": "refuse", "input_tokens": 0, "output_tokens": 0, "outputs": {"answer": "outside"}}]
        return Level3Call(q["qid"], q["qtype"], {"path": "outside", "reason": "r", "accessions": [],
                                                 "reply": {"answer": "outside", "refused": True}, "quotes": [],
                                                 "filings_searched": [], "step_count": 2, "cost_usd": 0.0,
                                                 "steps": steps})
    lines = []
    status, calls, _ = wiring.run_questions(QS[:2], "deps", lambda text: 0, 0, lines.append, "m", 1024, 8,
                                            call_fn=outside_call)
    assert status == 0 and calls == 0 and len(lines) == 2
    rec = json.loads(lines[0])
    assert rec["path"] == "outside" and rec["reply"]["refused"] and rec["quotes"] == [] and rec["calls"] == 0


def test_a_level2_refusal_names_the_filings_searched(monkeypatch):
    fake_level2(monkeypatch, {})
    runtime = FakeRuntime(json.dumps({"answer": "Not in the excerpts.", "value": None, "companies": [],
                                      "quotes": [], "refused": True}))
    level2_answer = wiring.make_level2_answer("conn", lambda text: "[0.5]", 1024, 8, ALIASES, runtime, "m",
                                              RunBudget(3.0, PRICES), {ACC: TEXT})
    reply, _ = level2_answer(LEVEL2_Q, CallCounter("level2"))
    assert reply["refused"] is True
    assert reply["answer"] == "Not in the excerpts. Excerpts came from: AAPL fiscal 2026."


def test_a_level2_answer_that_is_not_refused_is_unchanged(monkeypatch):
    fake_level2(monkeypatch, {})
    runtime = FakeRuntime(json.dumps({"answer": "About 164,000", "value": 164000, "companies": [], "quotes": [],
                                      "refused": False}))
    level2_answer = wiring.make_level2_answer("conn", lambda text: "[0.5]", 1024, 8, ALIASES, runtime, "m",
                                              RunBudget(3.0, PRICES), {ACC: TEXT})
    reply, _ = level2_answer(LEVEL2_Q, CallCounter("level2"))
    assert reply["answer"] == "About 164,000"


# --- deps -----------------------------------------------------------------------------

def test_build_deps_wires_search_with_the_question_vector_and_the_judge_call(monkeypatch):
    seen = {}
    fake_level2(monkeypatch, seen)
    vectors = []

    def vector_for(text):
        vectors.append(text)
        return "[0.7]"

    runtime = FakeRuntime('{"mentions": false, "chunk_id": null, "quote": ""}')
    deps = wiring.build_deps("conn", vector_for, 1024, 8, ALIASES, FILINGS, {ACC: TEXT}, runtime, "m",
                             RunBudget(3.0, PRICES))
    assert isinstance(deps, Level3Deps)
    deps.make_search(TWO)(TWO, ACC)
    assert vectors == [TWO] and seen["qvec"] == "[0.7]" and seen["corpus"] == [ACC]
    deps.make_call(CallCounter("two_years"))("prompt")
    assert runtime.kwargs[0]["system"] == [{"text": nodes.JUDGE_SYSTEM}]


# --- dry-run estimate -----------------------------------------------------------------

def fake_search(text, accession):
    return [{"chunk_id": f"{accession}:1", "accession": accession, "ticker": "X", "fiscal_year": 0, "item": "1A",
             "text": "x" * 400}]


def test_estimate_level2_question():
    e = wiring.estimate_question(LEVEL2_Q, ALIASES, FILINGS, fake_search, lambda text: "p" * 4000)
    assert e["path"] == "level2" and e["first_calls"] == 1 and e["max_calls"] == 1
    assert e["first_input_tokens"] == e["max_input_tokens"] == (len(answer.SYSTEM) + 4000) // 4
    assert e["first_output_tokens"] == e["max_output_tokens"] == 800


@pytest.mark.parametrize("question, path, first, cap", [(TWO, "two_years", 2, 4), (MANY, "many", 20, 30)])
def test_estimate_multi_filing_question(question, path, first, cap):
    e = wiring.estimate_question(question, ALIASES, FILINGS, fake_search, lambda text: "unused")
    assert e["path"] == path and e["first_calls"] == first and e["max_calls"] == cap
    assert e["max_input_tokens"] > e["first_input_tokens"] > 0
    assert e["first_output_tokens"] == first * nodes.JUDGE_MAX_TOKENS
    assert e["max_output_tokens"] == cap * nodes.JUDGE_MAX_TOKENS


def test_estimate_guards_an_empty_filing_list_and_more_filings_than_the_cap(monkeypatch):
    from procrisk.agent import router
    monkeypatch.setattr(router, "route", lambda *a: router.Route("many", "test", 1, (), (), ()))
    e = wiring.estimate_question(MANY, ALIASES, FILINGS, fake_search, lambda text: "unused")
    assert e["first_calls"] == 0 and e["first_input_tokens"] == 0 and e["max_input_tokens"] == 0
    three = tuple(f["accession"] for f in FILINGS[:3])
    monkeypatch.setattr(router, "route", lambda *a: router.Route("many", "test", 2, (), (), three))
    e = wiring.estimate_question(MANY, ALIASES, FILINGS, fake_search, lambda text: "unused")
    assert e["max_input_tokens"] == e["first_input_tokens"]   # no negative extra


def test_estimate_table_sums_paths_and_prices_them():
    totals = {"level2": {"questions": 2, "first_calls": 2, "max_calls": 2, "first_input_tokens": 1_000_000,
                         "max_input_tokens": 1_000_000, "first_output_tokens": 0, "max_output_tokens": 0},
              "many": {"questions": 1, "first_calls": 20, "max_calls": 30, "first_input_tokens": 0,
                       "max_input_tokens": 0, "first_output_tokens": 1_000_000, "max_output_tokens": 2_000_000}}
    rows, total = wiring.estimate_table(totals, {"input_per_million": 0.5, "output_per_million": 2.0})
    assert [r["path"] for r in rows] == ["level2", "many"]
    assert rows[0]["usd_first"] == pytest.approx(0.5) and rows[1]["usd_max"] == pytest.approx(4.0)
    assert total == {"path": "total", "questions": 3, "first_calls": 22, "max_calls": 32,
                     "usd_first": pytest.approx(2.5), "usd_max": pytest.approx(4.5)}


# --- the question loop ----------------------------------------------------------------

QS = [{"qid": f"A-{i}", "qtype": "A", "question": f"question {i}"} for i in range(4)]


def done(steps_calls=1):
    def call(q, deps):
        steps = [{"kind": "route", "input_tokens": 0, "output_tokens": 0}] + [
            {"kind": "answer", "input_tokens": 10, "output_tokens": 1, "outputs": {"quotes": [], "retrieved": []}}
            for _ in range(steps_calls)]
        return Level3Call(q["qid"], q["qtype"], {"path": "level2", "reason": "r", "accessions": [], "reply": {"a": 1},
                                                 "filings_searched": [], "step_count": len(steps), "cost_usd": 0.0,
                                                 "steps": steps})
    return call


def test_run_questions_completes_with_exit_code_0():
    lines = []
    status, calls, note = wiring.run_questions(QS, "deps", lambda text: 1, 10, lines.append, "m", 1024, 8,
                                               call_fn=done())
    assert status == 0 and calls == 4 and len(lines) == 4 and note == ""
    assert json.loads(lines[0])["qid"] == "A-0"


def test_run_questions_stops_early_before_passing_max_calls():
    lines = []
    status, calls, note = wiring.run_questions(QS, "deps", lambda text: 1, 2, lines.append, "m", 1024, 8,
                                               call_fn=done())
    assert status == 2 and calls == 2 and len(lines) == 2
    assert "stopped early" in note and "A-2" in note


def test_run_questions_logs_a_failed_question_and_stops_with_exit_code_1():
    def failing(q, deps):
        if q["qid"] == "A-1":
            e = RuntimeError("ThrottlingException")
            e.trace = [{"kind": "route", "input_tokens": 0, "output_tokens": 0},
                       {"kind": "answer", "input_tokens": 0, "output_tokens": 0, "ok": False,
                        "error": "RuntimeError: ThrottlingException"}]
            raise e
        return done()(q, deps)

    lines = []
    status, calls, note = wiring.run_questions(QS, "deps", lambda text: 1, 10, lines.append, "m", 1024, 8,
                                               call_fn=failing)
    assert status == 1 and len(lines) == 2 and calls == 2   # the failed request counts as a call
    rec = json.loads(lines[1])
    assert rec["failed"] and rec["qid"] == "A-1" and "an error" in note


def test_run_questions_names_the_run_cap():
    from procrisk.agent.budget import RunCapReached

    def capped(q, deps):
        e = RunCapReached("a call could pass the run cap of USD 3.00")
        e.trace = []
        raise e

    status, _, note = wiring.run_questions(QS, "deps", lambda text: 1, 10, lambda line: None, "m", 1024, 8,
                                           call_fn=capped)
    assert status == 1 and "run cap" in note


def test_run_questions_uses_level3_call_by_default():
    import inspect
    from procrisk.agent import level3_call
    assert inspect.signature(wiring.run_questions).parameters["call_fn"].default is level3_call


# --- log records ----------------------------------------------------------------------

def test_level3_record_for_the_level2_path_has_the_scoring_fields():
    quotes = [{"chunk_id": f"{ACC}:4", "quote": "q", "status": "exact", "in_cited_chunk": True}]
    result = {"path": "level2", "reason": "no multi-filing wording", "accessions": [], "reply": {"value": 1},
              "filings_searched": [], "step_count": 2, "cost_usd": 0.0011,
              "steps": [{"kind": "route", "input_tokens": 0, "output_tokens": 0},
                        {"kind": "answer", "input_tokens": 1000, "output_tokens": 50,
                         "outputs": {"quotes": quotes, "retrieved": [f"{ACC}:4"]}}]}
    rec = wiring.level3_record(Level3Call("B-001", "B", result), "m", 1024, 8, 1.234)
    assert rec["qid"] == "B-001" and rec["qtype"] == "B" and rec["level"] == 3 and rec["model"] == "m"
    assert rec["reply"] == {"value": 1} and rec["quotes"] == quotes and rec["retrieved"] == [f"{ACC}:4"]
    assert (rec["input_tokens"], rec["output_tokens"], rec["calls"]) == (1000, 50, 1)
    assert rec["path"] == "level2" and rec["step_count"] == 2 and rec["seconds"] == 1.23
    assert rec["failed"] is False


def test_level3_record_for_a_two_year_question_takes_the_assembled_quotes():
    quotes = [{"chunk_id": f"{ACC}:1", "quote": "q", "status": "exact", "in_cited_chunk": True}]
    result = {"path": "two_years", "reason": "r", "accessions": [ACC], "reply": {"answer": "both"},
              "quotes": quotes, "filings_searched": [], "step_count": 1, "cost_usd": 0.0,
              "steps": [{"kind": "route", "input_tokens": 0, "output_tokens": 0}]}
    rec = wiring.level3_record(Level3Call("R-001", "R", result), "m", 1024, 8, 0.5)
    assert rec["reply"] == {"answer": "both"} and rec["quotes"] == quotes


def test_failed_record_keeps_the_trace():
    trace = [{"kind": "route", "input_tokens": 0, "output_tokens": 0},
             {"kind": "judge", "input_tokens": 0, "output_tokens": 0, "ok": False, "error": "RuntimeError: x"}]
    rec = wiring.failed_record("R-001", "R", RuntimeError("x"), trace, "m", 1024, 8)
    assert rec["failed"] is True and rec["error"] == "RuntimeError: x" and rec["steps"] == trace
    assert rec["level"] == 3 and rec["reply"] == {} and rec["quotes"] == []


# --- the run script -------------------------------------------------------------------

def test_run_script_stops_on_a_filings_mismatch_before_any_aws_client(monkeypatch, capsys):
    import contextlib
    import types
    from procrisk.agent import router

    script = load_script()
    monkeypatch.setattr(script.db, "connect", lambda info: contextlib.nullcontext("conn"))
    monkeypatch.setattr(script.config, "db_conninfo", lambda: {})
    monkeypatch.setattr(router, "load_filings", lambda conn: FILINGS[1:])   # one filing missing
    built = []
    monkeypatch.setitem(sys.modules, "boto3", types.SimpleNamespace(Session=lambda **kw: built.append(kw)))
    args = script.build_parser().parse_args(["--level", "3", "--confirm-cost"])
    q = {"qid": "A-1", "qtype": "A", "question": LEVEL2_Q}
    vectors = {wiring.vector_key(1024, LEVEL2_Q): "[0.1]"}
    status = script.run_level3_set(script.build_parser(), args, [q], ALIASES, vectors, "m")
    assert status == 1 and built == []
    assert "does not match" in capsys.readouterr().out


def test_run_script_accepts_level_3_and_a_test_set_flag_without_a_path():
    # T020: the flag takes no path, so a run command never names the test file's folder.
    parser = load_script().build_parser()
    args = parser.parse_args(["--level", "3", "--dry-run"])
    assert args.level == 3 and args.test_set is False
    assert parser.parse_args(["--level", "3", "--dry-run", "--test-set"]).test_set is True


def test_run_script_loads_the_test_set_through_the_seal_check(monkeypatch):
    script = load_script()
    seen = []
    # testset.load takes the set as a second argument since M5 task S7a.
    monkeypatch.setattr(script.testset, "load", lambda root, which=True: seen.append((root, which)) or [{"qid": "T-1"}])
    assert script.load_questions(True) == [{"qid": "T-1"}] and seen == [(script.ROOT, True)]


def test_run_script_stops_cleanly_when_the_seal_check_refuses(monkeypatch, capsys):
    # PR #30 review: a refusal must end as a usage error (exit 2) with the reason, not a traceback.
    script = load_script()

    def refuse(root, which=True):
        raise script.testset.SealError("the test set is still sealed (eval/test_set_seal.json)")

    monkeypatch.setattr(script.testset, "load", refuse)
    monkeypatch.setattr(script.config, "load_env", lambda: None)
    monkeypatch.setattr(sys, "argv", ["run_answers.py", "--level", "0", "--dry-run", "--test-set"])
    with pytest.raises(SystemExit) as e:
        script.main()
    assert e.value.code == 2 and "still sealed" in capsys.readouterr().err


def test_run_script_loads_the_development_set_by_default():
    questions = load_script().load_questions(False)
    assert len(questions) == 148


def test_test_set_logs_are_named_apart():
    script = load_script()
    assert script.log_name("20261125_2200", 3, "deepseek.v3.2", False) == "20261125_2200_level3_deepseek.v3.2.jsonl"
    assert script.log_name("20261125_2200", 0, "global.amazon.nova-2-lite-v1:0", True) == \
        "20261125_2200_level0_global.amazon.nova-2-lite-v1_0_test.jsonl"
