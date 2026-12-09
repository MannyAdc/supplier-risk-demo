"""The readiness check against a real Postgres (M3 task T005, PR #47 review).

Each test uses a throwaway schema with its own small chunks and filings tables. The search
path holds only that schema, so the real tables in "public" are never seen. The tests skip
when the database is not reachable.
"""
import sys
import threading
import time
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk import api, config, db  # noqa: E402


@pytest.fixture
def schema():
    config.load_env()
    try:
        c = db.connect(config.db_conninfo())
    except Exception as exc:  # no database, or no password set
        pytest.skip(f"database not reachable: {type(exc).__name__}")
    name = "test_" + uuid.uuid4().hex[:8]
    c.execute(f"CREATE SCHEMA {name}")
    c.commit()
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
        c.execute(f"SET search_path TO {schema}")
        c.commit()
        return c
    return factory


def run(connect, sql):
    with connect() as c:
        c.execute(sql)


def ready(connect) -> bool:
    return api.Readiness(connect).check()   # a new check each time: no remembered failure


def test_missing_tables_then_empty_then_both_loaded(connect):
    assert not ready(connect)                       # restore not started
    run(connect, "CREATE TABLE chunks (x int)")
    run(connect, "CREATE TABLE filings (x int)")
    assert not ready(connect)                       # both empty
    run(connect, "INSERT INTO chunks VALUES (1)")
    assert not ready(connect)                       # filings not loaded yet
    run(connect, "INSERT INTO filings VALUES (1)")
    assert ready(connect)


def test_the_successful_check_counts_the_chunks_once(connect):
    # /health answers with this count from memory (PR #53, security review 1 finding 3).
    run(connect, "CREATE TABLE chunks (x int)")
    run(connect, "CREATE TABLE filings (x int)")
    run(connect, "INSERT INTO chunks VALUES (1), (2), (3)")
    run(connect, "INSERT INTO filings VALUES (1)")
    check = api.Readiness(connect)
    assert check.chunks is None
    assert check.check() and check.chunks == 3
    run(connect, "INSERT INTO chunks VALUES (4)")
    assert check.check() and check.chunks == 3   # not counted again once ready


def test_a_locked_table_gives_not_ready_within_the_time_limit(connect):
    run(connect, "CREATE TABLE chunks (x int)")
    run(connect, "CREATE TABLE filings (x int)")
    run(connect, "INSERT INTO chunks VALUES (1)")
    run(connect, "INSERT INTO filings VALUES (1)")
    holder = connect()
    holder.execute("LOCK TABLE chunks IN ACCESS EXCLUSIVE MODE")   # as a restore can, while it builds indexes
    try:
        start = time.monotonic()
        result = [None]
        t = threading.Thread(target=lambda: result.__setitem__(0, ready(connect)))
        t.start()
        t.join(15)
        elapsed = time.monotonic() - start
        assert result[0] is False
        assert elapsed < 6   # the lock time limit, not a wait for the lock to go
    finally:
        holder.rollback()
        holder.close()
    assert ready(connect)
