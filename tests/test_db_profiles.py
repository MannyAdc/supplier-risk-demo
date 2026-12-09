"""The profile tables: profile_runs, risk_themes, named_parties, profile_quotes (M4 task 4).

Runs against the local Docker Postgres in a throwaway schema, like test_db_standing.py.
Skipped when the database is not reachable. No model call.
"""
import re
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from procrisk import config, db, profiles  # noqa: E402
from test_profiles import FILING, PRICES, FakeRuntime, reply  # noqa: E402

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
    section = model[model.index(f"### {table}"):]
    section = section[:section.index("\n### ", 4)] if "\n### " in section[4:] else section
    names = re.findall(r"^\| ([a-z_, ]+) \|", section, flags=re.M)
    return [c.strip() for line in names for c in line.split(",")]


@pytest.mark.parametrize("table", ["profile_runs", "risk_themes", "named_parties", "profile_quotes"])
def test_each_table_has_the_columns_of_the_data_model(conn, table):
    cols = [r[0] for r in conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = %s "
        "AND table_schema = current_schema() ORDER BY ordinal_position", (table,)).fetchall()]
    assert cols == model_columns(table) == list(profiles.TABLES[table])


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_a_run_is_stored_filing_by_filing_with_its_counts(conn):
    parties = [{"name": "Example Parts Ltd", "role": "supplier",
                "quote": "Example Parts Ltd supplies most of our key components"}]
    rt = FakeRuntime([reply(parties=parties)])
    profiles.start_run(conn, "20261129_210000", "ANSWER_MODEL", dry_run=False)
    out = profiles.run([FILING], rt, "m", cap_usd=3.0, prices=PRICES,
                       on_result=lambda r: profiles.save_result(conn, "20261129_210000", r))
    profiles.finish_run(conn, "20261129_210000", out)
    assert conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
    assert (count(conn, "risk_themes"), count(conn, "named_parties"), count(conn, "profile_quotes")) == (3, 1, 4)
    run = conn.execute("SELECT finished_at IS NOT NULL, dry_run, input_tokens, output_tokens, cost_usd, error, "
                       "filings_done, quotes_total, quotes_passed, problems FROM profile_runs").fetchone()
    assert run[:4] == (True, False, 1000, 200) and float(run[4]) == pytest.approx(out.cost_usd)
    assert run[5:] == (None, 1, 4, 4, 0)
    themes = conn.execute("SELECT position, title FROM risk_themes ORDER BY position").fetchall()
    assert themes == [(1, "Supplier delays"), (2, "Competition"), (3, "Component supply")]
    quote = conn.execute("SELECT theme_id IS NOT NULL, party_id IS NULL, check_passed, item FROM profile_quotes "
                         "ORDER BY quote_id LIMIT 1").fetchone()
    assert quote == (True, True, True, "1A")


def test_a_stopped_run_keeps_its_rows_and_records_the_error(conn):
    rt = FakeRuntime([reply(), RuntimeError("throttled")])
    profiles.start_run(conn, "r2", "ANSWER_MODEL", dry_run=False)
    out = profiles.run([FILING, {**FILING, "accession": "a2"}], rt, "m", cap_usd=3.0, prices=PRICES,
                       on_result=lambda r: profiles.save_result(conn, "r2", r))
    profiles.finish_run(conn, "r2", out)
    finished, error, done = conn.execute("SELECT finished_at, error, filings_done FROM profile_runs").fetchone()
    assert finished is None and "throttled" in error and done == 1
    assert count(conn, "risk_themes") == 3


def test_a_dry_run_is_recorded_with_zero_cost(conn):
    profiles.start_run(conn, "dry", "ANSWER_MODEL", dry_run=True)
    profiles.finish_run(conn, "dry", profiles.RunResult())
    assert conn.execute("SELECT dry_run, input_tokens, output_tokens, cost_usd, finished_at IS NOT NULL "
                        "FROM profile_runs").fetchone() == (True, 0, 0, 0, True)


THEME = ("INSERT INTO risk_themes (run_id, ticker, accession, fiscal_year, position, title, summary) "
         "VALUES ('{run}', 'T', 'A', 2025, {pos}, 't', 's')")


@pytest.mark.parametrize("sql, error", [
    ("INSERT INTO named_parties (run_id, ticker, accession, name, role) VALUES ('dry', 'T', 'A', 'N', 'partner')",
     "CheckViolation"),
    ("INSERT INTO profile_quotes (text, check_passed) VALUES ('q', true)", "CheckViolation"),   # neither owner
    (THEME.format(run="dry", pos=9), "CheckViolation"),                                    # position 1 to 8
    # PR #93 review, findings 9 and 10
    (THEME.format(run="no-such-run", pos=1), "ForeignKeyViolation"),
    (THEME.format(run="dry", pos=1) + "; " + THEME.format(run="dry", pos=1), "UniqueViolation"),
    ("INSERT INTO profile_quotes (theme_id, text, check_passed, item) "
     "SELECT theme_id, 'q', true, '7' FROM risk_themes LIMIT 1", "CheckViolation"),           # item is 1A or empty
])
def test_the_tables_refuse_rows_that_break_the_rules(conn, sql, error):
    profiles.start_run(conn, "dry", "ANSWER_MODEL", dry_run=True)
    if "'7'" in sql:
        conn.execute(THEME.format(run="dry", pos=1))
    with pytest.raises(getattr(psycopg.errors, error)):
        conn.execute(sql)
    conn.rollback()
