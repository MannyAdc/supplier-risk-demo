import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk.filings import (cik_for_ticker, latest_10k_filings, newest,  # noqa: E402
                              older_files, tenk_rows)

SUBMISSIONS = {
    "cik": "0000320193",
    "filings": {"recent": {
        "form": ["8-K", "10-K", "10-Q", "10-K/A", "10-K", "10-K"],
        "accessionNumber": ["0000320193-26-000001", "0000320193-25-000079", "0000320193-25-000050",
                            "0000320193-24-000200", "0000320193-24-000123", "0000320193-23-000106"],
        "filingDate": ["2026-01-05", "2025-10-31", "2025-08-01", "2024-12-01", "2024-11-01", "2023-11-03"],
        "reportDate": ["", "2025-09-27", "2025-06-28", "2024-09-28", "2024-09-28", "2023-09-30"],
        "primaryDocument": ["a.htm", "aapl-20250927.htm", "q.htm", "amend.htm", "aapl-20240928.htm", "old.htm"],
    }},
}


def test_latest_two_plain_10ks_newest_first():
    result = latest_10k_filings(SUBMISSIONS, "AAPL", "Apple Inc.", 2)
    assert [f.accession for f in result] == ["0000320193-25-000079", "0000320193-24-000123"]


def test_amendments_and_other_forms_are_skipped():
    result = latest_10k_filings(SUBMISSIONS, "AAPL", "Apple Inc.", 10)
    assert {f.accession for f in result}.isdisjoint({"0000320193-24-000200", "0000320193-25-000050"})


def test_url_built_from_cik_and_accession():
    f = latest_10k_filings(SUBMISSIONS, "AAPL", "Apple Inc.", 1)[0]
    assert f.url == "https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm"


def test_fewer_filings_than_requested_gives_shorter_list():
    only_one = {"cik": "1", "filings": {"recent": {
        "form": ["10-K"], "accessionNumber": ["0000000001-25-000001"], "filingDate": ["2025-02-01"],
        "reportDate": ["2024-12-31"], "primaryDocument": ["x.htm"]}}}
    assert len(latest_10k_filings(only_one, "X", "X Corp", 2)) == 1


def test_older_files_newest_first_and_rows_from_history_file():
    subs = {"cik": "19617", "filings": {"recent": SUBMISSIONS["filings"]["recent"], "files": [
        {"name": "CIK0000019617-submissions-002.json", "filingFrom": "2015-01-01", "filingTo": "2020-01-01"},
        {"name": "CIK0000019617-submissions-001.json", "filingFrom": "2020-01-02", "filingTo": "2025-06-01"},
    ]}}
    assert older_files(subs)[0] == "CIK0000019617-submissions-001.json"
    history = {"form": ["424B2", "10-K"], "accessionNumber": ["a", "0000019617-25-000270"],
               "filingDate": ["2025-03-01", "2025-02-14"], "reportDate": ["", "2024-12-31"],
               "primaryDocument": ["n.htm", "jpm-20241231.htm"]}
    rows = tenk_rows(history, 19617, "JPM", "JPMorgan")
    assert [r.accession for r in rows] == ["0000019617-25-000270"]


def test_newest_keeps_latest_by_filing_date():
    a = latest_10k_filings(SUBMISSIONS, "AAPL", "Apple Inc.", 3)
    assert [f.filing_date for f in newest(list(reversed(a)), 2)] == ["2025-10-31", "2024-11-01"]


def test_cik_for_ticker_is_case_insensitive_and_raises_when_missing():
    table = {"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}}
    assert cik_for_ticker(table, "aapl") == (320193, "Apple Inc.")
    with pytest.raises(KeyError):
        cik_for_ticker(table, "ZZZZ")
