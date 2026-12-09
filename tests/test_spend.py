"""Spending limits backed by the spend_log table (M3 task T002, research R8, FR-007).

SpendBudget keeps RunBudget's interface, so the frozen Level 3 code can use it unchanged:
reserve() is a context manager whose object has record(), cost_micro() gives whole
micro-dollars, a refusal raises RunCapReached, a real cost above the worst case raises
WorstCaseExceeded, and a call without record() counts its worst case. On top of RunBudget it
checks the period and month totals in spend_log, under a Postgres advisory lock.

Database tests run in a throwaway schema and skip when the database is not reachable.
"""
import logging
import sys
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import answer, config, db, spend  # noqa: E402
from procrisk.agent import nodes  # noqa: E402
from procrisk.agent.budget import CallCounter, RunCapReached, WorstCaseExceeded  # noqa: E402

# 1 token in = 1 micro-dollar, 1 token out = 2 micro-dollars: easy sums.
PRICES = {"m": {"input_per_million": 1.0, "output_per_million": 2.0}}


@pytest.fixture
def schema():
    config.load_env()
    try:
        c = db.connect(config.db_conninfo())
    except Exception as exc:  # no database, or no password set
        pytest.skip(f"database not reachable: {type(exc).__name__}")
    name = "test_" + uuid.uuid4().hex[:8]
    c.execute(f"CREATE SCHEMA {name}")
    c.execute(f"SET search_path TO {name}, public")
    c.commit()
    db.apply_schema(c)
    c.close()
    yield name
    c = db.connect(config.db_conninfo())
    c.execute(f"DROP SCHEMA {name} CASCADE")
    c.commit()
    c.close()


@pytest.fixture
def connect(schema):
    def factory():
        c = db.connect(config.db_conninfo())
        c.execute(f"SET search_path TO {schema}, public")
        c.commit()
        return c
    return factory


def budget(connect, question=1.0, period=1.0, month=3.0, start=None, level="2", kind="answer"):
    return spend.SpendBudget(level=level, kind=kind, connect=connect, question_cap_usd=question,
                             period_cap_usd=period, month_cap_usd=month,
                             period_start=start or datetime.now(timezone.utc) - timedelta(minutes=1),
                             prices=PRICES)


def rows(connect):
    with connect() as c:
        return c.execute("SELECT level, kind, cost_micro FROM spend_log ORDER BY id").fetchall()


def add_row(connect, cost_micro, at):
    with connect() as c:
        c.execute("INSERT INTO spend_log (at, level, kind, cost_micro) VALUES (%s, '2', 'answer', %s)",
                  (at, cost_micro))


# --- the RunBudget interface ------------------------------------------------------------

def test_record_logs_the_real_cost(connect):
    b = budget(connect)
    with b.reserve("m", 100, 50) as r:      # worst case 100 + 100 = 200
        r.record(10, 5)                       # real 10 + 10 = 20
    assert rows(connect) == [("2", "answer", 20)]
    assert b.spent_usd == pytest.approx(0.00002) and b.reserved_usd == 0


def test_without_record_the_worst_case_counts(connect):
    b = budget(connect)
    with b.reserve("m", 100, 50):
        pass
    assert rows(connect)[0][2] == 200


def test_a_real_cost_above_the_worst_case_counts_and_raises(connect):
    b = budget(connect)
    with pytest.raises(WorstCaseExceeded):
        with b.reserve("m", 10, 5) as r:     # worst 20
            r.record(100, 50)                 # real 200
    assert rows(connect)[0][2] == 200


def test_cost_micro_matches_run_budget(connect):
    assert budget(connect).cost_micro("m", 3, 4) == 11


# --- the three limits -------------------------------------------------------------------

def test_question_cap_refuses_before_the_call(connect):
    b = budget(connect, question=0.000150)            # 150 micro-dollars
    with pytest.raises(RunCapReached, match="question"):
        with b.reserve("m", 100, 50):                # worst 200
            pytest.fail("the call ran")
    assert rows(connect) == []


def test_period_cap_counts_earlier_questions(connect):
    start = datetime.now(timezone.utc) - timedelta(minutes=5)
    add_row(connect, 900, datetime.now(timezone.utc) - timedelta(minutes=1))
    b = budget(connect, period=0.001, start=start)    # 1000 micro-dollars
    with pytest.raises(RunCapReached, match="period"):
        with b.reserve("m", 100, 50):                # 900 + 200 > 1000
            pytest.fail("the call ran")


def test_period_starts_at_period_start(connect):
    add_row(connect, 900, datetime.now(timezone.utc) - timedelta(hours=2))
    b = budget(connect, period=0.001, start=datetime.now(timezone.utc) - timedelta(hours=1))
    with b.reserve("m", 100, 50) as r:               # the old row is before the period
        r.record(1, 1)


def test_month_cap_counts_the_whole_calendar_month(connect):
    add_row(connect, 2_900_000, datetime.now(timezone.utc) - timedelta(minutes=1))
    b = budget(connect, period=10.0, month=3.0)
    with pytest.raises(RunCapReached, match="month"):
        with b.reserve("m", 100_000, 50_000):        # 2.9 + 0.2 > 3.0
            pytest.fail("the call ran")


def test_rows_from_an_earlier_month_do_not_count(connect):
    add_row(connect, 2_900_000, datetime.now(timezone.utc) - timedelta(days=40))
    b = budget(connect, period=10.0, month=3.0)
    with b.reserve("m", 100_000, 50_000) as r:
        r.record(1, 1)


def test_a_restart_keeps_the_totals(connect):
    start = datetime.now(timezone.utc) - timedelta(minutes=5)
    first = budget(connect, period=0.000300, start=start)
    with first.reserve("m", 100, 50) as r:           # logs 200
        r.record(100, 50)
    second = budget(connect, period=0.000300, start=start)   # a new process, same period
    with pytest.raises(RunCapReached, match="period"):
        with second.reserve("m", 100, 50):           # 200 + 200 > 300
            pytest.fail("the call ran")


def test_an_open_reservation_counts_for_others(connect):
    a, b = budget(connect, period=0.000300), budget(connect, period=0.000300)
    with a.reserve("m", 100, 50):                    # holds 200
        with pytest.raises(RunCapReached):
            with b.reserve("m", 100, 50):            # 200 + 200 > 300
                pytest.fail("the call ran")


def test_two_threads_cannot_both_pass_a_limit(connect):
    results = []
    gate = threading.Barrier(2)

    def worker():
        b = budget(connect, period=0.000300)
        gate.wait()
        try:
            with b.reserve("m", 100, 50):
                threading.Event().wait(0.3)          # hold the reservation a moment
            results.append("ran")
        except RunCapReached:
            results.append("refused")

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["ran", "refused"]


def test_level_and_kind_are_logged(connect):
    b = budget(connect, level="3", kind="level3")
    with b.reserve("m", 1, 1) as r:
        r.record(1, 1)
    assert rows(connect) == [("3", "level3", 3)]


def test_the_month_starts_on_the_first_in_utc(connect):
    # PR #42 review: one row just before the UTC month start, one just after. Only the second counts.
    with connect() as c:
        start = c.execute("SELECT date_trunc('month', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC'").fetchone()[0]
    add_row(connect, 2_000_000, start - timedelta(seconds=1))
    add_row(connect, 2_900_000, start + timedelta(seconds=1))
    b = budget(connect, period=10.0, month=3.0, start=start - timedelta(days=40))
    with pytest.raises(RunCapReached, match="month"):
        with b.reserve("m", 100_000, 50_000):        # 2.9 + 0.2 > 3.0; the 2.0 row is last month
            pytest.fail("the call ran")


def test_a_connection_with_an_open_transaction_is_refused(schema):
    # PR #42 review: transaction() would only make a savepoint, and close() would roll the row back.
    def factory_without_commit():
        c = db.connect(config.db_conninfo())
        c.execute(f"SET search_path TO {schema}, public")   # opens a transaction, no commit
        return c
    b = budget(factory_without_commit)
    with pytest.raises(RuntimeError, match="idle"):
        with b.reserve("m", 1, 1):
            pytest.fail("the call ran")


def test_two_threads_under_repeatable_read_still_cannot_both_pass(schema):
    # PR #42 review: under repeatable read, the snapshot could miss the other thread's committed row.
    def factory():
        c = db.connect(config.db_conninfo())
        c.execute(f"SET search_path TO {schema}, public")
        c.execute("SET default_transaction_isolation = 'repeatable read'")
        c.commit()
        return c
    results = []
    gate = threading.Barrier(2)

    def worker():
        b = budget(factory, period=0.000300)
        gate.wait()
        try:
            with b.reserve("m", 100, 50):
                threading.Event().wait(0.3)
            results.append("ran")
        except RunCapReached:
            results.append("refused")

    threads = [threading.Thread(target=worker) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == ["ran", "refused"]


# --- settings ---------------------------------------------------------------------------

def test_caps_and_period_start_come_from_settings(monkeypatch, connect):
    monkeypatch.setenv("PERIOD_CAP_USD", "0.5")
    monkeypatch.setenv("MONTH_CAP_USD", "2")
    monkeypatch.setenv("PERIOD_START", "2026-11-01T09:00:00+00:00")   # in the past: a future start is refused
    b = spend.SpendBudget(level="2", kind="answer", connect=connect, question_cap_usd=0.25, prices=PRICES)
    assert (b.period_cap_usd, b.month_cap_usd) == (0.5, 2.0)
    assert b.period_start == datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)


def test_bad_settings_give_clear_errors(monkeypatch, connect):
    for name, bad in (("PERIOD_CAP_USD", "abc"), ("MONTH_CAP_USD", "-1"), ("PERIOD_START", "yesterday")):
        monkeypatch.setenv(name, bad)
        with pytest.raises(ValueError, match=name):
            spend.SpendBudget(level="2", kind="answer", connect=connect, question_cap_usd=0.25, prices=PRICES)
        monkeypatch.delenv(name)


def test_infinite_caps_are_refused(monkeypatch, connect):
    # PR #42 review: inf was accepted, then reserve() raised OverflowError (a 500, not a 429).
    for name in ("PERIOD_CAP_USD", "MONTH_CAP_USD"):
        monkeypatch.setenv(name, "inf")
        with pytest.raises(ValueError, match=name):
            spend.SpendBudget(level="2", kind="answer", connect=connect, question_cap_usd=0.25, prices=PRICES)
        monkeypatch.delenv(name)


def test_caps_given_in_code_are_checked(connect):
    for bad in (float("inf"), float("nan"), -1.0):
        with pytest.raises(ValueError, match="cap"):
            budget(connect, question=bad)
        with pytest.raises(ValueError, match="cap"):
            budget(connect, period=bad)
        with pytest.raises(ValueError, match="cap"):
            budget(connect, month=bad)


def test_a_period_start_in_the_future_is_refused(monkeypatch, connect):
    # PR #42 review: a future start turned the period cap off (a time-zone mistake in boot.sh).
    future = datetime.now(timezone.utc) + timedelta(hours=5)
    with pytest.raises(ValueError, match="PERIOD_START"):
        budget(connect, start=future)
    monkeypatch.setenv("PERIOD_START", future.isoformat())
    with pytest.raises(ValueError, match="PERIOD_START"):
        spend.SpendBudget(level="2", kind="answer", connect=connect, question_cap_usd=0.25, prices=PRICES)


def test_kind_must_be_known(connect):
    with pytest.raises(ValueError, match="kind"):
        budget(connect, kind="judge")


# --- the frozen Level 3 call ------------------------------------------------------------

class FakeRuntime:
    def converse(self, **kwargs):
        return {"output": {"message": {"content": [{"text": '{"mentions": "no"}'}]}},
                "usage": {"inputTokens": 30, "outputTokens": 7}, "stopReason": "end_turn"}


def test_the_frozen_make_call_works_with_the_new_budget(connect):
    b = budget(connect, level="3", kind="level3")
    call = nodes.make_call(FakeRuntime(), "m", b, CallCounter("two_years"))
    res = call("Is the term in this filing?")
    assert res["input_tokens"] == 30 and res["cost_usd"] == pytest.approx(0.000044)
    assert rows(connect) == [("3", "level3", 44)]
    assert answer.SYSTEM  # the answer module is the one the frozen code calls


class NoUsageRuntime:
    def converse(self, **kwargs):   # a reply without a usage block
        return {"output": {"message": {"content": [{"text": '{"mentions": "no"}'}]}}, "stopReason": "end_turn"}


def test_a_reply_without_usage_keeps_the_worst_case_through_the_frozen_make_call(connect):
    # PR #55 review. spend_log keeps the worst case. The frozen node still reports a cost of 0
    # from the missing counts, so a Level 3 reply's cost_usd can read 0 (stated in the report).
    b = budget(connect, level="3", kind="level3")
    call = nodes.make_call(NoUsageRuntime(), "m", b, CallCounter("two_years"))
    res = call("Is the term in this filing?")
    assert res["input_tokens"] == 0 and res["cost_usd"] == 0
    [(level, kind, cost)] = rows(connect)
    assert (level, kind) == ("3", "level3") and cost > 0
    assert b.spent_usd == pytest.approx(cost / 1_000_000)


# Missing token counts (security review 1, finding 6). The frozen answer.call_model turns a
# missing usage block into 0 tokens. A real model call always has input tokens, so 0 input tokens
# means the count is missing: the worst case stays recorded (fails closed), with a warning.

def test_zero_input_tokens_keep_the_worst_case(connect, caplog):
    b = budget(connect)
    with caplog.at_level(logging.WARNING, logger="procrisk.spend"):
        with b.reserve("m", 100, 50) as r:           # worst case 100 + 2 x 50 = 200
            r.record(0, 0)
    assert rows(connect) == [("2", "answer", 200)]
    assert b.spent_usd == pytest.approx(0.000200)
    assert "no input tokens" in caplog.text


def test_zero_input_with_output_tokens_also_keeps_the_worst_case(connect):
    b = budget(connect)
    with b.reserve("m", 100, 50) as r:
        r.record(0, 10)
    assert rows(connect) == [("2", "answer", 200)]


def test_real_counts_are_still_recorded(connect):
    b = budget(connect)
    with b.reserve("m", 100, 50) as r:
        r.record(30, 7)                              # 30 + 2 x 7 = 44
    assert rows(connect) == [("2", "answer", 44)]
