"""snapshot.gather() on real tables (M4 task 7, PR #96 review, findings 3 and 9).

Runs against the local Docker Postgres in a throwaway schema, like test_db_profiles.py.
Skipped when the database is not reachable. No model call.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from procrisk import snapshot  # noqa: E402
from test_db_profiles import conn  # noqa: E402,F401  (the throwaway-schema fixture)

pytest.importorskip("psycopg")


def fill(c):
    c.execute("INSERT INTO filings (accession, ticker, company, cik, fiscal_year, report_date, filing_date, url, sha256, text) "
              "VALUES ('A25', 'TST', 'TEST CO', 1, 2025, '2025-12-31', '2026-02-01', 'https://x', 'h', 'text')")
    for run in ("old", "new"):
        c.execute("INSERT INTO profile_runs (run_id, started_at, finished_at, model_setting, dry_run, input_tokens, "
                  "output_tokens, cost_usd, filings_done, quotes_total, quotes_passed, problems) "
                  "VALUES (%s, now(), now(), 'ANSWER_MODEL', false, 1, 1, 0.01, 1, 3, 2, 0)", (run,))
        theme = c.execute("INSERT INTO risk_themes (run_id, ticker, accession, fiscal_year, position, title, summary) "
                          "VALUES (%s, 'TST', 'A25', 2025, 1, %s, 's') RETURNING theme_id", (run, run + " theme")).fetchone()[0]
        party = c.execute("INSERT INTO named_parties (run_id, ticker, accession, name, role) "
                          "VALUES (%s, 'TST', 'A25', %s, 'supplier') RETURNING party_id", (run, run + " party")).fetchone()[0]
        c.execute("INSERT INTO profile_quotes (theme_id, text, check_passed, item) VALUES "
                  "(%s, %s, true, '1A'), (%s, %s, false, NULL)", (theme, run + " passed", theme, run + " failed"))
        c.execute("INSERT INTO profile_quotes (party_id, text, check_passed) VALUES (%s, %s, true)", (party, run + " party quote"))


def test_gather_reads_each_quotes_flag_and_only_the_runs_rows(conn):  # noqa: F811
    fill(conn)
    rows = snapshot.gather(conn, "new")
    # PR #97 review, finding 3: each quote's item ("1A" when it is inside Item 1A) is read too.
    assert [(q["text"], q["check_passed"], q["item"]) for q in rows["quotes"]] == [
        ("new passed", True, "1A"), ("new failed", False, None), ("new party quote", True, None)]
    assert [t["title"] for t in rows["themes"]] == ["new theme"]
    assert [(p["name"], p["fiscal_year"]) for p in rows["parties"]] == [("new party", 2025)]


def test_gather_reads_the_runs_own_counts(conn):  # noqa: F811
    fill(conn)
    run = snapshot.gather(conn, "new")["run"]
    assert run == {"dry_run": False, "finished": True, "error": None,
                   "filings_done": 1, "quotes_total": 3, "quotes_passed": 2}
