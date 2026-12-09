"""HTTP API for the demo (FastAPI).

POST /ask and POST /search need the header X-Access-Code (M3 task T004, FR-004). A missing or
wrong code is HTTP 401 from AccessMiddleware, before the request body is read and before any
database, embedding or model call. Settings, read once at
start: ACCESS_CODE (random, at least 22 characters), ACCESS_CODE_REQUIRED (default true; false
only on purpose, for local use) and DEPLOYED (default false; true switches off /docs, /redoc and
/openapi.json, and does not allow ACCESS_CODE_REQUIRED=false).

Every paid call (an embedding or a model call) first reserves its worst case in a budget
from Deps.budget(level, kind). In the real app that is a SpendBudget backed by spend_log,
with caps per question, per switch-on period and per calendar month (M3 task T003). A
refusal is HTTP 429 before any paid call.

Endpoints:
  GET  /health   {"status": "ok", "chunks": n}, or HTTP 503 {"status": "starting"} until the
                 database answers with the chunks loaded. Until then /ask and /search are
                 HTTP 503 STARTING_MESSAGE (after the code check).
  GET  /version  {"commit": the GIT_COMMIT build argument or "unknown", "started_at": ISO time}
  GET  /         the story page (static/index.html), M4 task 6
  GET  /companies, /company?ticker=XXX
                 the overview and the company page (static/companies.html, company.html).
                 They read /profiles.json in the browser.
  GET  /question the question page (static/ask.html). Until M4 task 6 it was at /.
                 Every page has a strict Content-Security-Policy pinned to its own script and
                 style (load_page), and none opens a database connection or calls a model.
  GET  /profiles.json
                 the committed snapshot (scripts/build_snapshot.py), read once at start
  POST /search   retrieval only (Level 1 or 2). Costs one embedding call.
                 "score" is the cosine distance at Level 1 (lower is closer) and
                 the RRF score at Level 2 (higher is better).
  POST /ask      retrieval plus an answer from the ANSWER_MODEL setting, with
                 its quotes checked against the filing (at most 10 at Levels 0 to 2 and
                 on the Level 2 path of Levels 3 and 4). Levels 0 to 2 cost one model
                 call. Level 3 (M2) routes the question and may make several judge
                 calls, within its call cap and a per-question spending cap
                 (API_LEVEL3_CAP_USD). It returns the route, the filings searched with
                 their verdicts, the step count and the cost. Level 4 (M6, D80) is Level 3
                 with search words the model chooses and a many-companies two-year path,
                 under the same caps, and its question cap stops judging gracefully.
                 The response is typed (AskResponse), so it appears in the OpenAPI file.

Run:  uvicorn procrisk.api:app --app-dir src --port 8000
"""
import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import re
import threading
import time
from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import answer, retrieve, search_text
from .agent import assemble4, run_level3, wiring
from .agent.budget import CALL_CAPS, ROUTER_CALL_CAP, CapReached, RunCapReached, WorstCaseExceeded
from .htmltext import normalize
from .quotecheck import check_quote
from .spend import MonthCapReached, PeriodCapReached, SpendBudget, require_period_start

log = logging.getLogger("procrisk.api")

# Per question at Level 3 (owner's decision on the PR #27 review). The most one question cost
# in the M2 smoke runs was USD 0.065 (eval/results/level3_smoke_many_2026-11-25.txt, D-pillar-two).
API_LEVEL3_CAP_USD = 0.25
# The same value is the cap of each SpendBudget. At Level 3 one budget covers all the judge and
# answer calls of a question. At Levels 0 to 2 and /search, each budget covers one call (an
# embedding or an answer), so there it is a per-call cap, which one call never comes near
# (PR #43 review). The period and month caps are the limits that matter there.
API_CALL_CAP_USD = API_LEVEL3_CAP_USD
# The output limit of one Level 0 to 2 answer call (answer.call_model's default).
ANSWER_MAX_TOKENS = 800
# At most this many quotes of one answer are checked (security review 1, finding 1). The prompt
# asks for one to three. Extra quotes are still returned, with the status "not_checked".
MAX_QUOTES_CHECKED = 10
CAP_MESSAGE = "The spending cap for one question was reached. No answer was given."
CALL_MESSAGE = "The spending cap for one call was reached. No answer was given."
WORST_CASE_MESSAGE = ("The call cost more than its worst-case estimate. The cost was logged. "
                      "No answer was given.")
# contracts/api.md (M3)
PERIOD_MESSAGE = "This demo session has reached its spending limit. It resets at the next start."
MONTH_MESSAGE = "This month's spending limit for the demo is reached."
ACCESS_MESSAGE = "A valid access code is needed. See the README for how to ask for one."
NO_CODE_MESSAGE = "No access code is set on this server, so questions are switched off."
STARTING_MESSAGE = "The demo is starting. Try again in a minute."
_COMMIT_SHA = re.compile(r"[0-9a-f]{40}")


def commit_from_env() -> str:
    """The git commit of the image (build argument GIT_COMMIT, FR-011), or "unknown" when the
    image was built without one (a laptop build). A value that is not a full SHA stops the start."""
    raw = os.environ.get("GIT_COMMIT", "").strip()
    if not raw:
        return "unknown"
    if not _COMMIT_SHA.fullmatch(raw):
        raise ValueError("GIT_COMMIT must be a full 40-character lowercase commit SHA.")
    return raw


class Readiness:
    """The starting state (T005, research R11). The API is ready once the database answers and
    both tables it reads, chunks and filings, hold rows. A restore that has not started (no
    tables) or not finished (an empty table) still counts as starting (PR #47 review). Once
    ready, it stays ready and is not checked again: a database failure after that is an
    ordinary error, not "starting".

    While starting, only one check runs at a time (other callers get "not ready" at once,
    without waiting or connecting), and a failed check is remembered for RETRY_SECONDS. So a
    burst of /health calls cannot fill the worker threads that questions need. The query has a
    lock and statement time limit, because a restore can hold a table lock for a while. The
    reason is logged as a warning at most once every WARN_EVERY_SECONDS.

    The check that succeeds also counts the chunks once (`chunks`), so /health can answer from
    memory and never opens a connection after that (security review 1, finding 3). The corpus is
    fixed, so the count does not go stale."""

    RETRY_SECONDS = 2.0
    WARN_EVERY_SECONDS = 60.0
    QUERY = "SELECT EXISTS (SELECT 1 FROM chunks), EXISTS (SELECT 1 FROM filings)"

    def __init__(self, connect: Callable[[], Any], clock: Callable[[], float] = time.monotonic):
        self._connect, self._clock = connect, clock
        self._ready = False
        self._lock = threading.Lock()
        self._last_fail: float | None = None
        self._last_warn: float | None = None
        self.chunks: int | None = None

    @property
    def is_ready(self) -> bool:
        return self._ready

    def check(self) -> bool:
        if self._ready:
            return True
        if not self._lock.acquire(blocking=False):
            return False   # another check is running
        try:
            if self._last_fail is not None and self._clock() - self._last_fail < self.RETRY_SECONDS:
                return False
            if self._probe():
                self._ready = True   # only ever set to True
            else:
                self._last_fail = self._clock()
            return self._ready
        finally:
            self._lock.release()

    def _probe(self) -> bool:
        try:
            with self._connect() as conn:
                conn.execute("SET lock_timeout = '2s'")
                conn.execute("SET statement_timeout = '3s'")
                has_chunks, has_filings = conn.execute(self.QUERY).fetchone()
                if not (has_chunks and has_filings):
                    self._warn("the chunks or filings table is empty (restore not finished)")
                    return False
                self.chunks = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
        except psycopg.Error as e:   # not up yet, a table not restored yet, a lock, or bad settings
            self._warn(f"{type(e).__name__}: {e}")
            return False
        return True

    def _warn(self, reason: str) -> None:
        now = self._clock()
        if self._last_warn is None or now - self._last_warn >= self.WARN_EVERY_SECONDS:
            self._last_warn = now
            log.warning("Database not ready yet: %s", reason)

# Access code (research R6). The code is random (about 144 bits from secrets.token_urlsafe(18)),
# so guessing is not practical. The slow-down is global, because behind the HTTPS server every
# request comes from the same local address, and no forwarded-address header is trusted.
# 22 URL-safe characters carry about 132 bits when random. R6 asks for at least 128 (PR #45 review).
# The length check is only a floor: it cannot tell a random code from a chosen one.
MIN_CODE_LENGTH = 22
FAILS_BEFORE_DELAY = 20
FAIL_WINDOW_SECONDS = 60
FAIL_DELAY_SECONDS = 2
# The body size cap. The code check (AccessMiddleware) runs before the body is read, so this
# is a second guard, for requests with a valid code. The largest real request is well under 1 KB.
MAX_BODY_BYTES = 16_384


class AccessGuard:
    """Checks X-Access-Code. After FAILS_BEFORE_DELAY failed tries within FAIL_WINDOW_SECONDS
    (all clients together), each further failed try waits FAIL_DELAY_SECONDS before its 401.
    A valid code is never delayed. The wait is an asyncio sleep, so waiting tries hold no
    worker thread that a valid request needs. The code is never logged or returned.

    Limits: the number of waiting tries is not capped (each holds an open connection), and
    many tries sent in parallel are each delayed but not slowed in total. With a random code
    of 128 bits or more, guessing is still not practical (research R6)."""

    def __init__(self, code: str | None, required: bool = True,
                 clock: Callable[[], float] = time.monotonic, sleep=asyncio.sleep):
        self._code = code or None   # private, so it is not shown as a public value
        self.required = required
        self._clock, self._sleep = clock, sleep
        self._fails: deque = deque(maxlen=FAILS_BEFORE_DELAY)   # times of the latest failed tries
        self._lock = threading.Lock()

    @property
    def code_set(self) -> bool:
        return self._code is not None

    def __repr__(self) -> str:
        return f"AccessGuard(code_set={self.code_set}, required={self.required})"

    async def check(self, supplied: str | None) -> None:
        if self._code is None:
            if self.required:
                raise HTTPException(503, NO_CODE_MESSAGE)
            return
        if supplied is not None and hmac.compare_digest(supplied.encode(), self._code.encode()):
            return
        if supplied is None:
            # No header is not a guess. Since M4 the pages are open, so crawler and browser
            # requests (robots.txt, icons) would otherwise fill the window and slow real
            # visitors (security review 3, finding 3). An empty or wrong code still counts.
            raise HTTPException(401, ACCESS_MESSAGE)
        now = self._clock()
        with self._lock:
            delay = (len(self._fails) == FAILS_BEFORE_DELAY
                     and now - self._fails[0] < FAIL_WINDOW_SECONDS)
            self._fails.append(now)
        if delay:
            await self._sleep(FAIL_DELAY_SECONDS)
        raise HTTPException(401, ACCESS_MESSAGE)


# The only paths that skip the code check: none of them can cause a paid call. Every other path
# needs the code (fail closed, PR #46 review). tests/test_api_access.py pins this set, and fails
# if a route is neither in it nor one of the paid endpoints.
# M4 task 11 (docs/DECISIONS.md D49, specs/003-company-risk-profiles/contracts/pages.md): the
# page paths are exact paths with no pattern. Loading a page makes no model call. A POST to one
# of them reaches FastAPI and gets 404 or 405.
OPEN_PATHS = {"/", "/favicon.ico", "/health", "/version", "/docs", "/docs/oauth2-redirect", "/redoc",
              "/openapi.json",
              "/companies", "/company", "/question", "/profiles.json"}

# The free pages send at most this much between two starts of the server, about 9,000 loads of the largest file. So nobody can
# run up the bill by downloading them again and again (security review 3, finding 1). Caddy compresses, so less leaves the server.
OPEN_BYTES_PER_START = 5_000_000_000
OPEN_LIMIT_MESSAGE = "The demo has sent all the data it may send for now. The pages open again after its next start."

STATIC_DIR = Path(__file__).resolve().parent / "static"
PAGE_FILE = STATIC_DIR / "ask.html"
# M4 task 6 (contracts/pages.md): the profile pages, each at its own exact open path.
PROFILE_PAGES = {"/": "index.html", "/companies": "companies.html", "/company": "company.html"}
SNAPSHOT_FILE = STATIC_DIR / "profiles.json"
# The snapshot changes only with a new image, which needs a stop and start (D49). Ten minutes of
# browser cache keeps a visitor's second page fast and a new release visible soon after.
SNAPSHOT_CACHE = "public, max-age=600"


def load_page(path: Path | None = None) -> tuple[str, dict]:
    """A page and its security headers: the question page (T007) by default, or any other page
    file (M4 task 11). The page has exactly one inline <style> and one inline <script> block,
    and the Content-Security-Policy allows only those two, by their SHA-256 hashes, plus
    requests to this server. So no outside script, style, font or image can load, and injected
    markup could not run a script. A style= attribute is refused, because the hash-only
    style-src would block it and the page would look broken. The attribute check reads the tags
    only, outside the script and style blocks, and ignores case (PR #88 review, finding 2). The
    block search is case-sensitive and matches only bare <script> and <style> tags, so a page
    written another way is refused or loses that block. That fails safe: the CSP blocks it."""
    path = path or PAGE_FILE
    html = path.read_text(encoding="utf-8")
    markup = re.sub(r"<(script|style)>.*?</\1>", "", html, flags=re.S)
    if re.search(r"<[^>]*[\s/]style\s*=", markup, flags=re.I):
        raise ValueError(f"{path.name} must not use a style= attribute.")
    sources = {}
    for tag in ("script", "style"):
        blocks = re.findall(rf"<{tag}>(.*?)</{tag}>", html, flags=re.S)
        if len(blocks) != 1:
            raise ValueError(f"{path.name} must have exactly one <{tag}> block.")
        digest = base64.b64encode(hashlib.sha256(blocks[0].encode("utf-8")).digest()).decode()
        sources[tag] = f"'sha256-{digest}'"
    # Security review 3, finding 4: a page whose script never fetches may connect nowhere, and
    # the browser refuses any string passed where HTML or a script is expected (Trusted Types).
    # No page makes a Trusted Types policy, so none may be made (PR #110 review, finding 6).
    # Spotting fetch by its text fails safe: a page that loads data another way gets
    # connect-src 'none', and the browser blocks it (a test refuses the other ways).
    fetches = "fetch(" in re.findall(r"<script>(.*?)</script>", html, flags=re.S)[0]
    csp = "; ".join([
        "default-src 'none'",
        f"script-src {sources['script']}",
        f"style-src {sources['style']}",
        "connect-src 'self'" if fetches else "connect-src 'none'",
        "base-uri 'none'",
        "form-action 'none'",
        "frame-ancestors 'none'",
        "require-trusted-types-for 'script'",
        "trusted-types 'none'",
    ])
    return html, {"Content-Security-Policy": csp, "X-Content-Type-Options": "nosniff",
                  "Referrer-Policy": "no-referrer"}


class AccessMiddleware:
    """Checks the access code before FastAPI reads the request body (item 2 of the PR #45
    review). Every path needs the code except OPEN_PATHS (with or without a trailing slash),
    for any method. An open path with a trailing slash passes here and then gets 404, because
    the app does not redirect slashes (security review 3, finding 2). A refused request is answered here: its body is never read, and no
    endpoint, database, embedding or model call runs.

    The path is matched as the server sends it, with any root_path still in front. So under a
    root path such as /api, even /api/health needs the code. That fails closed: the router
    strips the root path [read: starlette _utils.get_route_path], and matching after that
    strip here could let a paid path through if the two ever differed.

    One exception comes from outside: a request whose Content-Length header is over
    MAX_BODY_BYTES gets a plain-text 413 from Starlette's body limit (set through FastAPI's
    max_body_size), which replaces any reply, still without reading the body
    [read: starlette middleware/body_limit.py]."""

    def __init__(self, app, access: AccessGuard):
        self.app, self.access = app, access
        self.open_bytes = 0                                  # what the free pages have sent since this start

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] == "http" and (scope["path"].rstrip("/") or "/") not in OPEN_PATHS:
            supplied = next((v.decode("latin-1") for k, v in scope["headers"] if k == b"x-access-code"), None)
            try:
                await self.access.check(supplied)
            except HTTPException as e:
                await JSONResponse({"detail": e.detail}, status_code=e.status_code)(scope, receive, send)
                return
        elif scope["type"] == "http" and scope["path"] not in ("/health", "/version"):
            if self.open_bytes >= OPEN_BYTES_PER_START:
                await JSONResponse({"detail": OPEN_LIMIT_MESSAGE}, status_code=429)(scope, receive, send)
                return

            async def counted(message):
                self.open_bytes += len(message.get("body", b""))
                await send(message)

            await self.app(scope, receive, counted)
            return
        await self.app(scope, receive, send)


def _true_false(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if raw == "":
        return default
    if raw in ("true", "false"):
        return raw == "true"
    raise ValueError(f"{name} must be true or false.")


def deployed_from_env() -> bool:
    return _true_false("DEPLOYED", False)


def access_from_env() -> AccessGuard:
    """The access settings, read once at start. Errors name the setting, never the code."""
    code = os.environ.get("ACCESS_CODE", "").strip() or None
    if code is not None and len(code) < MIN_CODE_LENGTH:
        raise ValueError(f"ACCESS_CODE is shorter than {MIN_CODE_LENGTH} characters. "
                         "Make a random one (see .env.example).")
    required = _true_false("ACCESS_CODE_REQUIRED", True)
    deployed = deployed_from_env()
    if not required and deployed:
        raise ValueError("ACCESS_CODE_REQUIRED=false is not allowed when DEPLOYED=true.")
    if deployed and code is None:
        # The server still starts, and /ask and /search answer 503 (fails closed).
        log.warning("DEPLOYED=true but ACCESS_CODE is not set. /ask and /search will answer 503.")
    return AccessGuard(code=code, required=required)


# Limits on paid requests (security review 1, finding 7). At most MAX_PAID_AT_ONCE run at once;
# any more get BUSY_MESSAGE at once. After QUESTION_TIME_LIMIT_SECONDS no new paid call starts
# (owner's choice, 26 Nov 2026: 240 s, so the slowest M2 Level 3 question, 181 s on a slow
# evening, still gets its answer). A call already running can still take up to its 120 s read
# timeout plus botocore's default connect timeout of 60 s [inference], so one question can last
# about 240 + 180 = 420 s at the very worst. Making Level 3's 30 sequential "many" calls run side
# by side would be the real speed fix; it changes frozen code and is left for a later milestone.
MAX_PAID_AT_ONCE = 4
QUESTION_TIME_LIMIT_SECONDS = 240
BUSY_MESSAGE = "The demo is busy with other questions. Try again in a minute."
TIME_MESSAGE = "This question took too long, so it was stopped. No answer was given."


class TimeLimitReached(RunCapReached):
    """The question's time limit is reached. A subclass of RunCapReached, so the frozen Level 3
    code treats it like its spending cap: it logs the step and re-raises (agent/graph.py), so the
    API replies 504 with no partial answer (PR #56 review). Note: the frozen wiring.CAP_ERRORS
    does not list this class, so an evaluation run through the API budget would count a time-limit
    stop as an error, not a cap."""


class DeadlineBudget:
    """A budget that refuses new reservations after a deadline, and otherwise passes everything
    to the budget it wraps (RunBudget's interface: reserve, spent_usd, cost_micro and so on)."""

    def __init__(self, inner, deadline: float, clock: Callable[[], float]):
        self._inner, self._deadline, self._clock = inner, deadline, clock

    def reserve(self, model: str, worst_input: int, worst_output: int):
        if self._clock() >= self._deadline:
            raise TimeLimitReached(f"the question's time limit of {QUESTION_TIME_LIMIT_SECONDS} s is reached")
        return self._inner.reserve(model, worst_input, worst_output)

    def __getattr__(self, name):
        # Only called for names not found on this object. Private names are never passed on, so a
        # half-built copy cannot recurse (PR #56 review).
        if name.startswith("_"):
            raise AttributeError(name)
        return getattr(self._inner, name)


def worst_tokens(text: str) -> int:
    """A worst-case input token count for reservations: one token per UTF-8 byte. One token per
    character was not a firm bound, because one character can be several tokens (security review
    1, finding 5). A byte-level tokenizer makes each token at least one byte [inference: the
    tokenizers were not read]. It is used for every embedding (Level 3's question embedding too)
    and the Level 0 to 2 answer call. The frozen Level 3 judge and answer nodes still use the
    character count."""
    return len(text.encode("utf-8"))


def _cap_http(e: CapReached, default: str) -> HTTPException:
    """The reply for a refused reservation: 504 for the time limit, else 429 for the period, the
    month, or the budget's own cap."""
    if isinstance(e, TimeLimitReached):
        return HTTPException(504, TIME_MESSAGE)
    if isinstance(e, PeriodCapReached):
        return HTTPException(429, PERIOD_MESSAGE)
    if isinstance(e, MonthCapReached):
        return HTTPException(429, MONTH_MESSAGE)
    return HTTPException(429, default)


def _worst_case_http(e: WorstCaseExceeded) -> HTTPException:
    """A call cost more than it reserved (PR #43 review). The real cost is already in spend_log."""
    log.error("Worst case exceeded: %s", e)
    return HTTPException(502, WORST_CASE_MESSAGE)


def check_spend_settings() -> None:
    """Build one SpendBudget so a bad PERIOD_CAP_USD, MONTH_CAP_USD, PERIOD_START or price file
    fails when the server starts, not on the first paid request (PR #43 review). No connection
    is opened."""
    SpendBudget(level="0", kind="answer", connect=lambda: None, question_cap_usd=API_CALL_CAP_USD)


def make_budget(conninfo: dict):
    """The real budget factory: a SpendBudget per call site. Each reservation opens its own new
    (idle) connection, as SpendBudget requires."""
    from . import db

    def budget(level: str, kind: str) -> SpendBudget:
        return SpendBudget(level=level, kind=kind, connect=lambda: db.connect(conninfo),
                           question_cap_usd=API_CALL_CAP_USD)
    return budget


def make_vector_for(embedder, budget, embed_model: str, dims: int, level: str = "3"):
    """The question embedding for Level 3 or 4: reserved first, made once per text, real tokens recorded.
    `level` labels the spend rows ("3" or "4")."""
    from . import embed
    vectors: dict = {}

    def vector_for(text: str) -> str:
        if text not in vectors:
            with budget(level, "embedding").reserve(embed_model, worst_tokens(text), 0) as spend:
                vec, tokens = embedder.embed(text, dims)
                spend.record(tokens, 0)
            vectors[text] = embed.vector_literal(vec)
        return vectors[text]
    return vector_for


def level3_router() -> str:
    """The LEVEL3_ROUTER setting: "ai" (the default since the AI router was measured better, M5
    task S11, D70) or "keyword" (the measured baseline). Any other value stops the server at start."""
    value = os.environ.get("LEVEL3_ROUTER", "ai").strip() or "ai"
    if value not in wiring.ROUTERS:
        raise ValueError(f"LEVEL3_ROUTER must be one of {', '.join(wiring.ROUTERS)}, not {value!r}")
    return value


def route_summary(r: dict) -> dict:
    """The route box of a Level 3 or 4 reply: the path, its call cap, who chose it, the router's own
    call cap (1 for an AI router, 0 for the keyword router, M5 research R5), the companies and
    fiscal years as checked by code, the fallback (contracts/route-note.md), and at Level 4 the
    search words and the relation (M6). The call cap comes from the route step when it is there,
    because Level 4's new path has its cap in router4, not in CALL_CAPS (D78)."""
    who = r.get("router", "keyword")
    route = next((s for s in r.get("steps", []) if s.get("kind") == "route"), {})
    cap = route.get("outputs", {}).get("call_cap", CALL_CAPS.get(r["path"], 0))
    # The search words are shown only where a word search ran: the per-filing paths with no
    # fallback, and a Level 2 route where the checked_no step counted the words, whether or not it
    # replaced the refusal (D81). An outside or fallback route runs none (PR #150 and #151 reviews).
    counted = any(s.get("kind") == "checked_no" for s in r.get("steps", []))
    searched = (r["path"] in ("two_years", "many", "many_two_years") and not r.get("fallback")) or counted
    return {"path": r["path"], "reason": r["reason"], "call_cap": cap,
            "router": who, "router_call_cap": ROUTER_CALL_CAP if who in ("ai", "ai4") else 0,
            "tickers": list(r.get("tickers") or []), "fiscal_years": list(r.get("fiscal_years") or []),
            "fallback": r.get("fallback") or "", "terms": list(r.get("terms") or []) if searched else [],
            "relation": r.get("relation") or ""}


def make_level3(connect, embedder, embed_model: str, aliases: dict, runtime, model_id: str,
                router_name: str = "ai"):
    """Level 3 for the API. The frozen Level 3 code gets a budget from the factory (kind level3)
    in place of RunBudget, which works because SpendBudget keeps RunBudget's interface (M3 T002).
    The factory comes with each question, so the API can wrap it with the question's time limit
    (security review 1, finding 7). With the AI router, a router call error takes the Level 2
    path for the visitor (`on_error="fallback"`), and the router call is paid from the same budget."""
    import threading
    cache: dict = {}   # the 40 filings and their texts, read once
    lock = threading.Lock()   # FastAPI runs sync endpoints in a thread pool

    def level3(question: str, dims: int, k: int, budget) -> dict:
        with connect() as conn:
            load_corpus(conn, cache, lock)
            vector_for = make_vector_for(embedder, budget, embed_model, dims)
            level3_deps = wiring.build_deps(conn, vector_for, dims, k, aliases, cache["filings"], cache["texts"],
                                            runtime, model_id, budget("3", "level3"),
                                            router_name=router_name, on_error="fallback",
                                            quote_checker=bounded_quote_checker(NORMALIZED))
            return run_level3(question, deps=level3_deps)
    return level3


def make_level4(connect, embedder, embed_model: str, aliases: dict, runtime, model_id: str):
    """Level 4 for the API (M6, D80), built like Level 3 (make_level3).

    - Its calls share one question budget from the factory, so the question limit holds. That
      limit stops judging gracefully (wiring4.api_cost_stop, D78). The month, period and time
      limits still stop the question.
    - Its spend rows say level "4". The kind stays "level3", because the spend table only allows
      the kinds answer, level3 and embedding (db/schema.sql), and changing it would need a database
      change on the server.
    - A router call error takes the Level 2 path for the visitor (`on_error="fallback"`).
    """
    import threading
    from .agent import graph4, wiring4
    cache: dict = {}
    lock = threading.Lock()

    def level4(question: str, dims: int, k: int, budget) -> dict:
        with connect() as conn:
            load_corpus(conn, cache, lock)
            vector_for = make_vector_for(embedder, budget, embed_model, dims, level="4")
            deps = wiring4.build_deps4(conn, vector_for, dims, k, aliases, cache["filings"], cache["texts"],
                                       runtime, model_id, budget("4", "level3"),
                                       on_error="fallback", cost_stop=wiring4.api_cost_stop,
                                       quote_checker=bounded_quote_checker(NORMALIZED))
            return graph4.run_graph4(question, deps)
    return level4

NOTICE = ("This tool explains what 10-K filings say. It does not give investment advice. "
          "A quote marked as found exists in the filing. That does not prove it supports the answer.")


class SearchRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    level: int = Field(default=2, ge=1, le=2)
    dims: int = Field(default=1024)
    k: int = Field(default=8, ge=1, le=20)


class AskRequest(SearchRequest):
    level: int = Field(default=2, ge=0, le=4)    # 4: M6 (D74, D80)
    k: int = Field(default=8, ge=1, le=20, description="How many pieces of text a search returns. A Level 2 answer (and one on "
                   "the Level 2 path of Levels 3 and 4) to a question about exactly one company uses up to 24,000 characters instead.")


class QuoteOut(BaseModel):
    chunk_id: str
    quote: str
    status: str               # exact, normalized, fragments, across_page_header (Level 4), not_found, too_short or not_checked
    in_cited_chunk: bool | None   # None: not checked (more than MAX_QUOTES_CHECKED quotes)
    source: str | None = None     # the company and year of the report, in words


class TokensOut(BaseModel):
    input: int
    output: int


class RouteOut(BaseModel):
    path: str                 # outside, level2, two_years, many, or at Level 4 many_two_years
    reason: str
    call_cap: int
    router: str = "keyword"   # who chose the path: "keyword", "ai" or "ai4" (M5, M6)
    router_call_cap: int = 0  # the AI router's own call, apart from call_cap (M5 research R5)
    tickers: list[str] = []   # as checked by code (contracts/route-note.md)
    fiscal_years: list[int] = []
    fallback: str = ""        # empty when the AI router's reply was used
    terms: list[str] = []     # Level 4: the search words the model chose (M6)
    relation: str = ""        # Level 4, many_two_years: both, older_only, newer_only or either


class FilingOut(BaseModel):
    accession: str
    ticker: str
    fiscal_year: int
    verdict: str              # yes, no, unclear or not_searched (never shown as no)
    quote: str = ""
    chunk_id: str = ""
    searches: int = 0
    note: str = ""


class AskResponse(BaseModel):
    notice: str
    level: int
    filters: dict | None = None
    answer: str | None = None
    value: Any = None
    companies: list[str] = []
    refused: bool | None = None
    reason: str | None = None
    format_error: bool | None = None
    quotes: list[QuoteOut] = []
    retrieved: list[str] = []
    tokens: TokensOut
    route: RouteOut | None = None             # Levels 3 and 4 only
    filings_searched: list[FilingOut] = []    # Levels 3 and 4 only
    step_count: int | None = None             # Levels 3 and 4 only
    not_decided: list[str] = []               # Level 4, many_two_years (D78)
    not_compared: list[dict] = []             # Level 4, many_two_years: {"ticker", "holds"} (D78)
    cost_usd: float | None = None             # every level: real tokens times config/prices.json


@dataclass
class Deps:
    connect: Callable[[], Any]          # returns a psycopg connection (context manager)
    embed: Callable[[str, int], tuple]  # question, dims -> (vector literal, input tokens)
    call_model: Callable[[str], dict]   # prompt -> {"text", "input_tokens", "output_tokens"}
    aliases: dict
    budget: Callable[[str, str], Any]   # level ("0" to "4" or "search"), kind -> a budget (RunBudget interface)
    models: dict                        # {"answer": model id, "embed": model id}, for pricing reservations
    # question text, dims, k, budget factory (with the time limit) -> Level 3 result
    level3: Callable[[str, int, int, Callable], dict] | None = None
    level4: Callable[[str, int, int, Callable], dict] | None = None   # the same, for Level 4 (M6)


def _search(conn, deps: Deps, req, level: str, budgets: Callable) -> tuple[list[dict], dict | None, float]:
    """Retrieval for one request: the chunks, the filters, and the real embedding cost in USD.
    `budgets` is the request's budget factory, with its time limit."""
    if req.dims not in (256, 1024):
        raise HTTPException(422, "dims must be 256 or 1024")
    if req.level == 0:
        return [], None, 0.0
    # Worst case: 1 token per UTF-8 byte (see worst_tokens). The real count is recorded after the call.
    budget = budgets(level, "embedding")
    with budget.reserve(deps.models["embed"], worst_tokens(req.question), 0) as spend:
        qvec, tokens = deps.embed(req.question, req.dims)
        spend.record(tokens, 0)
    # Exact search: about 11,000 chunks take milliseconds, and filtered queries
    # then always see every matching row.
    if req.level == 1:
        return retrieve.level1(conn, qvec, req.dims, req.k, exact=True), None, budget.spent_usd
    # POST /search shows the ranked pieces (k). An answer gets more text for a question about one company (D110).
    search = retrieve.level2 if level == "search" else search_text.level2_text
    chunks, filters = search(conn, req.question, qvec, req.dims, req.k, deps.aliases, exact=True)
    return chunks, filters.__dict__, budget.spent_usd


def _refusal(req, filters, reason: str, cost_usd: float) -> dict:
    return {"notice": NOTICE, "level": req.level, "filters": filters, "answer": None, "value": None,
            "companies": [], "refused": True, "reason": reason, "format_error": False, "quotes": [],
            "retrieved": [], "tokens": {"input": 0, "output": 0}, "cost_usd": cost_usd}


def _clean_answer(value) -> str | None:
    """The model's answer as text. A model can return a number here."""
    return None if value is None else str(value)


def _clean_companies(value) -> list[str]:
    """The model's company list as a list of text. A model can return one string or odd items."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(x) for x in value if x is not None]
    return [str(value)]


def report_names() -> dict:
    """Each report's number and its name in words, such as "Chevron, fiscal 2025 report", from the pages' own data file."""
    snap = json.loads(SNAPSHOT_FILE.read_text(encoding="utf-8"))
    return {f["accession"]: f"{c['name']}, fiscal {f['fiscal_year']} report" for c in snap["companies"] for f in c["filings"]}


def check_quotes_bounded(reply: dict, chunks: list[dict], texts: dict, cache: dict) -> list[dict]:
    """The quote check at Levels 0 to 2, and on the Level 2 path of Levels 3 and 4 through bounded_quote_checker,
    bounded (security review 1, finding 1, and specs/011-api-guards-every-level).

    Each filing is normalized once per process and kept in `cache` (accession -> (text,
    normalized text)). A filing whose text changed is normalized again. The corpus is fixed at
    40 filings (about 17.8 million characters, 18 MB as 1-byte strings; a filing with a character
    above U+00FF that survives normalizing takes 2 to 4 bytes per character), so this stays
    bounded. At most MAX_QUOTES_CHECKED quotes are checked. Items that are not quotes are dropped
    first, so they cannot use up the limit. Extra quotes are returned as "not_checked", with
    in_cited_chunk None (unknown).

    On the 40 real filings, 20 quotes at Level 0 took 59.8 s of CPU before. The API path now takes
    about 3 s on the first request (2.8 s and 3.1 s in two runs) and 0.2 s on later ones
    (measured 26 Nov 2026). The frozen
    check_quotes takes the check function as an argument, so the frozen files stay unchanged,
    and the results for checked quotes are the same (tests/test_quote_load.py)."""
    by_text = {}
    for acc, text in texts.items():
        entry = cache.get(acc)
        if entry is None or entry[0] != text:
            entry = (text, normalize(text))
            cache[acc] = entry
        # From this request's own entry, not a second read of the shared dict, where another request may
        # have stored a different text in between (specs/011, FR-008).
        by_text[text] = entry[1]

    def check(quote: str, text: str):
        return check_quote(quote, text, by_text.get(text))

    raw = reply.get("quotes") if isinstance(reply.get("quotes"), list) else []
    items = [q for q in raw if isinstance(q, dict)]
    checked = answer.check_quotes({**reply, "quotes": items[:MAX_QUOTES_CHECKED]},
                                  {c["chunk_id"]: c for c in chunks}, texts, check)
    extra = [{"chunk_id": str(q.get("chunk_id", "")), "quote": str(q.get("quote", "")),
              "status": "not_checked", "in_cited_chunk": None}
             for q in items[MAX_QUOTES_CHECKED:]]
    return checked + extra


# Each filing's text and normalized text, made once per process and shared by Levels 0 to 4, so one cleaned copy of
# the 40 filings is kept (specs/011-api-guards-every-level, research R3).
NORMALIZED: dict[str, tuple[str, str]] = {}


def bounded_quote_checker(cache: dict):
    """The quote checker that the API gives the Level 2 path of Levels 3 and 4 (wiring.make_level2_answer): the
    bounded check of Levels 0 to 2, with the shared cache (specs/011-api-guards-every-level, FR-001 and FR-002)."""
    def checker(reply: dict, chunks_by_id: dict, filing_texts: dict) -> list[dict]:
        # Only the filings of the retrieved chunks, not the whole corpus: check_quotes_bounded cleans up every text it
        # is given, and the first question would otherwise clean up all 40 filings (PR #228 review, round 2).
        cited = {c["accession"] for c in chunks_by_id.values()}
        texts = {acc: text for acc, text in filing_texts.items() if acc in cited}
        return check_quotes_bounded(reply, list(chunks_by_id.values()), texts, cache)
    return checker


def load_corpus(conn, cache: dict, lock) -> None:
    """Read the 40 filings and their texts once, under a lock, and set both parts together."""
    from .agent import router
    with lock:
        if cache:
            return
        filings = router.load_filings(conn)
        texts = dict(conn.execute("SELECT accession, text FROM filings").fetchall())
        cache.update(filings=filings, texts=texts)


def _ask_level3(deps: Deps, req, budgets: Callable, level: int = 3) -> dict:
    """Level 3 or 4 for one question. Only the question text reaches them (FR-011). `budgets` is
    the request's budget factory, with its time limit."""
    run = deps.level3 if level == 3 else deps.level4
    if run is None:
        raise HTTPException(503, f"Level {level} is not configured on this server.")
    if req.dims not in (256, 1024):
        raise HTTPException(422, "dims must be 256 or 1024")
    try:
        r = run(req.question, req.dims, req.k, budgets)
    except CapReached as e:
        raise _cap_http(e, CAP_MESSAGE)
    except WorstCaseExceeded as e:   # the contract's message, as at Levels 0 to 2 (specs/011-api-guards-every-level)
        raise _worst_case_http(e)
    except Exception as e:   # one attempt only. The full text stays in the server log, never in the reply.
        log.error("Level %s stopped: %s: %s", level, type(e).__name__, e)
        raise HTTPException(502, f"Level {level} stopped: {type(e).__name__}. Details are in the server log.")
    reply = r.get("reply") or {}
    ans = next((s for s in r["steps"] if s.get("kind") == "answer" and "outputs" in s), None)
    if r["path"] != "level2":
        ans = None   # the answer step belongs to the Level 2 path only
    # After a checked "no", the answer step's quotes are the refusing model's, and the reply has
    # none (D81, PR #151 review finding 4). What Level 2 retrieved is still shown.
    quotes = [] if assemble4.checked_no_used(r["steps"]) else (ans["outputs"]["quotes"] if ans else (r.get("quotes") or []))
    return {"notice": NOTICE, "level": level, "filters": None,
            "not_decided": _clean_companies(reply.get("not_decided")),
            "not_compared": [x for x in reply.get("not_compared") or [] if isinstance(x, dict)],
            "answer": _clean_answer(reply.get("answer")), "value": reply.get("value"),
            # A refusal says why, also when code refused without a model call.
            "reason": _clean_answer(reply.get("answer")) if reply.get("refused") else None,
            "companies": _clean_companies(reply.get("companies")), "refused": reply.get("refused"),
            "format_error": reply.get("format_error"),
            "quotes": quotes,
            "retrieved": ans["outputs"]["retrieved"] if ans else [],
            "tokens": {"input": sum(s.get("input_tokens", 0) for s in r["steps"]),
                       "output": sum(s.get("output_tokens", 0) for s in r["steps"])},
            "route": route_summary(r),
            "filings_searched": r["filings_searched"], "step_count": r["step_count"], "cost_usd": r["cost_usd"]}


def create_app(deps: Deps, *, access: AccessGuard, deployed: bool = False, commit: str = "unknown",
               readiness: Readiness | None = None, clock: Callable[[], float] = time.monotonic,
               max_paid: int = MAX_PAID_AT_ONCE) -> FastAPI:
    docs = {"docs_url": None, "redoc_url": None, "openapi_url": None} if deployed else {}
    # redirect_slashes=False: behind Caddy, Uvicorn sees http, so its slash redirect sent visitors
    # to http:// and repeated the Host header. A trailing slash is now "not found" (security
    # review 3, finding 2). It still never serves a second copy (PR #88 review, finding 4).
    app = FastAPI(title="Filings Q&A demo", version="0.1", max_body_size=MAX_BODY_BYTES,
                  redirect_slashes=False, **docs)
    app.add_middleware(AccessMiddleware, access=access)
    ready = readiness or Readiness(deps.connect)
    paid_slots = threading.BoundedSemaphore(max_paid)
    app.state.paid_slots = paid_slots   # read by the tests

    @contextmanager
    def paid_request():
        """One of the paid slots, or BUSY_MESSAGE at once. Yields the request's budget factory,
        whose budgets refuse new calls after the question's time limit (finding 7)."""
        if not paid_slots.acquire(blocking=False):
            raise HTTPException(503, BUSY_MESSAGE)
        try:
            deadline = clock() + QUESTION_TIME_LIMIT_SECONDS
            yield lambda level, kind: DeadlineBudget(deps.budget(level, kind), deadline, clock)
        finally:
            paid_slots.release()
    # Each filing's text and normalized text, made once per process and shared with Levels 3 and 4 (see NORMALIZED).
    normalized = NORMALIZED
    started_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def require_ready() -> None:
        # Runs after the access code check (the middleware), before any paid call.
        if not ready.check():
            raise HTTPException(503, STARTING_MESSAGE)

    # The four free endpoints are async, so they run on the event loop. Once the API is ready,
    # they never wait for a worker thread that paid requests may be holding (security review 1,
    # findings 3 and 7). While starting, /health runs its check in a worker thread.
    @app.get("/health")
    async def health():
        # Once ready, the answer comes from memory: no connection per call (finding 3). The
        # check itself opens a connection, so it runs in a worker thread until it succeeds.
        if not ready.is_ready and not await run_in_threadpool(ready.check):
            return JSONResponse({"status": "starting"}, status_code=503)
        return {"status": "ok", "chunks": ready.chunks}

    @app.get("/version")
    async def version():
        return {"commit": commit, "started_at": started_at}

    page_html, page_headers = load_page()

    # The question page's own path (M4 task 11). The story page took / in M4 task 6.
    @app.get("/question", response_class=HTMLResponse, include_in_schema=False)
    async def question_page():
        return HTMLResponse(page_html, headers=page_headers)

    def add_page(path: str, html: str, headers: dict) -> None:
        async def profile_page():
            return HTMLResponse(html, headers=headers)
        app.get(path, response_class=HTMLResponse, include_in_schema=False)(profile_page)

    for path, name in PROFILE_PAGES.items():
        add_page(path, *load_page(STATIC_DIR / name))

    snapshot_bytes = SNAPSHOT_FILE.read_bytes()   # a missing snapshot stops the start

    @app.get("/profiles.json", include_in_schema=False)
    async def profiles():
        return Response(snapshot_bytes, media_type="application/json",
                        headers={"Cache-Control": SNAPSHOT_CACHE, "X-Content-Type-Options": "nosniff"})

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon():
        # Browsers ask for a site icon on each page load. An empty reply keeps those requests
        # from counting as failed code tries (PR #49 review).
        return Response(status_code=204)

    @app.post("/search")
    def search(req: SearchRequest):
        require_ready()
        with paid_request() as budgets:
            try:
                with deps.connect() as conn:
                    chunks, filters, _cost = _search(conn, deps, req, "search", budgets)
            except CapReached as e:
                raise _cap_http(e, CALL_MESSAGE)
            except WorstCaseExceeded as e:
                raise _worst_case_http(e)
            except HTTPException:
                raise
            except Exception as e:   # one attempt only, a short JSON reply as /ask gives (specs/011-api-guards-every-level)
                log.error("The search stopped: %s: %s", type(e).__name__, e)
                raise HTTPException(502, f"The search stopped: {type(e).__name__}. Details are in the server log.")
        return {"filters": filters, "results": [
            {k: c[k] for k in ("chunk_id", "ticker", "fiscal_year", "item", "score")} | {"text": c["text"][:600]}
            for c in chunks]}

    reports = report_names()

    @app.post("/ask", response_model=AskResponse)
    def ask(req: AskRequest):
        body = answered(req)
        for q in body["quotes"]:
            q["source"] = reports.get(str(q.get("chunk_id")).split(":")[0])
        return body

    def answered(req: AskRequest) -> dict:
        require_ready()
        with paid_request() as budgets:
            if req.level in (3, 4):
                return _ask_level3(deps, req, budgets, level=req.level)
            try:
                return _ask_level0_to_2(req, budgets)
            except CapReached as e:
                raise _cap_http(e, CALL_MESSAGE)
            except WorstCaseExceeded as e:
                raise _worst_case_http(e)
            except HTTPException:
                raise
            except Exception as e:   # as at Levels 3 and 4: one attempt only, and the full text stays in the server log
                log.error("Level %s stopped: %s: %s", req.level, type(e).__name__, e)
                raise HTTPException(502, f"Level {req.level} stopped: {type(e).__name__}. Details are in the server log.")

    def _ask_level0_to_2(req: AskRequest, budgets: Callable) -> dict:
        level = str(req.level)
        with deps.connect() as conn:
            chunks, filters, embed_cost = _search(conn, deps, req, level, budgets)
            if req.level >= 1 and not chunks:
                # No excerpts found: refuse here rather than let the model answer
                # from memory under a Level 1 or 2 label (and pay for that call).
                from .agent import router
                asked = retrieve.Filters(filters["tickers"], filters["fiscal_years"]) if filters else retrieve.Filters()
                reason = router.why_no_filing(conn, asked) or "No matching excerpts were found."
                return _refusal(req, filters, reason, embed_cost)
            if chunks:
                accs = sorted({c["accession"] for c in chunks})
            else:
                tickers = retrieve.extract_filters(req.question, deps.aliases).tickers
                if not tickers:
                    return _refusal(req, filters, "Level 0 needs a company name in the question, "
                                                  "so its quotes can be checked against that company's filings.",
                                    embed_cost)
                accs = [r[0] for r in conn.execute("SELECT accession FROM filings WHERE ticker = ANY(%s)",
                                                   (tickers,)).fetchall()]
            texts = dict(conn.execute("SELECT accession, text FROM filings WHERE accession = ANY(%s)",
                                      (accs,)).fetchall())
        prompt = answer.build_prompt(req.question, chunks)
        # Worst case: 1 token per UTF-8 byte of the system prompt and the prompt, and the full output limit.
        answer_budget = budgets(level, "answer")
        with answer_budget.reserve(deps.models["answer"], worst_tokens(answer.SYSTEM) + worst_tokens(prompt),
                                   ANSWER_MAX_TOKENS) as spend:
            res = deps.call_model(prompt)
            spend.record(res["input_tokens"], res["output_tokens"])
        # The real cost: recorded token counts times the prices in config/prices.json, the same
        # figure spend_log holds. It is not the AWS bill (owner, 26 Nov 2026: cost and tokens both).
        cost_usd = embed_cost + answer_budget.spent_usd
        reply = answer.parse_reply(res["text"])
        quotes = check_quotes_bounded(reply, chunks, texts, normalized)
        return {"notice": NOTICE, "level": req.level, "filters": filters,
                "answer": _clean_answer(reply.get("answer")), "value": reply.get("value"),
                "companies": _clean_companies(reply.get("companies")), "refused": reply.get("refused"),
                "format_error": reply.get("format_error"), "quotes": quotes,
                "retrieved": [c["chunk_id"] for c in chunks],
                "tokens": {"input": res["input_tokens"], "output": res["output_tokens"]}, "cost_usd": cost_usd}

    return app


PROFILE_SETTINGS = ("AWS_PROFILE", "AWS_DEFAULT_PROFILE")


def aws_session():
    """The AWS session (M3 task T006, research R5). The named profile is used only when
    AWS_PROFILE is set (the laptop). Without it, boto3's default chain looks in the
    environment, the shared AWS files, the container settings and then the instance metadata
    service, which gives the instance role on AWS [read: botocore 1.44.10 credentials.py,
    create_credential_resolver]. No access key is ever read from this code.

    botocore also reads AWS_DEFAULT_PROFILE and AWS_PROFILE from the environment by itself,
    in that order, and treats a blank value as a profile name, which fails with
    ProfileNotFound [read: botocore configprovider.py and session.py] (PR #48 review). A
    blank `AWS_PROFILE=` line in an env file is easy to write, so blank values are removed
    from this process's environment first. A non-blank AWS_DEFAULT_PROFILE is still used by
    botocore: do not set it on AWS."""
    import boto3
    for name in PROFILE_SETTINGS:
        if name in os.environ and not os.environ[name].strip():
            del os.environ[name]
    return boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "").strip() or None,
                         region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))


def _real_deps() -> Deps:
    import json

    from . import config, db, embed

    config.load_env()
    check_spend_settings()   # fail at start on a bad cap setting (PR #43 review)
    router_name = level3_router()   # fail at start on a bad router setting (M5)
    session = aws_session()
    runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
    embedder = embed.TitanEmbedder(runtime, config.model("EMBED_MODEL"))
    model_id = config.model("ANSWER_MODEL")
    root = Path(__file__).resolve().parents[2]
    aliases = json.loads((root / "config" / "companies.json").read_text())["aliases"]
    conninfo = config.db_conninfo()
    embed_model = config.model("EMBED_MODEL")
    budget = make_budget(conninfo)

    def embed_question(q: str, d: int) -> tuple:
        vec, tokens = embedder.embed(q, d)
        return embed.vector_literal(vec), tokens

    return Deps(connect=lambda: db.connect(conninfo), embed=embed_question,
                call_model=lambda p: answer.call_model(runtime, model_id, p),
                aliases=aliases, budget=budget, models={"answer": model_id, "embed": embed_model},
                level3=make_level3(lambda: db.connect(conninfo), embedder, embed_model, aliases,
                                   runtime, model_id, router_name=router_name),
                level4=make_level4(lambda: db.connect(conninfo), embedder, embed_model, aliases,
                                   runtime, model_id))


def build_app() -> FastAPI:
    """The real app. The access settings are read first, so a bad one fails before any AWS setup."""
    from . import config
    config.load_env()
    access = access_from_env()
    deployed = deployed_from_env()
    require_period_start(deployed)   # security review 1, finding 4
    commit = commit_from_env()
    return create_app(_real_deps(), access=access, deployed=deployed, commit=commit)


_APP = None


def __getattr__(name):
    # `app` is built on first use (and then reused), so importing this module in
    # tests needs no AWS profile or database.
    global _APP
    if name == "app":
        if _APP is None:
            _APP = build_app()
        return _APP
    raise AttributeError(name)
