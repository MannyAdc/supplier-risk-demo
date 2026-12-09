"""The seeded pick of 4 companies the project has never used (M8 step 1, specs/007-search-tuning). Free."""
import importlib.util
import json
import random
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "m8_new_companies.py"
RESULT = ROOT / "config" / "m8_new_companies.json"


@pytest.fixture(scope="module")
def mod():
    spec = importlib.util.spec_from_file_location("m8_new_companies", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rows(*pairs):
    return {str(i): {"cik_str": cik, "ticker": t, "title": t} for i, (t, cik) in enumerate(pairs)}


def test_the_order_is_the_seeded_shuffle_of_the_first_names(mod):
    table = rows(*[(f"T{i}", i + 1) for i in range(30)])
    got = [t for t, _, _ in mod.candidates(table, taken=set(), top=10, seed=5)]
    expected = [f"T{i}" for i in range(10)]
    random.Random(5).shuffle(expected)
    assert got == expected


def test_companies_in_use_and_second_share_classes_are_left_out(mod):
    table = rows(("AAA", 1), ("BBB", 2), ("BBB-B", 2), ("CCC", 3))
    got = {t for t, _, _ in mod.candidates(table, taken={1}, top=10, seed=0)}
    assert got == {"BBB", "CCC"}          # CIK 1 is in use. BBB-B is the same company as BBB.


def test_a_filing_needs_items_1a_7_and_8_of_real_size(mod):
    ok = {"1A": 60_000, "7": 40_000, "8": 90_000}
    assert mod.items_problem(ok) is None
    assert "Item 8" in mod.items_problem({**ok, "8": 900})
    assert "Item 1A" in mod.items_problem({"7": 40_000, "8": 90_000})


class FakeClient:
    """Serves fixed JSON by URL and counts the requests."""
    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def get_json(self, url):
        self.asked.append(url)
        return next(v for k, v in self.answers.items() if k in url)


def block(*forms):
    n = len(forms)
    return {"form": list(forms), "accessionNumber": [f"0000000001-26-{i:06d}" for i in range(n)],
            "filingDate": [f"2026-{12 - i:02d}-01" for i in range(n)], "reportDate": ["2026-06-30"] * n,
            "primaryDocument": ["a.htm"] * n}


def test_a_foreign_filer_is_skipped_without_reading_its_history(mod):
    subs = {"cik": "7", "filings": {"recent": block("20-F", "6-K"), "files": [{"name": "old.json", "filingTo": "2020-01-01"}]}}
    client = FakeClient({"CIK0000000007": subs})
    filings, reason = mod.two_tenks(client, "FOO", 7, "Foo")
    assert filings == [] and "20-F" in reason and len(client.asked) == 1


def test_at_most_three_history_files_are_read(mod):
    files = [{"name": f"old{i}.json", "filingTo": f"20{20 - i}-01-01"} for i in range(6)]
    subs = {"cik": "8", "filings": {"recent": block("10-K", "8-K"), "files": files}}
    client = FakeClient({"CIK0000000008": subs, "old": block("8-K")})
    filings, reason = mod.two_tenks(client, "BAR", 8, "Bar")
    assert len(filings) < 2 and reason and len(client.asked) == 1 + 3


def test_the_recorded_pick_is_4_new_companies():
    r = json.loads(RESULT.read_text(encoding="utf-8"))
    used = set(json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["tickers"])
    assert r["seed"] == 20261203 and len(r["companies"]) == 4
    assert not used & {c["ticker"] for c in r["companies"]}
    for c in r["companies"]:
        assert len(c["filings"]) == 2
    assert all(s["reason"] for s in r["skipped"])
