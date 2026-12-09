import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk.xbrl import companyfacts_url, fact_rows  # noqa: E402

DATA = {"facts": {"us-gaap": {"Revenues": {"label": "Revenues", "units": {"USD": [
    {"start": "2025-01-01", "end": "2025-12-31", "val": 1000, "accn": "0001-25-1", "fy": 2025,
     "fp": "FY", "form": "10-K", "filed": "2026-02-01", "frame": "CY2025"},
    {"start": "2025-07-01", "end": "2025-09-30", "val": 250, "accn": "0001-25-2", "fy": 2025,
     "fp": "Q3", "form": "10-Q", "filed": "2025-11-01"},
    {"start": "2019-01-01", "end": "2019-12-31", "val": 10, "accn": "0001-20-1", "fy": 2019,
     "fp": "FY", "form": "10-K", "filed": "2020-02-01"},
]}}}, "dei": {"EntityCommonStockSharesOutstanding": {"label": "Shares", "units": {"shares": [
    {"end": "2026-01-15", "val": 5, "accn": "0001-25-1", "fy": 2025, "fp": "FY", "form": "10-K/A",
     "filed": "2026-02-01"}]}}}}}


def test_url_pads_cik_to_ten_digits():
    assert companyfacts_url(34088) == "https://data.sec.gov/api/xbrl/companyfacts/CIK0000034088.json"


def test_keeps_only_recent_10k_facts():
    rows = list(fact_rows("TST", 1, DATA))
    assert [(r["concept"], r["value"]) for r in rows] == [("Revenues", 1000),
                                                           ("EntityCommonStockSharesOutstanding", 5)]
    rev = rows[0]
    assert rev["period_start"] == date(2025, 1, 1) and rev["period_end"] == date(2025, 12, 31)
    assert rev["unit"] == "USD" and rev["taxonomy"] == "us-gaap" and rev["frame"] == "CY2025"
    assert rows[1]["period_start"] is None and rows[1]["frame"] is None


def test_empty_or_odd_input():
    assert list(fact_rows("TST", 1, {})) == []
    bad = {"facts": {"us-gaap": {"X": {"units": {"USD": [{"form": "10-K", "fy": 2025}]}}}}}
    assert list(fact_rows("TST", 1, bad)) == []
