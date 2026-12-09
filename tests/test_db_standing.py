"""The standing_ratios table (M4 task 2 part 2, data-model.md).

Runs against the local Docker Postgres in a throwaway schema, like test_db_embed.py. Skipped
when the database is not reachable.
"""
import re
import sys
import uuid
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, standing  # noqa: E402

psycopg = pytest.importorskip("psycopg")

ACC = "0000000000-25-000001"
END = "2025-09-27"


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


def facts(op=50.0):
    e = date.fromisoformat(END)
    start = date(e.year - 1, e.month, e.day + 1)
    inst = {"AssetsCurrent": 150, "InventoryNet": 30, "LiabilitiesCurrent": 100}
    flow = {"OperatingIncomeLoss": op, "Revenues": 400}
    return ([{"concept": k, "value": v, "unit": "USD", "accession": ACC, "period_end": e, "period_start": None}
             for k, v in inst.items()]
            + [{"concept": k, "value": v, "unit": "USD", "accession": ACC, "period_end": e, "period_start": start}
               for k, v in flow.items()])


FILING = {"ticker": "TST", "fiscal_year": 2025, "accession": ACC, "report_date": date.fromisoformat(END)}


def stored(conn):
    return conn.execute("SELECT ratio, status, value, reason, inputs FROM standing_ratios "
                        "WHERE ticker = 'TST' AND fiscal_year = 2025 ORDER BY ratio").fetchall()


def test_the_table_has_the_columns_of_the_data_model(conn):
    cols = [r[0] for r in conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'standing_ratios' "
        "AND table_schema = current_schema() ORDER BY ordinal_position").fetchall()]
    assert cols == list(standing.TABLE_COLS)
    model = (ROOT / "specs" / "003-company-risk-profiles" / "data-model.md").read_text(encoding="utf-8")
    section = model[model.index("### standing_ratios"):model.index("### risk_themes")]
    named = re.findall(r"^\| ([a-z_, ]+) \|", section, flags=re.M)
    assert [c.strip() for line in named for c in line.split(",")] == cols


def run(conn, *items):
    return standing.save_all(conn, [(f, standing.for_filing(f, fs)) for f, fs in items])


def test_save_all_writes_five_rows_and_a_second_run_replaces_them(conn):
    assert run(conn, (FILING, facts())) == 5
    # PR #91 review, finding 1: save_all commits. No transaction is left open.
    assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    rows = stored(conn)
    assert len(rows) == 5
    acid = next(r for r in rows if r[0] == "acid")
    assert acid[1] == "ok" and float(acid[2]) == pytest.approx(1.2)
    assert {i["concept"] for i in acid[4]} == {"AssetsCurrent", "InventoryNet", "LiabilitiesCurrent"}
    margin = next(r for r in rows if r[0] == "operating_margin")
    assert float(margin[2]) == pytest.approx(50 / 400)
    nd = next(r for r in rows if r[0] == "net_debt_to_ebitda")
    assert nd[1] == "not_reported" and nd[2] is None and nd[3]
    run(conn, (FILING, facts(op=80.0)))
    rows = stored(conn)
    assert len(rows) == 5
    assert float(next(r for r in rows if r[0] == "operating_margin")[2]) == pytest.approx(80 / 400)


def test_a_run_removes_rows_of_filings_it_did_not_read(conn):
    # Finding 3: the table holds exactly the last run.
    other = {**FILING, "ticker": "OLD"}
    run(conn, (FILING, facts()), (other, facts()))
    run(conn, (FILING, facts()))
    assert conn.execute("SELECT DISTINCT ticker FROM standing_ratios").fetchall() == [("TST",)]


def test_two_filings_for_one_company_year_are_refused_and_nothing_changes(conn):
    # Finding 2: the key is (ticker, fiscal_year, ratio), so a second 10-K for the same year
    # would replace the first one's rows. The run stops instead, before any write.
    run(conn, (FILING, facts()))
    twin = {**FILING, "accession": "0000000000-25-000002"}
    with pytest.raises(ValueError, match="TST 2025"):
        run(conn, (FILING, facts(op=80.0)), (twin, facts()))
    assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    margin = conn.execute("SELECT value FROM standing_ratios WHERE ticker = 'TST' "
                          "AND ratio = 'operating_margin'").fetchone()[0]
    assert float(margin) == pytest.approx(50 / 400)


def test_a_failed_insert_rolls_back_the_whole_run(conn):
    # Finding 3: one transaction. A failure halfway keeps the old rows, all of them.
    run(conn, (FILING, facts()))
    bad = standing.for_filing(FILING, facts())
    bad[0].value = None                      # breaks the CHECK: ok needs a value
    with pytest.raises(psycopg.errors.CheckViolation):
        standing.save_all(conn, [({**FILING, "ticker": "NEW"}, standing.for_filing(FILING, facts())),
                                 ({**FILING, "ticker": "BAD"}, bad)])
    conn.rollback()
    assert conn.execute("SELECT DISTINCT ticker FROM standing_ratios").fetchall() == [("TST",)]


BASE = {"ticker": "TST", "fiscal_year": 2025, "accession": ACC, "report_date": END,
        "ratio": "acid", "status": "ok", "value": 1.0, "reason": None, "note": None, "inputs": "[]",
        "formula": "f"}


@pytest.mark.parametrize("change", [
    {"value": None},                                  # ok needs a value
    {"status": "not_reported", "reason": "x"},        # a value only when ok
    {"status": "not_reported", "value": None},        # not ok needs a reason
    {"status": "weak"},                               # no other status, no rating words
    {"ratio": "score"},                               # only the five ratios (FR-012)
])
def test_the_table_refuses_rows_that_break_the_rules(conn, change):
    row = {**BASE, **change}
    cols = list(row)
    with pytest.raises(psycopg.errors.CheckViolation):
        conn.execute(f"INSERT INTO standing_ratios ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})",
                     [row[c] for c in cols])
    conn.rollback()
