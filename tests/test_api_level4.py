"""M6 task T6b: Level 4 in the API and on the question page (D74, D78, D80).

No model call and no database: Level 4 is a fake that returns a graph4 result.
"""
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from procrisk import api  # noqa: E402
from test_api import BUDGET, CHUNK, fake_connect, open_access  # noqa: E402

PAGE = (ROOT / "src" / "procrisk" / "static" / "ask.html").read_text(encoding="utf-8")

LEVEL4_RESULT = {
    "path": "many_two_years", "reason": "the AI router chose many_two_years: all companies, fiscal [2025, 2026]",
    "accessions": ["a1", "a2"], "router": "ai4", "fallback": "", "tickers": [], "fiscal_years": [2025, 2026],
    "terms": ["drought"], "relation": "both",
    "reply": {"answer": "Companies whose filing mentions it in both fiscal 2025 and fiscal 2026: AAPL.",
              "value": None, "companies": ["AAPL"], "not_decided": ["MSFT"],
              "not_compared": [{"ticker": "IBM", "holds": [2025]}],
              "quotes": [], "refused": False, "format_error": False},
    "quotes": [{"chunk_id": "a1:00001", "quote": CHUNK["text"], "status": "exact", "in_cited_chunk": True}],
    "filings_searched": [{"accession": "a1", "ticker": "AAPL", "fiscal_year": 2025, "verdict": "yes",
                          "quote": CHUNK["text"], "chunk_id": "a1:00001", "searches": 1, "note": ""}],
    "step_count": 4, "cost_usd": 0.004,
    "steps": [{"kind": "route", "input_tokens": 950, "output_tokens": 40,
               "outputs": {"call_cap": 50, "model_path": "many_two_years"}},
              {"kind": "judge", "input_tokens": 900, "output_tokens": 30}],
}


def client(level4=None, level3=None):
    deps = api.Deps(connect=fake_connect, embed=lambda q, d: ("[0]", 7),
                    call_model=lambda p: pytest.fail("Level 4 must not use the Level 0-2 model call"),
                    aliases={"AAPL": ["Apple"]}, level3=level3, level4=level4, **BUDGET)
    return TestClient(api.create_app(deps, access=open_access()))


def test_level_4_is_accepted_and_returns_its_fields():
    seen = []

    def level4(question, dims, k, budget):
        seen.append((question, dims, k))
        return LEVEL4_RESULT

    body = client(level4).post("/ask", json={"question": "Which companies mention drought in both years?",
                                            "level": 4}).json()
    assert seen == [("Which companies mention drought in both years?", 1024, 8)]
    assert body["level"] == 4 and body["companies"] == ["AAPL"]
    assert body["route"] == {"path": "many_two_years", "reason": LEVEL4_RESULT["reason"], "call_cap": 50,
                             "router": "ai4", "router_call_cap": 1, "tickers": [], "fiscal_years": [2025, 2026],
                             "fallback": "", "terms": ["drought"], "relation": "both"}
    assert body["not_decided"] == ["MSFT"] and body["not_compared"] == [{"ticker": "IBM", "holds": [2025]}]
    assert body["tokens"] == {"input": 1850, "output": 70}


def test_level_4_not_configured_is_503():
    assert client(None).post("/ask", json={"question": "Which companies mention x?", "level": 4}).status_code == 503


def test_level_5_is_refused():
    assert client().post("/ask", json={"question": "Which companies mention x?", "level": 5}).status_code == 422


def test_make_level4_uses_the_graceful_stop_and_records_spending_as_level_4(monkeypatch):
    # D78: the API passes api_cost_stop. D80: the spend rows say level "4". The kind stays "level3",
    # because the spend table only allows the kinds answer, level3 and embedding.
    from procrisk.agent import graph4, wiring4
    captured = {}

    def fake_build(conn, vector_for, dims, k, aliases, filings, texts, runtime, model_id, budget, **kw):
        captured.update(budget=budget, **kw)
        return "deps"
    monkeypatch.setattr(wiring4, "build_deps4", fake_build)
    monkeypatch.setattr(graph4, "run_graph4", lambda q, deps: {"ran": deps})
    monkeypatch.setattr(api, "load_corpus", lambda conn, cache, lock: cache.update(filings=[{"fiscal_year": 2025}],
                                                                                  texts={}))
    asked = []

    def budgets(level, kind):
        asked.append((level, kind))
        return f"budget {level} {kind}"
    level4 = api.make_level4(fake_connect, None, "embed-model", {}, None, "m")
    assert level4("q?", 1024, 8, budgets) == {"ran": "deps"}
    assert captured["cost_stop"] is wiring4.api_cost_stop and captured["on_error"] == "fallback"
    assert ("4", "level3") in asked and captured["budget"] == "budget 4 level3"


def test_the_page_offers_level_4_next_to_level_3():
    assert '<option value="4">4: an AI model picks a search path and search words</option>' in PAGE
    assert "many_two_years:" in PAGE and "Search words: " in PAGE and "Relation: " in PAGE
    assert 'route.router === "ai4"' in PAGE


# ---- PR #150 review fixes ----

import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
from contextlib import contextmanager  # noqa: E402


def test_search_words_are_given_only_on_the_paths_that_use_them():
    # Finding 1: Level 2, outside and fallback routes run no word search (rule 8).
    base = {"reason": "r", "router": "ai4", "fallback": "", "tickers": [], "fiscal_years": [], "terms": ["x"],
            "relation": "", "steps": []}
    for path in ("level2", "outside"):
        assert api.route_summary({**base, "path": path})["terms"] == [], path
    assert api.route_summary({**base, "path": "level2", "fallback": "reply was not valid"})["terms"] == []
    for path in ("many", "two_years", "many_two_years"):
        assert api.route_summary({**base, "path": path})["terms"] == ["x"], path


NODE = shutil.which("node")


def box(route, level=4, step_count=3):
    if not NODE:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, str(ROOT / "tests/js/render_route.js"), str(ROOT / "src/procrisk/static/ask.html"),
                          json.dumps({"route": route, "level": level, "step_count": step_count,
                                      "filings_searched": []})], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


AI4 = {"reason": "r", "router": "ai4", "router_call_cap": 1, "fallback": ""}


def test_the_level_4_route_box_as_a_visitor_sees_it():
    # Findings 2 and 3.
    got = box({**AI4, "path": "many_two_years", "call_cap": 50, "tickers": [], "fiscal_years": [2025, 2026],
               "terms": ["drought"], "relation": "both"})
    assert got == ["Route (Level 4)", "Path and search words chosen by: an AI model",
                   "Path: many companies, two years each", "Relation: in both years", "Search words: drought",
                   "Companies: none named, so all companies", "Fiscal years: 2025, 2026", "Reason: r",
                   "Steps used: 3 (call cap 50, plus 1 call to choose the path)"]


def test_a_level_4_route_without_search_words_says_only_the_path_was_chosen():
    got = box({**AI4, "path": "level2", "call_cap": 1, "tickers": [], "fiscal_years": [], "terms": [],
               "relation": ""})
    assert got[1] == "Path chosen by: an AI model" and not any(g.startswith("Search words") for g in got)
    got = box({**AI4, "path": "level2", "call_cap": 1, "tickers": [], "fiscal_years": [], "terms": [], "relation": "",
               "fallback": "reply was not valid"})
    assert got[1] == "Path chosen by: an AI model, but its choice was not used"


# --- the graceful stop end to end, with the real graph4 and the API's budget wrappers (finding 4)

class Spend:
    """A fake question budget: reservation number `fail_on` raises `error`."""
    def __init__(self, fail_on=None, error=None):
        self.n, self.fail_on, self.error, self.spent_usd = 0, fail_on, error, 0.0

    def cost_micro(self, model, i, o):
        return 1

    @contextmanager
    def reserve(self, model, worst_input, worst_output):
        self.n += 1
        if self.n == self.fail_on:
            raise self.error("a call could pass the cap")

        class R:
            def record(self, i, o):
                pass
        yield R()


class Runtime:
    def __init__(self):
        self.calls = 0

    def converse(self, **kw):
        self.calls += 1
        text = (json.dumps({"path": "many", "tickers": [], "fiscal_years": [], "relation": None, "terms": ["x"]})
                if self.calls == 1 else '{"mentions": false, "chunk_id": null, "quote": ""}')
        return {"output": {"message": {"content": [{"text": text}]}},
                "usage": {"inputTokens": 10, "outputTokens": 5}, "stopReason": "end_turn"}


class Embedder:
    def embed(self, text, dims):
        return [0.0, 1.0], 3


def level4_app(monkeypatch, spend, clock=None):
    from procrisk.agent import graph4, nodes, wiring4
    from procrisk import termsearch as ts
    filings = [{"accession": f"A{i}", "ticker": f"T{i}", "fiscal_year": 2025} for i in range(6)]
    monkeypatch.setattr(api, "load_corpus", lambda conn, cache, lock: cache.update(
        filings=filings, texts={f["accession"]: "x" for f in filings}))
    asked, rt = [], Runtime()

    def fake_build(conn, vector_for, dims, k, aliases, fl, texts, runtime, model_id, budget, on_error, cost_stop,
                   quote_checker=None):
        vector_for("q?")                                  # finding 5: the embedding row's level
        return graph4.Level4Deps(
            aliases={f["ticker"]: [f["ticker"]] for f in fl}, filings=fl, filing_texts=texts,
            make_search=lambda q: lambda t, a: [{"chunk_id": f"{a}:1", "accession": a, "ticker": "X", "fiscal_year": 0,
                                                 "item": "1A", "text": "x"}],
            keyword_search=lambda q, a: [], make_call=lambda c: nodes.make_call(rt, "m", budget, c),
            level2_answer=None,
            route_question=wiring4.make_route4(rt, "m", budget, {f["ticker"]: [f["ticker"]] for f in fl}, fl, on_error),
            term_search=lambda a, t: ts.TermSearch((), {}), fetch_chunks=lambda ids: [], cost_stop=cost_stop)
    monkeypatch.setattr(wiring4, "build_deps4", fake_build)

    def budget(level, kind):
        asked.append((level, kind))
        return spend if kind == "level3" else Spend()
    deps = api.Deps(connect=fake_connect, embed=lambda q, d: ("[0]", 7), call_model=lambda p: None,
                    aliases={}, budget=budget, models={"answer": "a", "embed": "e"},
                    level4=api.make_level4(fake_connect, Embedder(), "e", {}, rt, "m"))
    kw = {"clock": clock} if clock else {}
    return TestClient(api.create_app(deps, access=open_access(), **kw)), asked


Q4 = {"question": "Which companies mention x?", "level": 4}


def test_the_question_limit_gives_an_answer_with_the_rest_not_searched(monkeypatch):
    from procrisk.agent.budget import RunCapReached
    c, asked = level4_app(monkeypatch, Spend(fail_on=4, error=RunCapReached))   # router, 2 judges, then the limit
    r = c.post("/ask", json=Q4)
    assert r.status_code == 200
    body = r.json()
    assert "cost limit was reached" in body["answer"]
    assert sum(1 for f in body["filings_searched"] if "question cost limit reached" in f["note"]) == 4
    assert ("4", "embedding") in asked and ("4", "level3") in asked


def test_the_period_limit_still_stops_the_question(monkeypatch):
    from procrisk.spend import PeriodCapReached
    c, _ = level4_app(monkeypatch, Spend(fail_on=3, error=PeriodCapReached))
    assert c.post("/ask", json=Q4).status_code == 429


def test_the_time_limit_still_stops_the_question(monkeypatch):
    times = iter([0.0] + [10_000.0] * 100)
    c, _ = level4_app(monkeypatch, Spend(), clock=lambda: next(times))
    assert c.post("/ask", json=Q4).status_code == 504


def test_the_time_limit_is_not_a_graceful_stop():
    from procrisk.agent import wiring4
    assert not wiring4.api_cost_stop(api.TimeLimitReached("t"))


def test_the_waiting_message_makes_no_unmeasured_claim_for_level_4():
    # Finding 6: Level 4's time is measured in task T9.
    assert "Level 4 can take a few minutes" in PAGE and 'level + " usually takes under a minute' not in PAGE


CHECKED_NO_ANSWER = ('None of these words appear anywhere in the text this tool holds of AAPL\'s fiscal 2025 '
                     '10-K: "lithium".')


def checked_no_result(used=True):
    stale = [{"chunk_id": "a1:00001", "quote": CHUNK["text"], "status": "exact", "in_cited_chunk": True}]
    return {
        "path": "level2", "reason": "the AI router chose the Level 2 path", "accessions": [], "router": "ai4",
        "fallback": "", "tickers": ["AAPL"], "fiscal_years": [2025], "terms": ["lithium"], "relation": "",
        "reply": ({"answer": CHECKED_NO_ANSWER, "value": None, "companies": [], "quotes": [], "refused": False,
                   "format_error": False, "checked_no": True} if used else
                  {"answer": "The excerpts do not say.", "value": None, "companies": [], "quotes": [],
                   "refused": True, "format_error": False}),
        "quotes": [], "filings_searched": [], "step_count": 3, "cost_usd": 0.001,
        "steps": [{"kind": "route", "outputs": {"call_cap": 1, "model_path": "level2"}},
                  {"kind": "answer", "outputs": {"quotes": stale, "retrieved": ["a1:00001"]}},
                  {"kind": "checked_no", "inputs": {"accession": "a1", "terms": ["lithium"]},
                   "outputs": {"matches": {"lithium": 0 if used else 3}, "used": used}}],
    }


def test_a_checked_no_reply_shows_no_stale_quote_and_shows_the_search_words():
    # M6 task T7, PR #151 review findings 4 and 7.
    body = client(lambda q, d, k, b: checked_no_result()).post(
        "/ask", json={"question": "Does Apple's annual report for fiscal 2025 say anything about lithium?",
                      "level": 4}).json()
    assert body["refused"] is False and body["answer"] == CHECKED_NO_ANSWER
    assert body["quotes"] == [] and body["retrieved"] == ["a1:00001"]
    assert body["route"]["terms"] == ["lithium"]       # a word count ran on this Level 2 route


def test_a_kept_refusal_after_the_check_still_shows_the_search_words():
    body = client(lambda q, d, k, b: checked_no_result(used=False)).post(
        "/ask", json={"question": "Does Apple's annual report for fiscal 2025 say anything about lithium?",
                      "level": 4}).json()
    assert body["refused"] is True and len(body["quotes"]) == 1
    assert body["route"]["terms"] == ["lithium"]


def test_the_route_box_comment_names_the_checked_no():
    source = (ROOT / "src/procrisk/api.py").read_text(encoding="utf-8")
    assert "runs none (PR #150 review" not in source and "checked_no" in source


def test_the_wording_names_both_levels():
    # Findings 7 and 8.
    assert "Level 3" not in api.CAP_MESSAGE
    assert "Level 4" in api.__doc__
    schema = (ROOT / "db/schema.sql").read_text(encoding="utf-8")
    assert "'0' to '4'" in schema
    source = (ROOT / "src/procrisk/api.py").read_text(encoding="utf-8")
    assert '"keyword", "ai" or "ai4"' in source and '("0" to "4" or "search")' in source
