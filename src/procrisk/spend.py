"""Spending limits for the live service, backed by the spend_log table (M3 task T002).

SpendBudget has the same interface as agent.budget.RunBudget, so the frozen Level 3 code
can use it without a change:

    with budget.reserve(model, worst_input, worst_output) as r:
        reply = call_model(...)
        r.record(reply_input_tokens, reply_output_tokens)

On top of RunBudget's per-budget cap (here: the question's cap), a reservation also checks
two totals in spend_log (research R8, FR-007):
- the period: rows since PERIOD_START (boot.sh sets it to the instance boot time, so an API
  restart inside one switch-on keeps the period), default cap USD 1 (PERIOD_CAP_USD)
- the calendar month in UTC, default cap USD 3 (MONTH_CAP_USD)

A reservation writes a row with its worst case at once, under a Postgres advisory lock, and
updates it to the real cost after the call. So calls still running count for everyone, also
across processes. A refusal raises RunCapReached before the call. A real cost above the worst
case is counted and raises WorstCaseExceeded. If record() is never called, the worst case
stays (fails closed). Money is in whole micro-dollars, rounded up, as in RunBudget.

If the process dies, or the final UPDATE fails after a paid call, the row keeps its worst
case, which is the safe side. A failed UPDATE raises its database error, which then hides
any error from inside the block, including a WorstCaseExceeded (PR #42 review).
"""
import logging
import math
import os
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from psycopg import IsolationLevel, pq

from procrisk.agent.budget import RunCapReached, WorstCaseExceeded, load_prices

log = logging.getLogger("procrisk.spend")


class PeriodCapReached(RunCapReached):
    """A call could pass the period cap (this switch-on of the service)."""


class MonthCapReached(RunCapReached):
    """A call could pass the calendar-month cap."""


KINDS = ("answer", "level3", "embedding")
LOCK_KEY = 727201   # one advisory lock for all spend_log reservations
_PROCESS_START = datetime.now(timezone.utc)
# A PERIOD_START later than now plus this is refused (a time-zone mistake would otherwise
# turn the period cap off, PR #42 review). The margin covers clock differences.
FUTURE_MARGIN = timedelta(minutes=5)


def _check_cap(name: str, value: float) -> float:
    """A cap must be a finite number of US dollars, 0 or more (PR #42 review)."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        value = math.nan
    if not (math.isfinite(value) and value >= 0):
        raise ValueError(f"{name} cap must be a finite number of US dollars, 0 or more (got {value!r})")
    return value


def _usd_setting(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError:
        value = math.nan
    if not (math.isfinite(value) and value >= 0):
        raise ValueError(f"{name} must be a finite number of US dollars, 0 or more (got {raw!r})")
    return value


def _check_period_start(value: datetime, source: str) -> datetime:
    if value.tzinfo is None:
        raise ValueError(f"PERIOD_START must have a time zone ({source}: {value!r})")
    if value > datetime.now(timezone.utc) + FUTURE_MARGIN:
        raise ValueError(f"PERIOD_START is in the future, which would turn the period cap off ({source}: {value!r})")
    return value


def require_period_start(deployed: bool) -> None:
    """On AWS (DEPLOYED=true), PERIOD_START must be set to a valid time. Without it the period
    starts with the process, so an API restart during one switch-on would start a new period and
    a new period cap (security review 1, finding 4). boot.sh will set it to the instance boot
    time (T013). The value is checked here too, so a bad one stops the start before any AWS
    setup (PR #54 review)."""
    if not deployed:
        return
    if not os.environ.get("PERIOD_START", "").strip():
        raise ValueError("PERIOD_START must be set when DEPLOYED=true (boot.sh will set it to the boot time).")
    _period_start_setting()


def _period_start_setting() -> datetime:
    raw = os.environ.get("PERIOD_START", "").strip()
    if not raw:   # missing or blank: the period starts with the process (the laptop)
        return _PROCESS_START
    try:
        value = datetime.fromisoformat(raw)
    except ValueError:
        raise ValueError(f"PERIOD_START must be an ISO time with a time zone (got {raw!r})") from None
    return _check_period_start(value, "setting")


class _Reservation:
    def __init__(self):
        self.tokens = None

    def record(self, input_tokens: int, output_tokens: int) -> None:
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("token counts cannot be negative")
        self.tokens = (input_tokens, output_tokens)


class SpendBudget:
    """The budget for one question (or one /search request).

    `connect` opens a new database connection. Each reservation uses its own connection, so
    one budget can be used from several threads.
    """

    def __init__(self, level: str, kind: str, connect, question_cap_usd: float,
                 period_cap_usd: float | None = None, month_cap_usd: float | None = None,
                 period_start: datetime | None = None, prices: dict | None = None):
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS} (got {kind!r})")
        self.level = str(level)
        self.kind = kind
        self.connect = connect
        self.prices = prices if prices is not None else load_prices()
        self.period_cap_usd = (_check_cap("period", period_cap_usd) if period_cap_usd is not None
                               else _usd_setting("PERIOD_CAP_USD", 1.0))
        self.month_cap_usd = (_check_cap("month", month_cap_usd) if month_cap_usd is not None
                              else _usd_setting("MONTH_CAP_USD", 3.0))
        self.period_start = (_check_period_start(period_start, "argument") if period_start is not None
                             else _period_start_setting())
        self._cap = round(_check_cap("question", question_cap_usd) * 1_000_000)
        self._spent = 0
        self._reserved = 0

    @property
    def spent_usd(self) -> float:
        return self._spent / 1_000_000

    @property
    def reserved_usd(self) -> float:
        return self._reserved / 1_000_000

    def cost_micro(self, model: str, input_tokens: int, output_tokens: int) -> int:
        """Cost in whole micro-dollars, rounded up, as in RunBudget."""
        p = self.prices[model]
        return math.ceil(input_tokens * p["input_per_million"] + output_tokens * p["output_per_million"])

    def _reserve_row(self, conn, model: str, worst: int) -> int:
        with conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_KEY,))
            # sum() of a bigint column comes back as a Decimal, so convert to whole micro-dollars.
            period, month = (int(x) for x in conn.execute(
                "SELECT"
                " coalesce(sum(cost_micro) FILTER (WHERE at >= %s), 0),"
                " coalesce(sum(cost_micro) FILTER (WHERE at >= date_trunc('month', now() AT TIME ZONE 'UTC')"
                " AT TIME ZONE 'UTC'), 0)"
                " FROM spend_log", (self.period_start,)).fetchone())
            if period + worst > round(self.period_cap_usd * 1_000_000):
                raise PeriodCapReached(f"a {model} call could pass the period cap of USD {self.period_cap_usd:.2f}"
                                    f" (spent or reserved this period USD {period / 1e6:.6f})")
            if month + worst > round(self.month_cap_usd * 1_000_000):
                raise MonthCapReached(f"a {model} call could pass the month cap of USD {self.month_cap_usd:.2f}"
                                    f" (spent or reserved this month USD {month / 1e6:.6f})")
            return conn.execute("INSERT INTO spend_log (level, kind, cost_micro) VALUES (%s, %s, %s)"
                                " RETURNING id", (self.level, self.kind, worst)).fetchone()[0]

    @contextmanager
    def reserve(self, model: str, worst_input: int, worst_output: int):
        worst = self.cost_micro(model, worst_input, worst_output)
        if self._spent + self._reserved + worst > self._cap:
            raise RunCapReached(f"a {model} call could pass the question cap of USD {self._cap / 1e6:.2f} "
                                f"(spent USD {self.spent_usd:.6f}, reserved USD {self.reserved_usd:.6f})")
        conn = self.connect()
        try:
            # transaction() opens a real transaction only on an idle connection. On a busy one it
            # makes a savepoint, the lock would last the whole call, and close() would roll the row
            # back, turning every cap off silently (PR #42 review, psycopg transaction.py).
            if conn.info.transaction_status != pq.TransactionStatus.IDLE:
                raise RuntimeError("spend budget needs an idle connection: commit or roll back first")
            # The sum must see rows committed by the previous lock holder (PR #42 review).
            conn.isolation_level = IsolationLevel.READ_COMMITTED
            row_id = self._reserve_row(conn, model, worst)
            self._reserved += worst
            r = _Reservation()
            try:
                yield r
            finally:
                self._reserved -= worst
                if r.tokens is not None and r.tokens[0] == 0:
                    # A real call always has input tokens. The frozen answer.call_model turns a
                    # missing usage block into 0, so 0 means "count missing": keep the worst case
                    # (the record keeps the higher cost, security review 1 finding 6).
                    log.warning("A %s call reported no input tokens. Its worst case is kept as its cost.", model)
                    r.tokens = None
                real = worst if r.tokens is None else self.cost_micro(model, *r.tokens)
                self._spent += real
                with conn.transaction():
                    conn.execute("UPDATE spend_log SET cost_micro = %s WHERE id = %s", (real, row_id))
        finally:
            conn.close()
        if real > worst:
            raise WorstCaseExceeded(f"{model} call cost {real} micro-dollars, worst case was {worst}")
