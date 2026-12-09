"""Limits that keep paid questions from tying up the server (security review 1, finding 7).

- At most MAX_PAID_AT_ONCE paid requests (/ask and /search) run at once. Any more get HTTP 503
  "busy" at once, before any call, instead of waiting in line.
- Each question has a time limit (QUESTION_TIME_LIMIT_SECONDS, 240, the owner's choice on
  26 Nov 2026, after learning that Level 3 gives no answer at the limit). After it, no new paid
  call starts: the budget refuses the reservation. The reply is HTTP 504 at every level. The
  frozen Level 3 code re-raises a refusal (agent/graph.py), so it gives no partial answer.
"""
import copy
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fastapi.testclient import TestClient  # noqa: E402
from test_api_access import CHUNK, CODE, Clock, FakeBudget, FakeConn  # noqa: E402

from procrisk import api  # noqa: E402

QUESTION = "What supplier risk does Apple describe?"
HEADERS = {"X-Access-Code": CODE}
LIMIT = 240


def client(monkeypatch, clock=None, max_paid=None, on_embed=None, level3=None, model_error=None, db=None):
    calls = {"connect": 0, "embed": 0, "model": 0, "level3": 0, "reserve": 0}
    clock = clock or Clock()
    db = db if db is not None else {"up": True, "chunks": 11336, "table": True}

    @contextmanager
    def connect():
        calls["connect"] += 1
        if not db["up"]:
            import psycopg
            raise psycopg.OperationalError("connection refused")
        yield FakeConn(db)

    def embed(q, d):
        calls["embed"] += 1
        if on_embed:
            on_embed()
        return "[0]", 7

    def model(prompt):
        calls["model"] += 1
        if model_error:
            raise model_error
        return {"text": json.dumps({"answer": "x", "value": None, "companies": [], "refused": False,
                                    "quotes": []}), "input_tokens": 5, "output_tokens": 5}

    monkeypatch.setattr(api.retrieve, "level2", lambda *a, **k: ([CHUNK], api.retrieve.Filters(["AAPL"], [])))
    deps = api.Deps(connect=connect, embed=embed, call_model=model, aliases={"AAPL": ["Apple"]},
                    budget=lambda level, kind: FakeBudget(calls), models={"answer": "a", "embed": "e"},
                    level3=level3)
    extra = {} if max_paid is None else {"max_paid": max_paid}
    c = TestClient(api.create_app(deps, access=api.AccessGuard(code=CODE), clock=clock, **extra),
                   raise_server_exceptions=False)
    c.calls, c.clock = calls, clock
    return c


def test_the_limits_are_four_requests_and_240_seconds():
    assert api.MAX_PAID_AT_ONCE == 4 and api.QUESTION_TIME_LIMIT_SECONDS == LIMIT


@pytest.mark.parametrize("path,body", [("/ask", {"question": QUESTION, "level": 2}),
                                       ("/search", {"question": QUESTION, "level": 2})])
def test_a_full_server_says_busy_before_any_call(monkeypatch, path, body):
    c = client(monkeypatch, max_paid=2)
    slots = c.app.state.paid_slots
    assert slots.acquire(blocking=False) and slots.acquire(blocking=False)   # two questions running
    r = c.post(path, json=body, headers=HEADERS)
    assert r.status_code == 503 and r.json() == {"detail": api.BUSY_MESSAGE}
    assert c.calls["embed"] == c.calls["model"] == c.calls["reserve"] == 0
    slots.release()
    assert c.post(path, json=body, headers=HEADERS).status_code == 200


def test_a_slot_is_given_back_after_errors_inside_the_request(monkeypatch):
    # Each error happens after the slot is taken (PR #56 review: input validation runs before).
    c = client(monkeypatch, max_paid=1)
    assert c.post("/ask", json={"question": QUESTION, "dims": 512}, headers=HEADERS).status_code == 422
    assert c.post("/ask", json={"question": QUESTION}, headers=HEADERS).status_code == 200
    broken = client(monkeypatch, max_paid=1, model_error=RuntimeError("model down"))
    assert broken.post("/ask", json={"question": QUESTION}, headers=HEADERS).status_code == 502
    assert broken.post("/search", json={"question": QUESTION}, headers=HEADERS).status_code == 200

    def level3(question, dims, k, budget):
        raise api.TimeLimitReached("x")
    l3 = client(monkeypatch, max_paid=1, level3=level3)
    assert l3.post("/ask", json={"question": QUESTION, "level": 3}, headers=HEADERS).status_code == 504
    assert l3.post("/ask", json={"question": QUESTION, "level": 2}, headers=HEADERS).status_code == 200


def test_free_endpoints_and_refused_codes_do_not_use_a_slot(monkeypatch):
    c = client(monkeypatch, max_paid=1)
    slots = c.app.state.paid_slots
    assert slots.acquire(blocking=False)
    assert c.get("/health").status_code == 200 and c.get("/version").status_code == 200
    assert c.post("/ask", json={"question": QUESTION}).status_code == 401   # no code: refused first


def test_a_starting_server_says_starting_not_busy(monkeypatch):
    c = client(monkeypatch, max_paid=1, db={"up": False, "chunks": 1, "table": True})
    assert c.app.state.paid_slots.acquire(blocking=False)
    r = c.post("/ask", json={"question": QUESTION}, headers=HEADERS)
    assert r.status_code == 503 and r.json() == {"detail": api.STARTING_MESSAGE}


def test_no_answer_call_starts_after_the_time_limit(monkeypatch):
    clock = Clock()
    c = client(monkeypatch, clock=clock, on_embed=lambda: setattr(clock, "now", clock.now + LIMIT + 1))
    r = c.post("/ask", json={"question": QUESTION, "level": 2}, headers=HEADERS)
    assert r.status_code == 504 and r.json() == {"detail": api.TIME_MESSAGE}
    assert c.calls["embed"] == 1 and c.calls["model"] == 0


def test_a_question_inside_the_time_limit_is_answered(monkeypatch):
    clock = Clock()
    c = client(monkeypatch, clock=clock, on_embed=lambda: setattr(clock, "now", clock.now + LIMIT - 1))
    assert c.post("/ask", json={"question": QUESTION, "level": 2}, headers=HEADERS).status_code == 200


def test_level3_gets_a_budget_with_the_time_limit(monkeypatch):
    clock, seen = Clock(), {}

    def level3(question, dims, k, budget):
        b = budget("3", "level3")
        with b.reserve("m", 10, 10) as r:            # inside the limit: allowed
            r.record(1, 1)
        clock.now += LIMIT + 1
        try:
            with b.reserve("m", 10, 10):
                seen["second"] = "ran"
        except api.TimeLimitReached:
            seen["second"] = "refused"
        return {"path": "outside", "reason": "r", "reply": {"refused": True}, "steps": [], "quotes": [],
                "filings_searched": [], "step_count": 0, "cost_usd": 0.0}

    c = client(monkeypatch, clock=clock, level3=level3)
    assert c.post("/ask", json={"question": QUESTION, "level": 3}, headers=HEADERS).status_code == 200
    assert seen["second"] == "refused"


def test_the_level3_question_embedding_is_under_the_time_limit(monkeypatch):
    # make_level3 passes the question's budget factory to make_vector_for (PR #56 review).
    clock, seen = Clock(), {}
    monkeypatch.setattr(api, "load_corpus", lambda conn, cache, lock: cache.update(filings=[], texts={}))

    class Embedder:
        def embed(self, text, dims):
            seen["embedded"] = True
            return [0.0], 3

    def build_deps(conn, vector_for, *rest, **kw):   # kw: router_name and on_error (M5)
        try:
            vector_for("q")
        except api.TimeLimitReached:
            seen["refused"] = True
        return "deps"
    monkeypatch.setattr(api.wiring, "build_deps", build_deps)
    monkeypatch.setattr(api, "run_level3", lambda q, deps: {"deps": deps})

    @contextmanager
    def connect():
        yield FakeConn()
    level3 = api.make_level3(connect, Embedder(), "embed-model", {}, "runtime", "answer-model")
    clock.now += LIMIT + 1
    level3("q?", 1024, 8, lambda level, kind: api.DeadlineBudget(FakeBudget({"reserve": 0}), 1000.0 + LIMIT, clock))
    assert seen == {"refused": True}


def test_a_time_limit_is_a_cap_for_the_frozen_level3_code():
    from procrisk.agent.budget import CapReached, RunCapReached
    assert issubclass(api.TimeLimitReached, RunCapReached) and issubclass(api.TimeLimitReached, CapReached)


def test_the_deadline_budget_can_be_copied():
    # PR #56 review: __getattr__ recursed on a half-built copy.
    b = api.DeadlineBudget(FakeBudget({"reserve": 0}), 10.0, Clock())
    assert copy.copy(b).spent_usd == 0.0


def test_the_page_waits_long_enough_for_the_time_limit():
    import re
    page = (Path(__file__).resolve().parent.parent / "src" / "procrisk" / "static" / "ask.html").read_text(
        encoding="utf-8")
    ms = int(re.search(r"AbortSignal\.timeout\((\d+)\)", page).group(1))
    # The limit, plus a call already running: up to 120 s to read and up to 60 s to connect
    # (botocore's default connect timeout [inference]).
    assert ms >= (api.QUESTION_TIME_LIMIT_SECONDS + 180) * 1000
