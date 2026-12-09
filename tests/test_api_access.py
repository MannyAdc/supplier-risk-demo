"""The access code on the paid endpoints (M3 task T004, FR-004, contracts/api.md, research R6).

POST /ask and POST /search need the header X-Access-Code. A missing or wrong code is HTTP 401
before any database, embedding or model call. After 20 failed tries within a minute (counted
for all clients together), each further failed try waits 2 seconds. A valid code is never
delayed. The code never appears in a log or a response.
"""
import asyncio
import json
import logging
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from procrisk import api  # noqa: E402

CODE = "Zq7-test-code-4f9a1c2e8b"   # a test dummy, not a real code  pragma: allowlist secret
CHUNK = {"chunk_id": "acc1:00001", "accession": "acc1", "ticker": "AAPL", "fiscal_year": 2026,
         "item": "1A", "text": "We rely on a limited number of suppliers for key components.", "score": 0.9}
FILING = "Intro.\nWe rely on a limited number of suppliers for key components.\nEnd."
QUESTION = "What supplier risk does Apple describe?"


class FakeConn:
    def __init__(self, db=None):
        self.db = db or {"chunks": 11336, "table": True}

    def execute(self, sql, params=None):
        class R:
            def __init__(self, rows):
                self.rows = rows

            def fetchone(self):
                return self.rows[0]

            def fetchall(self):
                return self.rows
        self.db.setdefault("sql", []).append(sql)
        if sql.startswith("SET "):
            return R([])
        if "EXISTS" in sql or "count(*)" in sql:
            if not self.db["table"]:
                raise psycopg.errors.UndefinedTable('relation "chunks" does not exist')
            if "EXISTS" in sql:
                return R([(self.db["chunks"] > 0, self.db.get("filings", 40) > 0)])
            return R([(self.db["chunks"],)])
        if "SELECT accession, text" in sql:
            return R([("acc1", FILING)])
        return R([("acc1",)])


class FakeBudget:
    spent_usd = 0.0

    def __init__(self, calls):
        self.calls = calls

    @contextmanager
    def reserve(self, model, worst_input, worst_output):
        self.calls["reserve"] += 1

        class Spend:
            def record(self, i, o):
                pass
        yield Spend()


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def make_client(monkeypatch, access=None, deployed=False, db=None, commit="unknown", clock=None):
    calls = {"connect": 0, "embed": 0, "model": 0, "level3": 0, "reserve": 0}
    db = db if db is not None else {"up": True, "chunks": 11336, "table": True}

    @contextmanager
    def connect():
        calls["connect"] += 1
        if not db["up"]:
            raise psycopg.OperationalError("connection refused")
        yield FakeConn(db)

    def embed(q, d):
        calls["embed"] += 1
        return "[0]", 7

    def model(prompt):
        calls["model"] += 1
        return {"text": json.dumps({"answer": "Few suppliers.", "value": None, "companies": [],
                                    "quotes": [{"chunk_id": "acc1:00001", "quote": CHUNK["text"]}],
                                    "refused": False}), "input_tokens": 50, "output_tokens": 10}

    def level3(q, d, k, budget):
        calls["level3"] += 1
        raise AssertionError("not reached in these tests")

    monkeypatch.setattr(api.retrieve, "level2", lambda *a, **k: ([CHUNK], api.retrieve.Filters(["AAPL"], [])))
    deps = api.Deps(connect=connect, embed=embed, call_model=model, aliases={"AAPL": ["Apple"]},
                    budget=lambda level, kind: FakeBudget(calls), models={"answer": "a", "embed": "e"},
                    level3=level3)
    if access is None:
        access = api.AccessGuard(code=CODE)
    clock = clock or Clock()
    readiness = api.Readiness(connect, clock=clock)
    c = TestClient(api.create_app(deps, access=access, deployed=deployed, commit=commit, readiness=readiness))
    c.calls = calls
    c.db = db
    c.clock = clock
    return c


NO_CALLS = {"connect": 0, "embed": 0, "model": 0, "level3": 0, "reserve": 0}
PAID = [("/ask", {"question": QUESTION, "level": 2}),
        ("/ask", {"question": QUESTION, "level": 3}),
        ("/search", {"question": QUESTION, "level": 2})]


@pytest.mark.parametrize("path,body", PAID)
@pytest.mark.parametrize("headers", [{}, {"X-Access-Code": "wrong"}, {"X-Access-Code": ""},
                                     {"X-Access-Code": CODE + "x"}, {"X-Access-Code": CODE[:-1]}])
def test_missing_or_wrong_code_is_401_before_any_call(monkeypatch, path, body, headers):
    c = make_client(monkeypatch)
    r = c.post(path, json=body, headers=headers)
    assert r.status_code == 401
    assert r.json() == {"detail": api.ACCESS_MESSAGE}
    assert c.calls == NO_CALLS


def test_valid_code_reaches_ask_and_search(monkeypatch):
    c = make_client(monkeypatch)
    r = c.post("/ask", json={"question": QUESTION, "level": 2}, headers={"X-Access-Code": CODE})
    assert r.status_code == 200 and r.json()["answer"] == "Few suppliers."
    r = c.post("/search", json={"question": QUESTION, "level": 2}, headers={"x-access-code": CODE})
    assert r.status_code == 200 and r.json()["results"][0]["chunk_id"] == "acc1:00001"


def test_health_needs_no_code(monkeypatch):
    c = make_client(monkeypatch)
    assert c.get("/health").status_code == 200


@pytest.mark.parametrize("path,body", PAID)
def test_no_code_set_is_503_before_any_call(monkeypatch, path, body):
    c = make_client(monkeypatch, access=api.AccessGuard(code=None))
    r = c.post(path, json=body, headers={"X-Access-Code": "anything"})
    assert r.status_code == 503 and r.json() == {"detail": api.NO_CODE_MESSAGE}
    assert c.calls == NO_CALLS


def test_not_required_on_purpose_lets_requests_through(monkeypatch):
    c = make_client(monkeypatch, access=api.AccessGuard(code=None, required=False))
    assert c.post("/ask", json={"question": QUESTION, "level": 2}).status_code == 200


def test_comparison_uses_compare_digest(monkeypatch):
    seen = []
    real = api.hmac.compare_digest

    def spy(a, b):
        seen.append((type(a), type(b)))
        return real(a, b)
    monkeypatch.setattr(api.hmac, "compare_digest", spy)
    c = make_client(monkeypatch)
    c.post("/search", json={"question": QUESTION, "level": 2}, headers={"X-Access-Code": "wrong"})
    c.post("/search", json={"question": QUESTION, "level": 2}, headers={"X-Access-Code": CODE})
    assert seen == [(bytes, bytes), (bytes, bytes)]


def slow_client(monkeypatch):
    clock, slept = Clock(), []

    async def fake_sleep(seconds):
        slept.append(seconds)
    guard = api.AccessGuard(code=CODE, clock=clock, sleep=fake_sleep)
    c = make_client(monkeypatch, access=guard)
    return c, clock, slept


def fail(c, **headers):
    return c.post("/search", json={"question": QUESTION, "level": 2},
                  headers={"X-Access-Code": "wrong", **headers})


def test_after_20_failed_tries_each_further_one_waits_2_seconds(monkeypatch):
    c, clock, slept = slow_client(monkeypatch)
    for _ in range(20):
        assert fail(c).status_code == 401
        clock.now += 1
    assert slept == []
    assert fail(c).status_code == 401
    assert slept == [2]
    assert fail(c).status_code == 401
    assert slept == [2, 2]


def test_a_valid_code_is_never_delayed_or_blocked(monkeypatch):
    c, clock, slept = slow_client(monkeypatch)
    for _ in range(30):
        fail(c)
    before = list(slept)
    r = c.post("/search", json={"question": QUESTION, "level": 2}, headers={"X-Access-Code": CODE})
    assert r.status_code == 200 and slept == before


def test_failed_tries_older_than_a_minute_are_not_counted(monkeypatch):
    c, clock, slept = slow_client(monkeypatch)
    for _ in range(20):
        fail(c)
    clock.now += 61
    fail(c)
    assert slept == []


def test_a_waiting_failed_try_does_not_hold_up_a_valid_one():
    # A real 2-second wait (no fake sleep): the valid check must not wait behind it.
    guard = api.AccessGuard(code=CODE)

    async def run():
        for _ in range(20):
            with pytest.raises(HTTPException):
                await guard.check("wrong")
        waiting = asyncio.create_task(guard.check("wrong"))
        await asyncio.sleep(0.05)   # the 21st failed try is now in its 2-second wait
        start = time.monotonic()
        await guard.check(CODE)
        elapsed = time.monotonic() - start
        still_waiting = not waiting.done()
        waiting.cancel()
        return elapsed, still_waiting

    elapsed, still_waiting = asyncio.run(run())
    assert still_waiting and elapsed < 0.1


@pytest.mark.parametrize("path", ["/ask", "/search"])
@pytest.mark.parametrize("code", [None, "wrong", CODE])
def test_a_declared_large_body_gets_413_whatever_the_code(monkeypatch, path, code):
    # Starlette's body limit (set through FastAPI's max_body_size) sees the Content-Length header
    # and replaces any reply with a plain-text 413, without reading the body (PR #46 review).
    c = make_client(monkeypatch)
    big = json.dumps({"question": "x" * (api.MAX_BODY_BYTES + 1)})
    headers = {"Content-Type": "application/json"} | ({"X-Access-Code": code} if code else {})
    r = c.post(path, content=big, headers=headers)
    assert r.status_code == 413 and r.text == "Content Too Large"
    assert c.calls == NO_CALLS


def test_a_chunked_large_body_with_a_valid_code_gets_413(monkeypatch):
    # The second guard: with a valid code the body is read, and the cap stops it (JSON reply).
    c = make_client(monkeypatch)

    def chunks():
        yield b'{"question": "'
        yield b"x" * (api.MAX_BODY_BYTES + 1)
        yield b'"}'
    r = c.post("/ask", content=chunks(), headers={"Content-Type": "application/json", "X-Access-Code": CODE})
    assert r.status_code == 413 and r.json() == {"detail": "Content Too Large"}
    assert c.calls == NO_CALLS


@pytest.mark.parametrize("path", ["/ask", "/search"])
def test_the_code_is_checked_before_the_body_is_read(monkeypatch, path):
    # Item 2 of the PR #45 review: a wrong code is refused first, so broken JSON gets 401, not 422.
    c = make_client(monkeypatch)
    r = c.post(path, content=b"{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 401 and r.json() == {"detail": api.ACCESS_MESSAGE}
    r = c.post(path, content=b"{not json", headers={"Content-Type": "application/json", "X-Access-Code": CODE})
    assert r.status_code == 422
    assert c.calls == NO_CALLS


def test_a_large_body_without_a_declared_size_and_a_wrong_code_is_401(monkeypatch):
    # No Content-Length (chunked): the size is only known by reading, and the body is never read.
    c = make_client(monkeypatch)

    def chunks():
        yield b'{"question": "'
        yield b"x" * (api.MAX_BODY_BYTES + 1)
        yield b'"}'
    r = c.post("/ask", content=chunks(), headers={"Content-Type": "application/json", "X-Access-Code": "wrong"})
    assert r.status_code == 401 and c.calls == NO_CALLS


def scope_for(path, headers=(), root_path=""):
    return {"type": "http", "method": "POST", "path": path, "headers": list(headers),
            "query_string": b"", "root_path": root_path}


def run_middleware(path, headers=(), guard=None, root_path=""):
    sent, inner_called = [], []

    async def inner(scope, receive, send):
        inner_called.append(scope["path"])

    async def receive():
        raise AssertionError("the request body must not be read")

    async def send(message):
        sent.append(message)
    mw = api.AccessMiddleware(inner, guard or api.AccessGuard(code=CODE))
    asyncio.run(mw(scope_for(path, headers, root_path), receive, send))
    return sent, inner_called


@pytest.mark.parametrize("path", ["/ask", "/search", "/ask/", "/search/"])
def test_the_middleware_refuses_without_reading_the_body(path):
    sent, inner_called = run_middleware(path, [(b"x-access-code", b"wrong")])
    assert inner_called == [] and sent[0]["status"] == 401


def test_the_middleware_passes_a_valid_code_and_the_open_paths():
    assert run_middleware("/ask", [(b"x-access-code", CODE.encode())])[1] == ["/ask"]
    assert run_middleware("/health")[1] == ["/health"]
    assert run_middleware("/health/")[1] == ["/health/"]
    assert run_middleware("/openapi.json")[1] == ["/openapi.json"]
    assert run_middleware("/version")[1] == ["/version"]


@pytest.mark.parametrize("path", ["/unknown", "/healthz", "/api/ask", "/ask/x", "/ask.html"])
def test_every_other_path_needs_the_code(path):
    # Fail closed (PR #46 review): only the listed open paths skip the check.
    sent, inner_called = run_middleware(path)
    assert inner_called == [] and sent[0]["status"] == 401


def test_a_root_path_cannot_skip_the_check():
    # uvicorn --root-path /api gives path "/api/ask", and the router strips the root path
    # (PR #46 review, starlette _utils.get_route_path). The check must still run.
    sent, inner_called = run_middleware("/api/ask", root_path="/api")
    assert inner_called == [] and sent[0]["status"] == 401


def test_the_middleware_gives_503_when_no_code_is_set():
    sent, inner_called = run_middleware("/search", guard=api.AccessGuard(code=None))
    assert inner_called == [] and sent[0]["status"] == 503


def test_the_open_paths_are_exactly_the_free_ones():
    # A path joins OPEN_PATHS only by changing this test on purpose. M4 task 11 (D49, contracts/
    # pages.md): the four page paths are exact paths, with no pattern, and need no code because
    # loading them makes no model call.
    assert api.OPEN_PATHS == {"/", "/favicon.ico", "/health", "/version", "/docs", "/docs/oauth2-redirect",
                              "/redoc", "/openapi.json",
                              "/companies", "/company", "/question", "/profiles.json"}


M4_PAGES = ("/companies", "/company", "/question", "/profiles.json")


@pytest.mark.parametrize("path", M4_PAGES)
def test_a_post_to_an_open_page_path_runs_nothing_and_costs_nothing(monkeypatch, path):
    # The middleware lets any method through on an open path, so a POST reaches FastAPI. It must
    # get 404 (no route yet) or 405 (a GET-only route), with no database, embedding or model call.
    c = make_client(monkeypatch)
    r = c.post(path, json={"question": QUESTION, "level": 3})
    assert r.status_code in (404, 405), r.status_code
    assert c.calls == NO_CALLS


def test_the_site_icon_is_open_and_empty(monkeypatch):
    # Browsers ask for it on each page load [inference]. It must not count as a failed code try.
    c = make_client(monkeypatch)
    r = c.get("/favicon.ico")
    assert r.status_code == 204 and r.content == b""


def test_every_route_is_open_on_purpose_or_guarded(monkeypatch):
    # Every route, any method: a free route must be in OPEN_PATHS. Every other route is guarded.
    from fastapi.routing import APIRoute
    app = make_client(monkeypatch).app
    paths = {r.path for r in app.routes if isinstance(r, APIRoute)}
    assert {"/ask", "/search"} <= paths
    assert not ({"/ask", "/search"} & api.OPEN_PATHS)
    assert paths - api.OPEN_PATHS == {"/ask", "/search"}


def test_every_route_on_an_open_path_only_reads(monkeypatch):
    # PR #88 review, finding 1: the middleware lets every method through on an open path, so a
    # later POST or PUT route there would run with no code and no limits. Only GET (and the HEAD
    # Starlette adds to its own docs routes) may sit on an open path.
    app = make_client(monkeypatch).app
    open_routes = [r for r in app.routes if getattr(r, "path", None) in api.OPEN_PATHS]
    assert {r.path for r in open_routes} >= {"/", "/health", "/version", "/question"}
    for r in open_routes:
        assert set(r.methods or ()) <= {"GET", "HEAD"}, (r.path, r.methods)


def test_head_and_options_on_an_open_page_cost_nothing(monkeypatch):
    # Finding 5: FastAPI GET routes do not answer HEAD, so it gets 405. That is safe.
    c = make_client(monkeypatch)
    for method in ("HEAD", "OPTIONS"):
        assert c.request(method, "/question").status_code == 405, method
    assert c.calls == NO_CALLS


def test_the_contract_states_the_status_codes_the_tests_check():
    # Finding 3: a POST gets 404 while a page has no route yet, and 405 once it has one.
    root = Path(__file__).resolve().parent.parent
    contract = (root / "specs" / "003-company-risk-profiles" / "contracts" / "pages.md").read_text(encoding="utf-8")
    assert "gets 404 until the page's route exists, then 405" in contract
    assert "HEAD and OPTIONS get 405" in contract


def test_a_normal_body_is_well_under_the_cap():
    biggest = json.dumps({"question": "x" * 500, "level": 3, "dims": 1024, "k": 20})
    assert len(biggest.encode()) * 10 < api.MAX_BODY_BYTES


def test_the_code_is_not_a_public_attribute():
    guard = api.AccessGuard(code=CODE)
    assert not hasattr(guard, "code")
    assert CODE not in repr(guard) and CODE not in str(vars(guard).keys())


def test_forwarded_address_headers_are_not_trusted(monkeypatch):
    # The count is global: a client cannot get a fresh count by claiming another address.
    c, clock, slept = slow_client(monkeypatch)
    for i in range(20):
        fail(c, **{"X-Forwarded-For": f"10.0.0.{i}", "X-Real-IP": f"10.0.1.{i}"})
    fail(c, **{"X-Forwarded-For": "10.9.9.9", "X-Real-IP": "10.9.9.9"})
    assert slept == [2]


def test_the_code_never_appears_in_logs_or_responses(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    c, clock, slept = slow_client(monkeypatch)
    near = CODE[:-1] + "Q"   # a wrong code that is almost right
    replies = []
    for _ in range(22):
        replies.append(c.post("/ask", json={"question": QUESTION, "level": 2}, headers={"X-Access-Code": near}))
    replies.append(c.post("/ask", json={"question": QUESTION, "level": 2}, headers={"X-Access-Code": CODE}))
    replies.append(c.post("/search", json={"question": QUESTION, "level": 2}, headers={"X-Access-Code": CODE}))
    replies.append(c.get("/health"))
    no_code = make_client(monkeypatch, access=api.AccessGuard(code=None))
    replies.append(no_code.post("/ask", json={"question": QUESTION}, headers={"X-Access-Code": CODE}))
    for r in replies:
        assert CODE not in r.text and near not in r.text
        assert all(CODE not in v and near not in v for v in r.headers.values())
    assert CODE not in caplog.text and near not in caplog.text


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_docs_are_off_when_deployed(monkeypatch, path):
    assert make_client(monkeypatch, deployed=True).get(path).status_code == 404
    assert make_client(monkeypatch, deployed=False).get(path).status_code == 200


# Settings (read once when the server starts)

def clear(monkeypatch):
    for name in ("ACCESS_CODE", "ACCESS_CODE_REQUIRED", "DEPLOYED"):
        monkeypatch.delenv(name, raising=False)


def accepts(guard, code) -> bool:
    try:
        asyncio.run(guard.check(code))
        return True
    except HTTPException:
        return False


def test_settings_default_to_required_and_not_deployed(monkeypatch):
    clear(monkeypatch)
    guard = api.access_from_env()
    assert guard.code_set is False and guard.required is True
    assert api.deployed_from_env() is False


def test_settings_read_the_code(monkeypatch):
    clear(monkeypatch)
    monkeypatch.setenv("ACCESS_CODE", CODE)
    guard = api.access_from_env()
    assert guard.code_set is True and accepts(guard, CODE) and not accepts(guard, "wrong")


def test_empty_code_counts_as_not_set(monkeypatch):
    clear(monkeypatch)
    monkeypatch.setenv("ACCESS_CODE", "   ")
    assert api.access_from_env().code_set is False


@pytest.mark.parametrize("value,expected", [("false", False), ("FALSE", False), (" true ", True)])
def test_required_can_be_turned_off_on_purpose(monkeypatch, value, expected):
    clear(monkeypatch)
    monkeypatch.setenv("ACCESS_CODE_REQUIRED", value)
    assert api.access_from_env().required is expected


@pytest.mark.parametrize("name", ["ACCESS_CODE_REQUIRED", "DEPLOYED"])
@pytest.mark.parametrize("value", ["no", "0", "off", "yes"])
def test_bad_true_false_settings_fail_with_the_setting_name(monkeypatch, name, value):
    clear(monkeypatch)
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name):
        api.access_from_env() if name == "ACCESS_CODE_REQUIRED" else api.deployed_from_env()


@pytest.mark.parametrize("short", ["short-code-1234",          # 15 characters  pragma: allowlist secret
                                   "a-21-character-code-x"])   # 21 characters  pragma: allowlist secret
def test_a_short_code_is_refused_without_showing_it(monkeypatch, short):
    # 22 URL-safe characters carry about 132 bits. R6 asks for at least 128 (PR #45 review).
    assert api.MIN_CODE_LENGTH == 22
    clear(monkeypatch)
    monkeypatch.setenv("ACCESS_CODE", short)
    with pytest.raises(ValueError, match="ACCESS_CODE") as e:
        api.access_from_env()
    assert short not in str(e.value)


def test_a_22_character_code_is_accepted(monkeypatch):
    clear(monkeypatch)
    monkeypatch.setenv("ACCESS_CODE", "a-22-character-code-xy")   # pragma: allowlist secret
    assert api.access_from_env().code_set is True


def test_deployed_without_a_code_warns_at_start(monkeypatch, caplog):
    # It still starts and answers 503 (fails closed), but the log says why at once.
    clear(monkeypatch)
    monkeypatch.setenv("DEPLOYED", "true")
    with caplog.at_level(logging.WARNING, logger="procrisk.api"):
        guard = api.access_from_env()
    assert guard.code_set is False
    assert "ACCESS_CODE is not set" in caplog.text


def test_no_warning_when_a_code_is_set_or_not_deployed(monkeypatch, caplog):
    clear(monkeypatch)
    with caplog.at_level(logging.WARNING, logger="procrisk.api"):
        api.access_from_env()
        monkeypatch.setenv("DEPLOYED", "true")
        monkeypatch.setenv("ACCESS_CODE", CODE)
        api.access_from_env()
    assert caplog.text == ""


def test_deployed_app_cannot_turn_the_code_off(monkeypatch):
    clear(monkeypatch)
    monkeypatch.setenv("DEPLOYED", "true")
    monkeypatch.setenv("ACCESS_CODE_REQUIRED", "false")
    with pytest.raises(ValueError, match="ACCESS_CODE_REQUIRED"):
        api.access_from_env()


def test_deployed_setting(monkeypatch):
    clear(monkeypatch)
    monkeypatch.setenv("DEPLOYED", "true")
    assert api.deployed_from_env() is True


# Starting state (M3 task T005, contracts/api.md, research R11)

ASK = {"question": QUESTION, "level": 2}
WITH_CODE = {"X-Access-Code": CODE}


def test_health_says_starting_while_the_database_is_down(monkeypatch):
    c = make_client(monkeypatch, db={"up": False, "chunks": 11336, "table": True})
    r = c.get("/health")
    assert r.status_code == 503 and r.json() == {"status": "starting"}


@pytest.mark.parametrize("db", [{"up": True, "chunks": 11336, "table": False},                # restore not started
                                {"up": True, "chunks": 0, "table": True},                    # chunks not loaded
                                {"up": True, "chunks": 11336, "filings": 0, "table": True}])  # filings not loaded
def test_health_says_starting_until_both_tables_are_loaded(monkeypatch, db):
    # The API reads chunks and filings, so both must hold rows (PR #47 review).
    r = make_client(monkeypatch, db=db).get("/health")
    assert r.status_code == 503 and r.json() == {"status": "starting"}


@pytest.mark.parametrize("path,body", PAID)
def test_paid_endpoints_say_starting_with_no_paid_call(monkeypatch, path, body):
    c = make_client(monkeypatch, db={"up": False, "chunks": 11336, "table": True})
    r = c.post(path, json=body, headers=WITH_CODE)
    assert r.status_code == 503 and r.json() == {"detail": api.STARTING_MESSAGE}
    assert api.STARTING_MESSAGE == "The demo is starting. Try again in a minute."
    assert {k: v for k, v in c.calls.items() if k != "connect"} == {"embed": 0, "model": 0, "level3": 0,
                                                                     "reserve": 0}


def test_the_code_is_checked_before_the_starting_state(monkeypatch):
    # A visitor without a code learns nothing about the server's state, and no database is touched.
    c = make_client(monkeypatch, db={"up": False, "chunks": 11336, "table": True})
    r = c.post("/ask", json=ASK)
    assert r.status_code == 401 and c.calls == NO_CALLS


def test_it_becomes_ready_when_the_database_answers(monkeypatch):
    c = make_client(monkeypatch, db={"up": False, "chunks": 11336, "table": True})
    assert c.post("/ask", json=ASK, headers=WITH_CODE).status_code == 503
    c.db["up"] = True
    c.clock.now += api.Readiness.RETRY_SECONDS   # a failed check is remembered for a short time
    assert c.get("/health").json() == {"status": "ok", "chunks": 11336}
    assert c.post("/ask", json=ASK, headers=WITH_CODE).status_code == 200


def test_a_question_alone_can_end_the_starting_state(monkeypatch):
    # No /health call is needed: the first question after the database is up is answered.
    c = make_client(monkeypatch, db={"up": False, "chunks": 11336, "table": True})
    c.db["up"] = True
    assert c.post("/search", json=ASK, headers=WITH_CODE).status_code == 200


def test_once_ready_it_does_not_check_again_before_each_question(monkeypatch):
    c = make_client(monkeypatch)
    c.post("/search", json=ASK, headers=WITH_CODE)
    first = c.calls["connect"]
    c.post("/search", json=ASK, headers=WITH_CODE)
    assert c.calls["connect"] - first == 1   # only the search's own connection


# Version (M3 task T005, FR-011)

SHA = "0123456789abcdef0123456789abcdef01234567"


def test_version_gives_the_commit_and_the_start_time_without_a_code(monkeypatch):
    from datetime import datetime, timedelta, timezone
    before = datetime.now(timezone.utc).replace(microsecond=0)
    c = make_client(monkeypatch, commit=SHA, deployed=True)
    r = c.get("/version")
    assert r.status_code == 200 and set(r.json()) == {"commit", "started_at"}
    assert r.json()["commit"] == SHA
    started = datetime.fromisoformat(r.json()["started_at"])
    assert started.tzinfo is not None and before <= started <= before + timedelta(seconds=5)
    assert c.get("/version").json()["started_at"] == r.json()["started_at"]   # fixed at start


def test_version_works_while_the_database_is_down(monkeypatch):
    c = make_client(monkeypatch, commit=SHA, db={"up": False, "chunks": 11336, "table": True})
    assert c.get("/version").status_code == 200 and c.calls["connect"] == 0


@pytest.mark.parametrize("value,expected", [(None, "unknown"), ("", "unknown"), (SHA, SHA), (f" {SHA} ", SHA)])
def test_commit_setting(monkeypatch, value, expected):
    monkeypatch.delenv("GIT_COMMIT", raising=False)
    if value is not None:
        monkeypatch.setenv("GIT_COMMIT", value)
    assert api.commit_from_env() == expected


@pytest.mark.parametrize("value", ["abc123", SHA.upper(), SHA + "0", "main"])
def test_a_bad_commit_setting_fails_with_its_name(monkeypatch, value):
    monkeypatch.setenv("GIT_COMMIT", value)
    with pytest.raises(ValueError, match="GIT_COMMIT"):
        api.commit_from_env()


def test_the_image_takes_the_commit_as_a_build_argument():
    # After USER app, so the earlier layers stay cached across commits, and checked at build
    # time, so a bad CI value fails the build, not the paid instance (PR #47 review).
    lines = (Path(__file__).resolve().parent.parent / "Dockerfile").read_text().splitlines()
    pos = {key: next(i for i, line in enumerate(lines) if line.startswith(key))
           for key in ("USER app", 'ARG GIT_COMMIT=""', "RUN ", "ENV GIT_COMMIT=$GIT_COMMIT", "CMD ")}
    check = max(i for i, line in enumerate(lines) if line.startswith("RUN "))
    assert pos["USER app"] < pos['ARG GIT_COMMIT=""'] < check < pos["ENV GIT_COMMIT=$GIT_COMMIT"] < pos["CMD "]
    assert "^[0-9a-f]{40}$" in lines[check] and "exit 1" in lines[check]


# The readiness check itself (PR #47 review)

class SlowConnect:
    """A connect that can fail, raise, or wait, and counts its calls."""

    def __init__(self, db=None):
        self.db = db if db is not None else {"up": True, "chunks": 11336, "table": True}
        self.calls, self.error, self.wait = 0, None, None

    @contextmanager
    def __call__(self):
        self.calls += 1
        if self.wait is not None:
            self.wait.wait(5)
        if self.error is not None:
            raise self.error
        if not self.db["up"]:
            raise psycopg.OperationalError('password authentication failed for user "filings"')
        yield FakeConn(self.db)


def test_the_check_sets_time_limits_before_its_query():
    conn = SlowConnect()
    assert api.Readiness(conn, clock=Clock()).check()
    sql = conn.db["sql"]
    assert sql[0].startswith("SET lock_timeout") and sql[1].startswith("SET statement_timeout")
    assert "chunks" in sql[2] and "filings" in sql[2]


def test_a_failed_check_is_remembered_for_a_short_time():
    conn, clock = SlowConnect({"up": False, "chunks": 1, "table": True}), Clock()
    ready = api.Readiness(conn, clock=clock)
    assert not ready.check() and not ready.check()
    assert conn.calls == 1
    clock.now += api.Readiness.RETRY_SECONDS
    conn.db["up"] = True
    assert ready.check() and conn.calls == 2


def test_only_one_check_runs_at_a_time():
    import threading
    conn = SlowConnect()
    conn.wait = threading.Event()
    ready = api.Readiness(conn, clock=Clock())
    first = threading.Thread(target=ready.check)
    first.start()
    while conn.calls == 0:
        time.sleep(0.01)
    assert ready.check() is False   # the second caller does not wait or connect
    assert conn.calls == 1
    conn.wait.set()
    first.join(5)
    assert ready.check() is True and conn.calls == 1


def test_the_reason_is_logged_as_a_warning_at_most_once_a_minute(caplog):
    conn, clock = SlowConnect({"up": False, "chunks": 1, "table": True}), Clock()
    ready = api.Readiness(conn, clock=clock)
    with caplog.at_level(logging.WARNING, logger="procrisk.api"):
        ready.check()
        clock.now += api.Readiness.RETRY_SECONDS
        ready.check()
        assert caplog.text.count("password authentication failed") == 1
        clock.now += api.Readiness.WARN_EVERY_SECONDS
        ready.check()
    assert caplog.text.count("password authentication failed") == 2


def test_empty_tables_are_logged_too(caplog):
    with caplog.at_level(logging.WARNING, logger="procrisk.api"):
        api.Readiness(SlowConnect({"up": True, "chunks": 0, "table": True}), clock=Clock()).check()
    assert "empty" in caplog.text


def test_an_unexpected_error_is_raised_and_leaves_it_not_ready():
    conn = SlowConnect()
    conn.error = RuntimeError("a bug, not a database state")
    ready = api.Readiness(conn, clock=Clock())
    with pytest.raises(RuntimeError):
        ready.check()
    conn.error = None
    assert ready.check() is True   # the lock was released and nothing was latched


def test_after_ready_a_database_failure_is_an_error_not_starting(monkeypatch):
    # /health does not check the database again once ready (security review 1, finding 3), so it
    # stays "ok". A question then fails as an ordinary error, not as "starting".
    c = make_client(monkeypatch)
    assert c.get("/health").status_code == 200
    c.db["up"] = False
    client = TestClient(c.app, raise_server_exceptions=False)
    assert client.get("/health").json() == {"status": "ok", "chunks": 11336}
    r = client.post("/search", json=ASK, headers=WITH_CODE)
    # A short JSON 502 since the bug hunt (specs/011-api-guards-every-level, FR-004), a plain 500 before.
    assert r.status_code == 502 and "starting" not in r.text and r.headers["content-type"].startswith("application/json")


def test_health_after_ready_opens_no_connection(monkeypatch):
    # Anyone can call /health. Once ready, it must not open a database connection each time.
    c = make_client(monkeypatch)
    assert c.get("/health").status_code == 200
    before = c.calls["connect"]
    for _ in range(5):
        assert c.get("/health").json()["status"] == "ok"
    assert c.calls["connect"] == before


def test_a_count_that_fails_after_the_tables_check_leaves_it_not_ready():
    # PR #53 review: the EXISTS query passes, then count(*) hits a lock.
    class LockedCount(FakeConn):
        def execute(self, sql, params=None):
            if "count(*)" in sql:
                raise psycopg.errors.LockNotAvailable("canceling statement due to lock timeout")
            return super().execute(sql, params)

    @contextmanager
    def connect():
        yield LockedCount()
    check = api.Readiness(connect, clock=Clock())
    assert check.check() is False and check.is_ready is False and check.chunks is None


def test_health_gives_the_chunk_count_from_the_check(monkeypatch):
    c = make_client(monkeypatch, db={"up": True, "chunks": 123, "table": True})
    assert c.get("/health").json() == {"status": "ok", "chunks": 123}


@pytest.mark.parametrize("path", ["/health", "/version", "/", "/favicon.ico"])
def test_the_free_endpoints_use_no_worker_thread(monkeypatch, path):
    # Async endpoints run on the event loop, so a flood of paid requests that fills the worker
    # threads cannot block them (security review 1, findings 3 and 7).
    import inspect

    from fastapi.routing import APIRoute
    app = make_client(monkeypatch).app
    route = next(r for r in app.routes if isinstance(r, APIRoute) and r.path == path)
    assert inspect.iscoroutinefunction(route.endpoint)


# AWS credentials (M3 task T006, research R5)

def capture_session(monkeypatch):
    import boto3
    seen = []
    monkeypatch.setattr(boto3, "Session", lambda **kwargs: seen.append(kwargs) or "session")
    return seen


@pytest.mark.parametrize("value", [None, "", "   "])
def test_no_profile_name_when_the_setting_is_absent(monkeypatch, value):
    # On AWS no profile exists: boto3's default chain then finds the instance role
    # [read: botocore 1.44.10 credentials.py, create_credential_resolver].
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    if value is not None:
        monkeypatch.setenv("AWS_PROFILE", value)
    monkeypatch.delenv("AWS_REGION", raising=False)
    seen = capture_session(monkeypatch)
    assert api.aws_session() == "session"
    assert seen == [{"profile_name": None, "region_name": "ap-southeast-2"}]
    # botocore reads it itself (PR #48 review). Compared alone, so a failure never prints the environment.
    assert os.environ.get("AWS_PROFILE") is None


def offline_aws(monkeypatch, tmp_path):
    """Real boto3, but no AWS files and no instance metadata lookup. Building a client makes
    no network call. Nothing is read from the owner's AWS folder."""
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "missing-config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "missing-credentials"))
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    for name in ("AWS_PROFILE", "AWS_DEFAULT_PROFILE", "AWS_REGION"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("name", ["AWS_PROFILE", "AWS_DEFAULT_PROFILE"])
@pytest.mark.parametrize("value", [None, "", "   "])
def test_a_blank_profile_setting_does_not_break_the_real_boto3(monkeypatch, tmp_path, name, value):
    # PR #48 review: with profile_name=None, botocore still reads AWS_PROFILE and
    # AWS_DEFAULT_PROFILE, and a blank value raised ProfileNotFound.
    offline_aws(monkeypatch, tmp_path)
    if value is not None:
        monkeypatch.setenv(name, value)
    client = api.aws_session().client("bedrock-runtime")
    assert client.meta.region_name == "ap-southeast-2"


def test_a_named_profile_that_does_not_exist_still_fails_clearly(monkeypatch, tmp_path):
    import botocore.exceptions
    offline_aws(monkeypatch, tmp_path)
    monkeypatch.setenv("AWS_PROFILE", "no-such-profile")
    with pytest.raises(botocore.exceptions.ProfileNotFound):
        api.aws_session()


def test_the_profile_is_used_when_set(monkeypatch):
    monkeypatch.setenv("AWS_PROFILE", "proc-risk-assess")
    monkeypatch.setenv("AWS_REGION", "ap-southeast-2")
    seen = capture_session(monkeypatch)
    api.aws_session()
    assert seen == [{"profile_name": "proc-risk-assess", "region_name": "ap-southeast-2"}]


def test_the_real_wiring_uses_aws_session():
    # A text guard: _real_deps must get its session from aws_session(), never build its own.
    import inspect
    source = inspect.getsource(api._real_deps)
    assert "aws_session()" in source and "boto3" not in source
