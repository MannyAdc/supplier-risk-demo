"""The risk_headings, risk_changes and risk_compare_status tables (M4 task 3, data-model.md).

Runs against the local Docker Postgres in a throwaway schema, like test_db_standing.py.
Skipped when the database is not reachable.
"""
import re
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, riskheadings as rh  # noqa: E402

psycopg = pytest.importorskip("psycopg")


@pytest.fixture
def conn():
    config.load_env()
    try:
        c = db.connect(config.db_conninfo())
    except Exception as exc:  # no database, or no password set
        pytest.skip(f"database not reachable: {type(exc).__name__}")
    schema = "test_" + uuid.uuid4().hex[:8]
    c.execute(f"CREATE SCHEMA {schema}")
    c.execute(f"SET search_path TO {schema}, public")
    c.commit()
    try:
        db.apply_schema(c)
        yield c
    finally:
        c.rollback()
        c.execute(f"DROP SCHEMA {schema} CASCADE")
        c.commit()
        c.close()


def model_columns(table):
    model = (ROOT / "specs" / "003-company-risk-profiles" / "data-model.md").read_text(encoding="utf-8")
    line = next(l for l in model.splitlines() if l.startswith(f"| {table} |"))
    cols = line.split("|")[2]
    return [re.sub(r"\s*\(.*?\)", "", c).strip() for c in cols.split(",")]


@pytest.mark.parametrize("table", ["risk_headings", "risk_changes", "risk_compare_status"])
def test_each_table_has_the_columns_of_the_data_model(conn, table):
    cols = [r[0] for r in conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = %s "
        "AND table_schema = current_schema() ORDER BY ordinal_position", (table,)).fetchall()]
    assert cols == model_columns(table) == list(rh.TABLES[table])


HEAD = {"ticker": "TST", "accession": "A1", "fiscal_year": 2025, "position": 120,
        "text": "Our suppliers may fail to deliver parts on time."}
CHANGE = {"ticker": "TST", "kind": "added", "heading_text": "Issues related to AI may harm us.",
          "fiscal_year": 2025, "accession": "A1", "similarity": 0.0, "check_passed": True}
STATUS = {"ticker": "TST", "status": "compared", "reason": None, "unchanged": 10, "total": 12}


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_save_all_replaces_every_table_in_one_commit(conn):
    rh.save_all(conn, [HEAD, {**HEAD, "position": 900}], [CHANGE], [STATUS])
    assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert (count(conn, "risk_headings"), count(conn, "risk_changes"), count(conn, "risk_compare_status")) == (2, 1, 1)
    rh.save_all(conn, [HEAD], [], [{**STATUS, "status": "not_compared", "reason": "x", "unchanged": 1}])
    assert (count(conn, "risk_headings"), count(conn, "risk_changes"), count(conn, "risk_compare_status")) == (1, 0, 1)


def test_a_failed_save_keeps_the_previous_run(conn):
    rh.save_all(conn, [HEAD], [CHANGE], [STATUS])
    with pytest.raises(psycopg.errors.CheckViolation):
        rh.save_all(conn, [HEAD], [{**CHANGE, "kind": "new"}], [STATUS])
    assert (count(conn, "risk_headings"), count(conn, "risk_changes")) == (1, 1)
    assert conn.execute("SELECT kind FROM risk_changes").fetchone()[0] == "added"


@pytest.mark.parametrize("change", [
    {"kind": "new"},                                   # only added or removed
    {"status": "not_compared", "reason": None},        # not compared needs a reason
    {"status": "maybe", "reason": "x"},                # only the two statuses
])
def test_the_tables_refuse_rows_that_break_the_rules(conn, change):
    table = "risk_changes" if "kind" in change else "risk_compare_status"
    row = {**(CHANGE if table == "risk_changes" else STATUS), **change}
    cols = list(row)
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})",
                     [row[c] for c in cols])
    conn.rollback()
