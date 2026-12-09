import json
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fastapi.testclient import TestClient  # noqa: E402

from procrisk import api  # noqa: E402

FILING = "Intro.\nWe rely on a limited number of suppliers for key components.\nEnd."
CHUNK = {"chunk_id": "acc1:00001", "accession": "acc1", "ticker": "AAPL", "fiscal_year": 2026,
         "item": "1A", "text": "We rely on a limited number of suppliers for key components.", "score": 0.9}


class FakeConn:
    def execute(self, sql, params=None):
        class R:
            def __init__(self, rows):
                self.rows = rows

            def fetchone(self):
                return self.rows[0]

            def fetchall(self):
                return self.rows
        if "EXISTS" in sql:   # the readiness check (T005)
            return R([(True, True)])
        if "count(*)" in sql:
            return R([(11336,)])
        if "SELECT accession, text" in sql:
            return R([("acc1", FILING)])
        if "SELECT accession, ticker, fiscal_year" in sql:
            return R([("acc1", "AAPL", 2026)])
        return R([("acc1",)])


@contextmanager
def fake_connect():
    yield FakeConn()


class UnlimitedBudget:
    """A budget that never refuses (these tests are about the answers, not the limits;
    the limits are tested in tests/test_api_spend.py)."""
    spent_usd = 0.0

    @contextmanager
    def reserve(self, model, worst_input, worst_output):
        class R:
            def record(self, i, o):
                pass
        yield R()


BUDGET = {"budget": lambda level, kind: UnlimitedBudget(), "models": {"answer": "a", "embed": "e"}}


def open_access():
    """No access code, on purpose (tests/test_api_access.py covers the code itself)."""
    return api.AccessGuard(code=None, required=False)


@pytest.fixture
def client(monkeypatch):
    calls = {"model": 0, "embed": 0}

    def fake_embed(q, d):
        calls["embed"] += 1
        return "[0]", 7   # vector literal, input tokens

    def fake_model(prompt):
        calls["model"] += 1
        return {"text": json.dumps({"answer": "Few suppliers.", "value": None, "companies": [],
                                    "quotes": [{"chunk_id": "acc1:00001", "quote": CHUNK["text"]}],
                                    "refused": False}), "input_tokens": 50, "output_tokens": 10}

    monkeypatch.setattr(api.retrieve, "level2", lambda *a, **k: ([CHUNK], api.retrieve.Filters(["AAPL"], [])))
    monkeypatch.setattr(api.retrieve, "level1", lambda *a, **k: [CHUNK])
    deps = api.Deps(connect=fake_connect, embed=fake_embed, call_model=fake_model, aliases={"AAPL": ["Apple"]},
                    **BUDGET)
    c = TestClient(api.create_app(deps, access=open_access()))
    c.calls = calls
    return c


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "chunks": 11336}


def test_search_makes_no_model_call(client):
    r = client.post("/search", json={"question": "Apple supplier risk", "level": 2})
    assert r.status_code == 200 and r.json()["results"][0]["chunk_id"] == "acc1:00001"
    assert client.calls == {"model": 0, "embed": 1}


def test_ask_checks_quotes_and_carries_notice(client):
    r = client.post("/ask", json={"question": "What supplier risk does Apple describe?"}).json()
    assert r["quotes"][0]["status"] == "exact" and r["quotes"][0]["in_cited_chunk"]
    assert "does not give investment advice" in r["notice"]
    assert "does not prove it supports the answer" in r["notice"]


def test_level0_does_not_embed(client):
    client.post("/ask", json={"question": "What supplier risk does Apple describe?", "level": 0})
    assert client.calls["embed"] == 0 and client.calls["model"] == 1


def test_ask_makes_one_embedding_and_one_model_call(client):
    client.post("/ask", json={"question": "What supplier risk does Apple describe?", "level": 1, "dims": 256})
    assert client.calls == {"model": 1, "embed": 1}


def test_empty_retrieval_refuses_without_model_call(client, monkeypatch):
    monkeypatch.setattr(api.retrieve, "level2", lambda *a, **k: ([], api.retrieve.Filters(["AAPL"], [2099])))
    r = client.post("/ask", json={"question": "Apple risk in fiscal year 2099?"}).json()
    assert r["refused"] and r["level"] == 2 and client.calls["model"] == 0


def test_level0_without_company_refuses_without_model_call(client):
    r = client.post("/ask", json={"question": "Which firm has the most debt?", "level": 0}).json()
    assert r["refused"] and client.calls == {"model": 0, "embed": 0}


def test_model_reply_not_json(client, monkeypatch):
    deps_model = lambda p: {"text": "sorry, no JSON", "input_tokens": 5, "output_tokens": 3}  # noqa: E731
    app = api.create_app(api.Deps(connect=fake_connect, embed=lambda q, d: ("[0]", 7),
                                  call_model=deps_model, aliases={"AAPL": ["Apple"]}, **BUDGET),
                         access=open_access())
    r = TestClient(app).post("/ask", json={"question": "What supplier risk does Apple describe?"}).json()
    assert r["format_error"] is True and r["quotes"] == []


# --- Level 3 (M2, task T017; contracts/api-and-run-log.md) ----------------------------------

LEVEL3_RESULT = {
    "path": "many", "reason": "many-companies wording, all companies, newest filing of each company",
    "accessions": ["acc1", "acc2"],
    "reply": {"answer": "Companies whose filing mentions it: AAPL. No mention found in: MSFT fiscal 2026.",
              "value": None, "companies": ["AAPL"], "quotes": [{"chunk_id": "acc1:00001", "quote": CHUNK["text"]}],
              "refused": False, "format_error": False},
    "quotes": [{"chunk_id": "acc1:00001", "quote": CHUNK["text"], "status": "exact", "in_cited_chunk": True}],
    "filings_searched": [
        {"accession": "acc1", "ticker": "AAPL", "fiscal_year": 2026, "verdict": "yes", "quote": CHUNK["text"],
         "chunk_id": "acc1:00001", "searches": 1, "note": ""},
        {"accession": "acc2", "ticker": "MSFT", "fiscal_year": 2026, "verdict": "no", "quote": "", "chunk_id": "",
         "searches": 2, "note": ""}],
    "step_count": 7, "cost_usd": 0.0021,
    "steps": [{"kind": "route", "input_tokens": 0, "output_tokens": 0},
              {"kind": "judge", "input_tokens": 900, "output_tokens": 30},
              {"kind": "judge", "input_tokens": 800, "output_tokens": 20}],
}


def level3_client(level3):
    deps = api.Deps(connect=fake_connect, embed=lambda q, d: ("[0]", 7),
                    call_model=lambda p: pytest.fail("Level 3 must not use the Level 0-2 model call"),
                    aliases={"AAPL": ["Apple"]}, level3=level3, **BUDGET)
    return TestClient(api.create_app(deps, access=open_access()))


def test_level3_returns_route_filings_steps_and_cost():
    seen = []

    def level3(question, dims, k, budget):
        seen.append((question, dims, k))
        return LEVEL3_RESULT

    r = level3_client(level3).post("/ask", json={"question": "Which companies mention TSMC?", "level": 3})
    assert r.status_code == 200
    body = r.json()
    assert seen == [("Which companies mention TSMC?", 1024, 8)] and type(seen[0][0]) is str
    assert body["level"] == 3 and body["companies"] == ["AAPL"] and body["refused"] is False
    # router and router_call_cap: M5 (D61). A result without a router field came from the keyword router.
    assert body["route"] == {"path": "many", "reason": LEVEL3_RESULT["reason"], "call_cap": 30,
                             "router": "keyword", "router_call_cap": 0,
                             "tickers": [], "fiscal_years": [], "fallback": "",   # M5 S5 (route note)
                             "terms": [], "relation": ""}                          # M6 T6b: empty at Level 3
    assert [f["verdict"] for f in body["filings_searched"]] == ["yes", "no"]
    assert body["step_count"] == 7 and body["cost_usd"] == pytest.approx(0.0021)
    assert body["quotes"][0]["status"] == "exact" and body["tokens"] == {"input": 1700, "output": 50}
    assert "does not give investment advice" in body["notice"]


def test_level3_takes_quotes_from_the_answer_step_on_the_level2_path():
    result = {**LEVEL3_RESULT, "path": "level2", "reason": "no multi-filing wording", "accessions": [],
              "filings_searched": [], "step_count": 2,
              "steps": [{"kind": "route", "input_tokens": 0, "output_tokens": 0},
                        {"kind": "answer", "input_tokens": 1000, "output_tokens": 40,
                         "outputs": {"retrieved": ["acc1:00001"], "quotes": LEVEL3_RESULT["quotes"]}}]}
    result.pop("quotes")
    body = level3_client(lambda q, d, k, budget: result).post("/ask", json={"question": "Apple supplier risk?",
                                                                     "level": 3}).json()
    assert body["route"]["call_cap"] == 1 and body["retrieved"] == ["acc1:00001"]
    assert body["quotes"] == LEVEL3_RESULT["quotes"]


def test_level3_not_configured_is_503():
    r = level3_client(None).post("/ask", json={"question": "Which companies mention TSMC?", "level": 3})
    assert r.status_code == 503


class ThrottlingException(Exception):
    pass


def test_a_level3_model_error_is_502_with_only_the_error_type(caplog):
    calls = []

    def level3(question, dims, k, budget):
        calls.append(1)
        raise ThrottlingException("rate exceeded for host db.internal:5433 user filings")

    with caplog.at_level("ERROR", logger="procrisk.api"):
        r = level3_client(level3).post("/ask", json={"question": "Which companies mention TSMC?", "level": 3})
    assert r.status_code == 502 and calls == [1]   # one attempt, no retry
    assert "ThrottlingException" in r.json()["detail"]
    assert "5433" not in r.json()["detail"] and "filings" not in r.json()["detail"]
    assert "db.internal:5433" in caplog.text        # the full text stays in the server log


def test_a_level3_spending_cap_is_429_with_a_fixed_message():
    from procrisk.agent.budget import RunCapReached

    def level3(question, dims, k, budget):
        raise RunCapReached("a deepseek.v3.2 call could pass the run cap of USD 0.25 (spent USD 0.240000)")

    r = level3_client(level3).post("/ask", json={"question": "Which companies mention TSMC?", "level": 3})
    assert r.status_code == 429
    # Neutral since M6 T6b, because Level 4 uses the same message (PR #150 review).
    assert r.json()["detail"] == "The spending cap for one question was reached. No answer was given."


def test_level3_quotes_follow_the_path_not_the_steps():
    stray = {"kind": "answer", "input_tokens": 0, "output_tokens": 0,
             "outputs": {"retrieved": ["x:1"], "quotes": []}}
    result = {**LEVEL3_RESULT, "steps": LEVEL3_RESULT["steps"] + [stray]}
    body = level3_client(lambda q, d, k, budget: result).post("/ask", json={"question": "Which companies mention X?",
                                                                     "level": 3}).json()
    assert body["quotes"] == LEVEL3_RESULT["quotes"] and body["retrieved"] == []


def test_level3_shows_not_searched_and_the_outside_path():
    result = {**LEVEL3_RESULT, "filings_searched": LEVEL3_RESULT["filings_searched"][:1] + [
        {"accession": "acc3", "ticker": "PFE", "fiscal_year": 2026, "verdict": "not_searched", "quote": "",
         "chunk_id": "", "searches": 0, "note": "call cap reached"}]}
    body = level3_client(lambda q, d, k, budget: result).post("/ask", json={"question": "Which companies mention X?",
                                                                     "level": 3}).json()
    assert body["filings_searched"][1]["verdict"] == "not_searched"
    outside = {"path": "outside", "reason": "fiscal 2019 is outside the filings held for INTC", "accessions": [],
               "reply": {"answer": "The question names fiscal 2019, which is outside the 40 filings in this demo.",
                         "value": None, "companies": [], "quotes": [], "refused": True, "format_error": False},
               "quotes": [], "filings_searched": [], "step_count": 2, "cost_usd": 0.0,
               "steps": [{"kind": "route", "input_tokens": 0, "output_tokens": 0},
                         {"kind": "refuse", "input_tokens": 0, "output_tokens": 0}]}
    body = level3_client(lambda q, d, k, budget: outside).post("/ask", json={"question": "Intel fiscal 2019 mentions?",
                                                                      "level": 3}).json()
    assert body["route"] == {"path": "outside", "reason": outside["reason"], "call_cap": 0,
                             "router": "keyword", "router_call_cap": 0,
                             "tickers": [], "fiscal_years": [], "fallback": "",
                             "terms": [], "relation": ""}          # M6 T6b: empty at Level 3
    assert body["refused"] is True and body["cost_usd"] == 0.0


def test_odd_model_json_is_cleaned_not_a_500(monkeypatch):
    def odd_model(prompt):
        return {"text": json.dumps({"answer": 42, "value": None, "companies": "AAPL", "quotes": [],
                                    "refused": False}), "input_tokens": 5, "output_tokens": 3}

    app = api.create_app(api.Deps(connect=fake_connect, embed=lambda q, d: ("[0]", 7), call_model=odd_model,
                                  aliases={"AAPL": ["Apple"]}, **BUDGET),
                         access=open_access())
    monkeypatch.setattr(api.retrieve, "level2", lambda *a, **k: ([CHUNK], api.retrieve.Filters(["AAPL"], [])))
    r = TestClient(app).post("/ask", json={"question": "What supplier risk does Apple describe?"})
    assert r.status_code == 200 and r.json()["answer"] == "42" and r.json()["companies"] == ["AAPL"]
    result = {**LEVEL3_RESULT, "reply": {**LEVEL3_RESULT["reply"], "answer": 7, "companies": "AAPL"}}
    body = level3_client(lambda q, d, k, budget: result).post("/ask", json={"question": "Which companies mention X?",
                                                                     "level": 3}).json()
    assert body["answer"] == "7" and body["companies"] == ["AAPL"]


def test_the_corpus_cache_loads_once_and_sets_both_parts_together():
    import threading
    executed = []

    class CountingConn:
        def execute(self, sql, params=None):
            executed.append(sql)

            class R:
                def fetchall(self_inner):
                    return [("acc1", "AAPL", 2026)] if "fiscal_year" in sql else [("acc1", FILING)]
            return R()

    cache, lock = {}, threading.Lock()
    api.load_corpus(CountingConn(), cache, lock)
    api.load_corpus(CountingConn(), cache, lock)
    assert set(cache) == {"filings", "texts"} and len(executed) == 2
    assert cache["filings"] == [{"accession": "acc1", "ticker": "AAPL", "fiscal_year": 2026}]
    assert cache["texts"] == {"acc1": FILING}


def test_levels_0_to_2_have_the_level3_fields_empty_and_a_cost(client):
    # cost_usd is filled at every level since PR #49 (owner, 26 Nov 2026). UnlimitedBudget spends 0.
    body = client.post("/ask", json={"question": "What supplier risk does Apple describe?"}).json()
    assert body["route"] is None and body["filings_searched"] == []
    assert body["step_count"] is None and body["cost_usd"] == 0


def test_ask_has_a_typed_response_schema(client):
    schema = client.get("/openapi.json").json()
    ref = schema["paths"]["/ask"]["post"]["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    fields = schema["components"]["schemas"][ref.split("/")[-1]]["properties"]
    for name in ("notice", "level", "answer", "companies", "refused", "quotes", "tokens", "route",
                 "filings_searched", "step_count", "cost_usd"):
        assert name in fields


def test_level_5_is_refused(client):
    # Level 4 exists since M6 T6b (D80), so the first level that is refused is 5.
    assert client.post("/ask", json={"question": "Apple supplier risk?", "level": 5}).status_code == 422


def test_bad_input_refused(client):
    assert client.post("/search", json={"question": "Apple", "level": 0}).status_code == 422
    assert client.post("/search", json={"question": "Apple", "dims": 512}).status_code == 422
    assert client.post("/search", json={"question": "Apple", "k": 50}).status_code == 422
    assert client.post("/search", json={"question": "x"}).status_code == 422
