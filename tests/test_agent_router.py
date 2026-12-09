"""Level 3 router (M2, task T007; specs/001 research R3).

The router sees only the question text (FR-011), the company aliases and the filings table.
The tests read each question's stored type only to check the route.
The filings come from the committed filing list, with the fiscal year taken from the report
date, as scripts/build_chunks.py does when it loads the filings table.
"""
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk.agent import router  # noqa: E402
from procrisk.agent.budget import CALL_CAPS  # noqa: E402

ALIASES = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
LISTED = json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))
FILINGS = [{"accession": f["accession"], "ticker": f["ticker"], "fiscal_year": int(f["report_date"][:4])}
           for f in LISTED]
NEWEST = {t: max(f["fiscal_year"] for f in FILINGS if f["ticker"] == t) for t in {f["ticker"] for f in FILINGS}}


def dev_questions():
    path = ROOT / "eval" / "questions_draft.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def by_accession(acc):
    return next(f for f in FILINGS if f["accession"] == acc)


def test_all_148_development_questions_route_as_planned():
    questions = dev_questions()
    assert len(questions) == 148
    paths = Counter()
    for q in questions:
        r = router.route(q["question"], ALIASES, FILINGS)
        paths[r.path] += 1
        assert r.call_cap == CALL_CAPS[r.path]
        assert r.reason
        if q["qtype"] in {"A", "B", "C", "P"}:
            assert r.path == "level2", q["qid"]
        elif q["qtype"] == "D":
            assert r.path == "many", q["qid"]
        elif "Answer with exactly one of" in q["question"]:
            assert r.path == "two_years", q["qid"]
        else:
            assert r.path == "level2", q["qid"]   # R reading questions
    # The worst case in research R6 assumes these counts.
    assert paths == {"level2": 125, "two_years": 15, "many": 8}


def test_two_year_route_finds_both_filings_from_the_text():
    q = ("Which of Intel's 10-Ks for fiscal year 2024 and fiscal year 2025 mention Intel 14A in their "
         'Risk Factors (Item 1A)? Answer with exactly one of: "both", "only fiscal 2025", '
         '"only fiscal 2024", "neither".')
    r = router.route(q, ALIASES, FILINGS)
    assert r.path == "two_years"
    assert r.tickers == ("INTC",) and r.years == (2024, 2025)
    assert len(r.accessions) == 2
    assert sorted((by_accession(a)["ticker"], by_accession(a)["fiscal_year"]) for a in r.accessions) == [
        ("INTC", 2024), ("INTC", 2025)]


def test_every_two_year_development_question_gets_its_two_filings():
    for q in dev_questions():
        r = router.route(q["question"], ALIASES, FILINGS)
        if r.path != "two_years":
            continue
        found = sorted((by_accession(a)["ticker"], by_accession(a)["fiscal_year"]) for a in r.accessions)
        assert found == [(r.tickers[0], r.years[0]), (r.tickers[0], r.years[1])], q["qid"]


def test_many_route_searches_the_newest_filing_of_every_company():
    q = "Which of the companies in this corpus mention Ukraine in their most recent 10-K?"
    r = router.route(q, ALIASES, FILINGS)
    assert r.path == "many" and r.tickers == () and r.years == ()
    assert len(r.accessions) == len(NEWEST) == 20
    for a in r.accessions:
        f = by_accession(a)
        assert f["fiscal_year"] == NEWEST[f["ticker"]]


def test_many_route_keeps_the_named_companies_and_year():
    q = "Which companies, among Apple, Ford and Pfizer, mention tariffs in their 10-K for fiscal year 2025?"
    r = router.route(q, ALIASES, FILINGS)
    assert r.path == "many"
    assert r.tickers == ("AAPL", "F", "PFE") and r.years == (2025,)
    assert sorted(by_accession(a)["ticker"] for a in r.accessions) == ["AAPL", "F", "PFE"]
    assert all(by_accession(a)["fiscal_year"] == 2025 for a in r.accessions)


def test_many_route_names_a_company_with_no_filing_for_the_year():
    q = "Which companies, among Apple, Ford and Pfizer, mention tariffs in their 10-K for fiscal year 2025?"
    filings = [f for f in FILINGS if not (f["ticker"] == "PFE" and f["fiscal_year"] == 2025)]
    r = router.route(q, ALIASES, filings)
    assert r.path == "many"
    assert sorted(by_accession(a)["ticker"] for a in r.accessions) == ["AAPL", "F"]
    assert "no filing for PFE" in r.reason


def test_one_named_company_with_many_wording_takes_level2():
    # Research R3: the many path needs no single company. One company is a Level 2 question.
    r = router.route("Which companies does Apple name as its main competitors?", ALIASES, FILINGS)
    assert r.path == "level2" and r.call_cap == 1 and r.accessions == ()


def test_two_year_route_needs_exactly_two_filings():
    q = "Which of Intel's 10-Ks for fiscal year 2024 and fiscal year 2025 mention Intel 14A?"
    extra = [{"accession": "0000050863-26-999999", "ticker": "INTC", "fiscal_year": 2025}]   # for example a 10-K/A
    r = router.route(q, ALIASES, FILINGS + extra)
    assert r.path == "level2" and r.accessions == ()
    assert "3" in r.reason


def test_many_route_is_the_same_whatever_the_row_order():
    q = "Which of the companies in this corpus mention Ukraine in their most recent 10-K?"
    extra = [{"accession": "0000320193-26-999999", "ticker": "AAPL", "fiscal_year": 2026}]
    forward = router.route(q, ALIASES, FILINGS + extra)
    backward = router.route(q, ALIASES, list(reversed(FILINGS + extra)))
    assert forward == backward


def test_many_wording_with_more_than_one_year_takes_level2():
    # Two named years would give two filings per company, which the many-companies answer
    # cannot hold. Level 2 answers it instead, before any judge call (PR #20 review).
    q = "Which companies, among Apple and Ford, mention tariffs in their 10-Ks for fiscal year 2024 and fiscal year 2025?"
    r = router.route(q, ALIASES, FILINGS)
    assert r.path == "level2" and r.accessions == ()
    assert "more than one year" in r.reason


def test_numeric_change_question_with_two_years_stays_on_level2():
    q = ("By how many did Apple's reported number of employees change from fiscal 2025 to fiscal 2026? "
         "Give a negative number for a decrease.")
    assert router.route(q, ALIASES, FILINGS).path == "level2"


def test_two_year_wording_with_a_missing_filing_is_outside_the_corpus():
    # Spec edge case: a year outside the 40 filings is refused, not guessed (T016, User Story 4).
    q = "Which of Intel's 10-Ks for fiscal year 2019 and fiscal year 2025 mention Intel 14A?"
    r = router.route(q, ALIASES, FILINGS)
    assert r.path == "outside" and r.accessions == () and r.call_cap == 0
    assert "2019" in r.reason


@pytest.mark.parametrize("q, missing", [
    ("Which of the companies in this corpus mention Ukraine in their 10-K for fiscal year 2021?", "2021"),
    ("Which of Walmart's 10-Ks for fiscal year 2024 and fiscal year 2025 mention climate change?", "2024"),
])
def test_a_year_outside_the_corpus_takes_the_outside_path(q, missing):
    r = router.route(q, ALIASES, FILINGS)
    assert r.path == "outside" and r.call_cap == 0 and f"fiscal {missing}" in r.reason
    assert "[" not in r.reason   # plain text, not a Python list


@pytest.mark.parametrize("q", [
    "How many employees did Apple report in its 10-K for fiscal year 2019?",
    "What was Walmart's total revenue for fiscal year 2024, in US dollars?",   # a comparative figure in a 2025 10-K
])
def test_a_figure_question_with_a_year_not_held_keeps_the_level2_path(q):
    # Only mention questions need the filing itself. A figure can sit in a later 10-K as a
    # comparative, so these keep Level 2's search (PR #26 review).
    assert router.route(q, ALIASES, FILINGS).path == "level2"


def test_named_companies_share_the_year_check_and_the_missing_ones_are_named():
    q = "Which companies, among Intel and Walmart, mention tariffs in their 10-K for fiscal year 2024?"
    r = router.route(q, ALIASES, FILINGS)
    assert r.path == "many"
    assert [by_accession(a)["ticker"] for a in r.accessions] == ["INTC"]
    assert "no filing for WMT" in r.reason


def test_level2_route_names_no_filings():
    r = router.route("How many employees did Apple report in its 10-K for fiscal year 2026?", ALIASES, FILINGS)
    assert r.path == "level2" and r.accessions == () and r.call_cap == 1


@pytest.mark.parametrize("bad", [None, 7, {"question": "x"}])
def test_route_takes_only_text(bad):
    with pytest.raises(TypeError):
        router.route(bad, ALIASES, FILINGS)


def test_load_filings_reads_the_filings_table():
    class FakeConn:
        def __init__(self):
            self.sql = None

        def execute(self, sql, params=None):
            self.sql = sql
            return self

        def fetchall(self):
            return [("0000320193-26-000026", "AAPL", 2026)]

    conn = FakeConn()
    assert router.load_filings(conn) == [{"accession": "0000320193-26-000026", "ticker": "AAPL", "fiscal_year": 2026}]
    assert "FROM filings" in conn.sql
    assert conn.sql.rstrip().endswith("ORDER BY ticker, fiscal_year, accession")
