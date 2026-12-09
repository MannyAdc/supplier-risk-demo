"""Every paid call in the API reserves its worst case first (M3 task T003, FR-007, contracts/api.md).

Deps.budget(level, kind) returns a budget with RunBudget's interface (in the real app, a
SpendBudget backed by spend_log). These tests use a fake budget that records each
reservation and can refuse like the real one.
"""
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fastapi.testclient import TestClient  # noqa: E402

from procrisk import api  # noqa: E402
from procrisk.agent.budget import CapReached, RunCapReached, WorstCaseExceeded  # noqa: E402
from procrisk.spend import MonthCapReached, PeriodCapReached  # noqa: E402

CHUNK = {"chunk_id": "acc1:00001", "accession": "acc1", "ticker": "AAPL", "fiscal_year": 2026,
         "item": "1A", "text": "We rely on a limited number of suppliers for key components.", "score": 0.9}
FILING = "Intro.\nWe rely on a limited number of suppliers for key components.\nEnd."
QUESTION = "What supplier risk does Apple describe?"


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
        if "SELECT accession, text" in sql:
            return R([("acc1", FILING)])
        return R([("acc1",)])


@contextmanager
def fake_connect():
    yield FakeConn()


def fake_cost(i, o):
    """The fake price: 1 micro-dollar per input token, 2 per output token."""
    return (i + 2 * o) / 1_000_000


class FakeBudget:
    def __init__(self, log, level, kind, refuse=None, refuse_kind=None, exceed_kind=None):
        self.log, self.level, self.kind, self.refuse = log, level, kind, refuse
        self.refuse_kind, self.exceed_kind = refuse_kind, exceed_kind
        self.spent_usd = 0.0   # RunBudget's interface: the real cost recorded so far

    @contextmanager
    def reserve(self, model, worst_input, worst_output):
        if self.refuse is not None and self.refuse_kind in (None, self.kind):
            raise self.refuse
        entry = {"level": self.level, "kind": self.kind, "model": model,
                 "worst": (worst_input, worst_output), "recorded": None}
        self.log.append(("reserve", entry))
        budget = self

        class R:
            def record(_, i, o):
                entry["recorded"] = (i, o)
                budget.spent_usd += fake_cost(i, o)
        yield R()
        if self.exceed_kind == self.kind:
            raise WorstCaseExceeded("cost more than the worst case")


def open_access():
    """No access code, on purpose (tests/test_api_access.py covers the code itself)."""
    return api.AccessGuard(code=None, required=False)


def make_client(monkeypatch, refuse=None, refuse_kind=None, exceed_kind=None):
    log = []

    def embed(q, d):
        log.append(("embed", q))
        return "[0]", 9   # vector literal, input tokens

    def model(prompt):
        log.append(("model", None))
        return {"text": json.dumps({"answer": "Few suppliers.", "value": None, "companies": [],
                                    "quotes": [{"chunk_id": "acc1:00001", "quote": CHUNK["text"]}],
                                    "refused": False}), "input_tokens": 50, "output_tokens": 10}

    monkeypatch.setattr(api.retrieve, "level2", lambda *a, **k: ([CHUNK], api.retrieve.Filters(["AAPL"], [])))
    monkeypatch.setattr(api.retrieve, "level1", lambda *a, **k: [CHUNK])
    deps = api.Deps(connect=fake_connect, embed=embed, call_model=model, aliases={"AAPL": ["Apple"]},
                    budget=lambda level, kind: FakeBudget(log, level, kind, refuse, refuse_kind, exceed_kind),
                    models={"answer": "answer-model", "embed": "embed-model"})
    c = TestClient(api.create_app(deps, access=open_access()))
    c.log = log
    return c


def reservations(log):
    return [e for kind, e in log if kind == "reserve"]


def test_search_reserves_the_embedding_before_the_call(monkeypatch):
    c = make_client(monkeypatch)
    assert c.post("/search", json={"question": QUESTION}).status_code == 200
    assert [k for k, _ in c.log] == ["reserve", "embed"]
    r = reservations(c.log)[0]
    assert (r["level"], r["kind"], r["model"]) == ("search", "embedding", "embed-model")
    assert r["worst"] == (len(QUESTION), 0)
    assert r["recorded"] == (9, 0)   # the embedder's real token count (PR #43 review)


def test_ask_level2_reserves_embedding_then_answer_and_records_tokens(monkeypatch):
    c = make_client(monkeypatch)
    assert c.post("/ask", json={"question": QUESTION, "level": 2}).status_code == 200
    assert [k for k, _ in c.log] == ["reserve", "embed", "reserve", "model"]
    emb, ans = reservations(c.log)
    assert (emb["level"], emb["kind"]) == ("2", "embedding")
    assert (ans["level"], ans["kind"], ans["model"]) == ("2", "answer", "answer-model")
    assert ans["worst"][1] == api.ANSWER_MAX_TOKENS and ans["worst"][0] > len(QUESTION)
    assert ans["recorded"] == (50, 10)


WIDE = "Quelle est la dépendance d'Apple envers ses fournisseurs clés ? 供应商风险"   # several bytes per character


def test_the_embedding_worst_case_counts_utf8_bytes(monkeypatch):
    # Security review 1, finding 5: one character can be more than one token. One token per UTF-8
    # byte is a firmer bound than one per character.
    c = make_client(monkeypatch)
    assert c.post("/search", json={"question": WIDE}).status_code == 200
    assert reservations(c.log)[0]["worst"] == (len(WIDE.encode("utf-8")), 0)
    assert len(WIDE.encode("utf-8")) > len(WIDE)


def test_the_answer_worst_case_counts_utf8_bytes(monkeypatch):
    c = make_client(monkeypatch)
    assert c.post("/ask", json={"question": WIDE, "level": 2}).status_code == 200
    emb, ans = reservations(c.log)
    prompt = api.answer.build_prompt(WIDE, [CHUNK])
    assert emb["worst"] == (len(WIDE.encode("utf-8")), 0)
    assert ans["worst"] == (len(api.answer.SYSTEM.encode("utf-8")) + len(prompt.encode("utf-8")),
                            api.ANSWER_MAX_TOKENS)


@pytest.mark.parametrize("level,expected", [
    (2, fake_cost(9, 0) + fake_cost(50, 10)),   # the embedding plus the answer
    (1, fake_cost(9, 0) + fake_cost(50, 10)),
    (0, fake_cost(50, 10)),                     # no embedding at Level 0
])
def test_ask_levels_0_to_2_report_the_real_cost(monkeypatch, level, expected):
    # PR #49 review and the owner (26 Nov 2026): both the cost in USD and the tokens, at every level.
    body = make_client(monkeypatch).post("/ask", json={"question": QUESTION, "level": level}).json()
    assert body["cost_usd"] == pytest.approx(expected)
    assert body["tokens"] == {"input": 50, "output": 10}


def test_a_refusal_after_the_embedding_reports_the_embedding_cost(monkeypatch):
    c = make_client(monkeypatch)
    monkeypatch.setattr(api.retrieve, "level2", lambda *a, **k: ([], api.retrieve.Filters([], [])))
    body = c.post("/ask", json={"question": QUESTION, "level": 2}).json()
    assert body["refused"] and body["cost_usd"] == pytest.approx(fake_cost(9, 0))


def test_a_level0_refusal_before_any_call_costs_nothing(monkeypatch):
    body = make_client(monkeypatch).post("/ask", json={"question": "Which firm has the most debt?",
                                                       "level": 0}).json()
    assert body["refused"] and body["cost_usd"] == 0


def test_ask_level0_reserves_only_the_answer(monkeypatch):
    c = make_client(monkeypatch)
    assert c.post("/ask", json={"question": QUESTION, "level": 0}).status_code == 200
    assert [e["kind"] for e in reservations(c.log)] == ["answer"]


@pytest.mark.parametrize("error,message", [
    (PeriodCapReached("x"), api.PERIOD_MESSAGE),
    (MonthCapReached("x"), api.MONTH_MESSAGE),
    (RunCapReached("x"), api.CALL_MESSAGE),
])
def test_a_refused_reservation_is_429_before_any_paid_call(monkeypatch, error, message):
    c = make_client(monkeypatch, refuse=error)
    for path, body in (("/search", {"question": QUESTION}), ("/ask", {"question": QUESTION, "level": 2}),
                       ("/ask", {"question": QUESTION, "level": 0})):
        r = c.post(path, json=body)
        assert r.status_code == 429 and r.json()["detail"] == message
    assert not [k for k, _ in c.log if k in ("embed", "model")]


@pytest.mark.parametrize("error,status,message", [
    (PeriodCapReached("x"), 429, api.PERIOD_MESSAGE),
    (MonthCapReached("x"), 429, api.MONTH_MESSAGE),
    (CapReached("x"), 429, api.CAP_MESSAGE),
    (api.TimeLimitReached("x"), 504, api.TIME_MESSAGE),   # the frozen graph re-raises it (PR #56 review)
])
def test_level3_caps_map_to_the_right_message(monkeypatch, error, status, message):
    def level3(q, d, k, budget):
        raise error
    deps = api.Deps(connect=fake_connect, embed=lambda q, d: ("[0]", 7), call_model=lambda p: {}, aliases={},
                    budget=lambda level, kind: FakeBudget([], level, kind), models={"answer": "a", "embed": "e"},
                    level3=level3)
    r = TestClient(api.create_app(deps, access=open_access())).post("/ask", json={"question": QUESTION, "level": 3})
    assert r.status_code == status and r.json()["detail"] == message


def test_an_answer_refused_after_the_embedding_makes_no_model_call(monkeypatch):
    c = make_client(monkeypatch, refuse=PeriodCapReached("x"), refuse_kind="answer")
    r = c.post("/ask", json={"question": QUESTION, "level": 2})
    assert r.status_code == 429 and r.json()["detail"] == api.PERIOD_MESSAGE
    assert [k for k, _ in c.log] == ["reserve", "embed"]


def test_a_cost_above_the_worst_case_is_a_short_502(monkeypatch):
    # PR #43 review: WorstCaseExceeded gave a bare 500.
    for kind, path, body in (("answer", "/ask", {"question": QUESTION, "level": 2}),
                             ("embedding", "/search", {"question": QUESTION})):
        c = make_client(monkeypatch, exceed_kind=kind)
        r = c.post(path, json=body)
        assert r.status_code == 502 and r.json()["detail"] == api.WORST_CASE_MESSAGE


def test_the_cap_name_says_it_is_per_call_below_level3():
    # PR #43 review: at Levels 0 to 2 and /search, each budget covers one call.
    assert api.API_CALL_CAP_USD == api.API_LEVEL3_CAP_USD == 0.25
    assert "call" in api.CALL_MESSAGE


def test_bad_spend_settings_are_found_at_start(monkeypatch):
    # PR #43 review: a bad cap setting showed up only on the first paid request.
    monkeypatch.setenv("PERIOD_CAP_USD", "abc")
    with pytest.raises(ValueError, match="PERIOD_CAP_USD"):
        api.check_spend_settings()


# --- the real wiring, with fakes for AWS and the database (PR #43 review) -------------------

class FakeEmbedder:
    def __init__(self, log):
        self.log = log

    def embed(self, text, dims):
        self.log.append(("embed", text))
        return [0.0, 1.0], 11


def test_vector_for_reserves_then_embeds_once_per_text_and_records_tokens():
    log = []
    vector_for = api.make_vector_for(FakeEmbedder(log), lambda level, kind: FakeBudget(log, level, kind),
                                     "embed-model", 1024)
    vector_for("q one")
    vector_for("q one")
    assert [k for k, _ in log] == ["reserve", "embed"]
    r = reservations(log)[0]
    assert (r["level"], r["kind"], r["model"], r["worst"], r["recorded"]) == ("3", "embedding", "embed-model",
                                                                               (5, 0), (11, 0))


def test_the_level3_question_embedding_counts_utf8_bytes():
    # PR #55 review: the Level 3 question embedding is in api.py (not frozen), so it counts bytes too.
    log = []
    vector_for = api.make_vector_for(FakeEmbedder(log), lambda level, kind: FakeBudget(log, level, kind),
                                     "embed-model", 1024)
    vector_for(WIDE)
    assert reservations(log)[0]["worst"] == (len(WIDE.encode("utf-8")), 0)


def test_level3_gets_a_level3_budget_from_the_factory(monkeypatch):
    seen = {}
    monkeypatch.setattr(api, "load_corpus", lambda conn, cache, lock: cache.update(filings=[], texts={}))
    # The budget is the last positional argument. router_name and on_error come as keywords (M5).
    monkeypatch.setattr(api.wiring, "build_deps", lambda *a, **kw: seen.update(budget=a[-1], kw=kw) or "deps")
    monkeypatch.setattr(api, "run_level3", lambda q, deps: {"deps": deps})
    made = []

    def factory(level, kind):
        made.append((level, kind))
        return FakeBudget([], level, kind)

    # The budget factory comes with each question, so the API can add the time limit (finding 7).
    level3 = api.make_level3(fake_connect, FakeEmbedder([]), "embed-model", {}, "runtime", "answer-model")
    assert level3("question?", 1024, 8, factory) == {"deps": "deps"}
    assert ("3", "level3") in made and seen["budget"].kind == "level3"


def test_the_real_budget_factory_makes_spend_budgets():
    from procrisk.spend import SpendBudget
    b = api.make_budget({"host": "localhost"})("2", "answer")
    assert isinstance(b, SpendBudget) and (b.level, b.kind) == ("2", "answer")


def test_the_budget_is_required():
    with pytest.raises(TypeError):
        api.Deps(connect=fake_connect, embed=lambda q, d: ("[0]", 7), call_model=lambda p: {}, aliases={})
