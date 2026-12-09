"""M5 task S4: the AI router wired into Level 3 (specs/004-ai-router research R3 and R5).

No test calls Bedrock: the runtime is a fake with a converse() method.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from procrisk.agent import ai_router, graph, router, wiring  # noqa: E402
from procrisk.agent.budget import CALL_CAPS, CallCounter, RunBudget, RunCapReached  # noqa: E402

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
                "usage": {"inputTokens": 900, "outputTokens": 30}, "stopReason": "end_turn"}


def reply(path, tickers=(), years=()):
    return json.dumps({"path": path, "tickers": list(tickers), "fiscal_years": list(years)})


# --- budget and call counting ------------------------------------------------------------

def test_the_router_call_has_its_own_counter_of_one():
    assert CallCounter("route").cap == 1
    assert CALL_CAPS == {"level2": 1, "two_years": 4, "many": 30}   # the path caps do not change


def test_count_calls_counts_the_router_call_only_when_a_request_was_sent():
    assert "route" in wiring.CALL_KINDS
    assert wiring.count_calls([{"kind": "route", "input_tokens": 900}]) == 1
    assert wiring.count_calls([{"kind": "route", "input_tokens": 0, "ok": True}]) == 0      # keyword router


# --- the AI router call through the budget ----------------------------------------------

def test_the_ai_router_call_goes_through_the_budget_and_keeps_its_cost():
    budget = RunBudget(3, PRICES)
    rt = Runtime(reply("many"))
    route_question = wiring.make_ai_route(rt, "m", budget, ALIASES, FILINGS, on_error="raise")
    d = route_question("Which firms bring up tariffs?")
    assert d.route.path == "many" and rt.calls == 1
    assert d.cost_usd == pytest.approx(budget.spent_usd) and d.cost_usd > 0


def test_a_run_cap_at_the_router_call_is_never_hidden_by_the_fallback():
    # research R3: a spending cap reached before the router call gives the existing refusal.
    budget = RunBudget(0.000001, PRICES)
    route_question = wiring.make_ai_route(Runtime(reply("many")), "m", budget, ALIASES, FILINGS, on_error="fallback")
    with pytest.raises(RunCapReached):
        route_question("Which firms bring up tariffs?")


def test_a_call_error_falls_back_for_a_visitor_and_raises_in_a_run():
    budget = RunBudget(3, PRICES)
    visitor = wiring.make_ai_route(Runtime("", RuntimeError("throttled")), "m", budget, ALIASES, FILINGS,
                                   on_error="fallback")
    assert visitor("q").fallback == "router call failed"
    run = wiring.make_ai_route(Runtime("", RuntimeError("throttled")), "m", budget, ALIASES, FILINGS, on_error="raise")
    with pytest.raises(RuntimeError):
        run("q")


# --- the graph ---------------------------------------------------------------------------

def deps(route_question=None, answers=None):
    answers = answers if answers is not None else []

    def level2_answer(text, counter):
        counter.take()          # fails if the router call had used the Level 2 path's one call
        answers.append(text)
        return ({"answer": "a", "refused": False}, {"kind": "answer", "inputs": {}, "outputs": {"quotes": [], "retrieved": []},
                                                    "input_tokens": 10, "output_tokens": 5, "cost_usd": 0.0001,
                                                    "ok": True, "error": ""})
    return graph.Level3Deps(aliases=ALIASES, filings=FILINGS, filing_texts={}, make_search=None, keyword_search=None,
                            make_call=None, level2_answer=level2_answer, route_question=route_question)


def test_the_keyword_router_stays_the_default():
    r = graph.run_graph("What was Boeing's revenue in fiscal 2025?", deps())
    assert r["router"] == "keyword" and r["fallback"] == "" and r["steps"][0]["kind"] == "route"
    assert r["steps"][0]["input_tokens"] == 0


def test_the_ai_router_step_is_logged_and_does_not_use_the_level2_call():
    budget = RunBudget(3, PRICES)
    rq = wiring.make_ai_route(Runtime(reply("level2", ["BA"])), "m", budget, ALIASES, FILINGS, on_error="raise")
    r = graph.run_graph("What was Boeing's revenue in fiscal 2025?", deps(rq))
    step = r["steps"][0]
    assert r["router"] == "ai" and r["path"] == "level2" and r["fallback"] == ""
    assert step["kind"] == "route" and step["input_tokens"] == 900 and step["cost_usd"] > 0
    assert step["outputs"]["router"] == "ai" and step["outputs"]["model_path"] == "level2"
    assert wiring.count_calls(r["steps"]) == 2          # the router call and the answer call


def test_a_fallback_is_kept_in_the_result():
    budget = RunBudget(3, PRICES)
    rq = wiring.make_ai_route(Runtime("not json"), "m", budget, ALIASES, FILINGS, on_error="raise")
    r = graph.run_graph("q", deps(rq))
    assert r["path"] == "level2" and r["fallback"] == "reply was not valid"
    assert r["steps"][0]["outputs"]["fallback"] == "reply was not valid"


def test_a_router_error_in_a_run_is_logged_and_stops_the_question():
    def rq(text):
        raise RuntimeError("throttled")
    with pytest.raises(RuntimeError) as e:
        graph.run_graph("q", deps(rq))
    step = e.value.trace[0]
    assert step["kind"] == "route" and step["ok"] is False and "throttled" in step["error"]
    assert wiring.count_calls(e.value.trace) == 1       # the request was sent


def test_level3_record_keeps_the_router_and_the_fallback():
    budget = RunBudget(3, PRICES)
    rq = wiring.make_ai_route(Runtime("not json"), "m", budget, ALIASES, FILINGS, on_error="raise")
    call = type("C", (), {"qid": "x", "qtype": "A", "result": graph.run_graph("q", deps(rq))})()
    rec = wiring.level3_record(call, "m", 1024, 8, 1.0)
    assert rec["router"] == "ai" and rec["fallback"] == "reply was not valid" and rec["calls"] == 2


# --- the free dry run --------------------------------------------------------------------

def test_the_dry_run_with_the_ai_router_makes_no_call_and_gives_a_range():
    seen = []

    def search(text, accession):
        seen.append(accession)
        return [{"chunk_id": "c", "text": "x" * 400, "ticker": "BA", "fiscal_year": 2025, "item": "1A"}]
    e = wiring.estimate_question("Which firms bring up tariffs?", ALIASES, FILINGS, search,
                                 lambda text: "p" * 4000, router_name="ai")
    assert e["path"] == "ai_range"
    assert e["first_calls"] == 2                         # low end: the router call and one Level 2 call
    assert e["max_calls"] == CALL_CAPS["many"] + 1       # high end: the many-companies cap and the router call
    assert e["max_input_tokens"] > e["first_input_tokens"]


def test_the_dry_run_with_the_keyword_router_is_unchanged():
    e = wiring.estimate_question("What was Boeing's revenue in fiscal 2025?", ALIASES, FILINGS, None,
                                 lambda text: "p" * 4000)
    assert e["path"] == "level2" and e["first_calls"] == 1


def test_the_estimate_table_has_a_row_for_the_range():
    totals = {"ai_range": {"questions": 1, "first_calls": 2, "max_calls": 31, "first_input_tokens": 2000,
                           "max_input_tokens": 60000, "first_output_tokens": 950, "max_output_tokens": 9000}}
    rows, total = wiring.estimate_table(totals, PRICES["m"])
    assert rows[0]["path"] == "ai_range" and total["max_calls"] == 31


# --- the script and the API --------------------------------------------------------------

def test_run_answers_has_a_router_option_with_the_keyword_default():
    import run_answers
    ap = run_answers.build_parser()
    assert ap.parse_args(["--level", "3"]).router == "keyword"
    assert ap.parse_args(["--level", "3", "--router", "ai"]).router == "ai"
    with pytest.raises(SystemExit):
        ap.parse_args(["--level", "3", "--router", "other"])


def test_the_route_cap_for_a_run_with_the_ai_router_is_the_worst_case():
    import run_answers
    assert run_answers.route_cap_for("ai", ALIASES, FILINGS)("anything") == CALL_CAPS["many"] + 1
    assert run_answers.route_cap_for("keyword", ALIASES, FILINGS)("Which companies mention tariffs?") == CALL_CAPS["many"]


def test_the_api_reads_the_router_setting(monkeypatch):
    from procrisk import api
    monkeypatch.delenv("LEVEL3_ROUTER", raising=False)
    assert api.level3_router() == "ai"          # M5 S11: the AI router is the default (D70)
    monkeypatch.setenv("LEVEL3_ROUTER", "keyword")
    assert api.level3_router() == "keyword"     # the measured baseline stays selectable
    monkeypatch.setenv("LEVEL3_ROUTER", "magic")
    with pytest.raises(ValueError):
        api.level3_router()


def test_the_reply_model_keeps_the_router_fields():
    # PR #120 review, finding 1: Pydantic drops fields the reply model does not declare.
    from procrisk import api
    summary = api.route_summary({"path": "many", "reason": "r", "router": "ai"})
    assert api.RouteOut(**summary).model_dump() == summary
    assert api.AskResponse.model_fields["route"].annotation.__args__[0] is api.RouteOut


class BigReply(Runtime):
    """Reports more output tokens than the router's limit, so the real cost passes the worst case."""
    def converse(self, **kw):
        out = super().converse(**kw)
        out["usage"]["outputTokens"] = 100_000
        return out


def test_a_worst_case_breach_at_the_router_call_is_never_a_fallback():
    # PR #120 review, finding 2.
    from procrisk.agent.budget import WorstCaseExceeded
    budget = RunBudget(3, PRICES)
    rq = wiring.make_ai_route(BigReply(reply("many")), "m", budget, ALIASES, FILINGS, on_error="fallback")
    with pytest.raises(WorstCaseExceeded):
        rq("q")


class Timeout(Runtime):
    def converse(self, **kw):
        self.calls += 1
        raise TimeoutError("read timed out")


def test_a_visitor_fallback_after_a_sent_request_keeps_the_cost_and_the_error():
    # PR #120 review, finding 3: the budget counts the worst case, so the log must too.
    budget = RunBudget(3, PRICES)
    rq = wiring.make_ai_route(Timeout(""), "m", budget, ALIASES, FILINGS, on_error="fallback")
    r = graph.run_graph("q", deps(rq))
    step = r["steps"][0]
    assert r["fallback"] == "router call failed"
    assert step["ok"] is False and "TimeoutError" in step["error"]
    assert step["cost_usd"] == pytest.approx(budget.spent_usd) and step["cost_usd"] > 0
    assert wiring.count_calls(r["steps"]) == 2          # the sent router request and the answer call


def test_a_run_stopped_at_the_router_call_logs_its_cost():
    budget = RunBudget(3, PRICES)
    rq = wiring.make_ai_route(Timeout(""), "m", budget, ALIASES, FILINGS, on_error="raise")
    with pytest.raises(TimeoutError) as e:
        graph.run_graph("q", deps(rq))
    step = e.value.trace[0]
    assert step["ok"] is False and step["cost_usd"] == pytest.approx(budget.spent_usd) and step["cost_usd"] > 0


def test_d61_states_the_range_limits():
    # PR #120 review, finding 4.
    d61 = (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8").split("## D61.")[1]
    assert "input tokens at the high end are an estimate" in d61
    assert "a refused question costs only the router call" in d61


def test_the_api_route_shows_the_router_and_its_call_cap():
    from procrisk import api
    s = api.route_summary({"path": "many", "reason": "r", "router": "ai", "fallback": ""})
    assert {k: s[k] for k in ("path", "reason", "call_cap", "router", "router_call_cap")} == {
        "path": "many", "reason": "r", "call_cap": CALL_CAPS["many"], "router": "ai", "router_call_cap": 1}
    assert api.route_summary({"path": "level2", "reason": "r"})["router_call_cap"] == 0
