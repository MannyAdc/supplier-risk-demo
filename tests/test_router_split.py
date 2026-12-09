"""M5 task S2: router.py is split into build_route and the keyword router (specs/004-ai-router research R4).

tests/fixtures/keyword_routes.json holds the keyword router's route for all 198 questions
(148 development, 50 test), recorded from main at b53ba9a before the split. The filings come
from data/filing_list.json, with the fiscal year from the report date, as check_filings does.
With them the 50 test questions give the paths of the logged M2 run:
level2 32, two_years 12, many 6 (eval/results/level3_test_run_2026-11-25.txt).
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

ALIASES = json.loads((ROOT / "config/companies.json").read_text(encoding="utf-8"))["aliases"]
FILINGS = [{"accession": f["accession"], "ticker": f["ticker"], "fiscal_year": int(f["report_date"][:4])}
           for f in json.loads((ROOT / "data/filing_list.json").read_text(encoding="utf-8"))]
GOLDEN = json.loads((ROOT / "tests/fixtures/keyword_routes.json").read_text(encoding="utf-8"))


def questions():
    for name in ("eval/questions_draft.jsonl", "eval/sealed/questions_test.jsonl"):
        for line in (ROOT / name).read_text(encoding="utf-8").splitlines():
            if line.strip():
                yield json.loads(line)


def as_dict(r):
    return {"path": r.path, "reason": r.reason, "call_cap": r.call_cap, "tickers": list(r.tickers),
            "years": list(r.years), "accessions": list(r.accessions)}


def test_the_golden_file_covers_all_198_questions():
    qs = list(questions())
    assert len(qs) == 198 and sorted(GOLDEN) == sorted(q["qid"] for q in qs)
    test_ids = [q["qid"] for q in qs][148:]
    assert Counter(GOLDEN[q]["path"] for q in test_ids) == {"level2": 32, "two_years": 12, "many": 6}


def test_the_keyword_router_gives_the_same_route_for_every_question():
    changed = [q["qid"] for q in questions()
               if as_dict(router.route(q["question"], ALIASES, FILINGS)) != GOLDEN[q["qid"]]]
    assert changed == []


def boeing():
    return sorted((f for f in FILINGS if f["ticker"] == "BA"), key=lambda f: f["fiscal_year"])


def test_build_route_two_years():
    ba = boeing()
    years = tuple(f["fiscal_year"] for f in ba)
    r = router.build_route("two_years", ("BA",), years, FILINGS)
    assert r.path == "two_years" and r.call_cap == CALL_CAPS["two_years"]
    assert r.accessions == tuple(f["accession"] for f in ba)


def test_build_route_many_takes_the_newest_filing_of_each_company():
    r = router.build_route("many", (), (), FILINGS)
    assert r.path == "many" and r.call_cap == CALL_CAPS["many"]
    assert len(r.accessions) == len({f["ticker"] for f in FILINGS})


def test_build_route_many_with_two_years_takes_the_level2_path():
    r = router.build_route("many", (), (2024, 2025), FILINGS)
    assert r.path == "level2" and r.accessions == ()


def test_build_route_refuses_a_year_no_filing_holds():
    r = router.build_route("many", (), (1999,), FILINGS, refusal_years=(1999,))
    assert r.path == "outside" and r.call_cap == 0


def test_build_route_level2_keeps_the_reason():
    r = router.build_route("level2", ("AAPL",), (2025,), FILINGS, why="test reason")
    assert r.path == "level2" and r.reason == "test reason" and r.tickers == ("AAPL",)


def made_up_filings():
    ba = sorted((f for f in FILINGS if f["ticker"] == "BA"), key=lambda f: f["fiscal_year"])
    return {
        "full": FILINGS,
        "reversed": list(reversed(FILINGS)),
        "empty": [],
        "extra_ba": FILINGS + [{"accession": "0000000000-00-000001", "ticker": "BA", "fiscal_year": ba[-1]["fiscal_year"]}],
    }, ba[0]["fiscal_year"], ba[-1]["fiscal_year"]


def test_made_up_questions_keep_the_old_routes():
    """PR #116 review, finding 1: the 198 questions reach only 3 of the router's reasons.

    tests/fixtures/keyword_routes_made_up.json was recorded by running the router from b53ba9a
    (`git show b53ba9a:src/procrisk/agent/router.py`) on the cases in
    keyword_routes_made_up_cases.json, with the filing lists built here.
    """
    cases = json.loads((ROOT / "tests/fixtures/keyword_routes_made_up_cases.json").read_text(encoding="utf-8"))
    want = json.loads((ROOT / "tests/fixtures/keyword_routes_made_up.json").read_text(encoding="utf-8"))
    lists, ya, yb = made_up_filings()
    assert sorted(cases) == sorted(want)
    changed = []
    for cid, c in cases.items():
        q = c["question"].replace("{YA}", str(ya)).replace("{YB}", str(yb))
        if as_dict(router.route(q, ALIASES, lists[c["filings"]])) != want[cid]:
            changed.append(cid)
    assert changed == []
    reasons = " | ".join(v["reason"] for v in want.values())
    for kind in ("is outside the filings held", "with more than one year", "no filing matches",
                 "no filing for", "filings for fiscal", "two-year mention wording", "no multi-filing wording"):
        assert kind in reasons, kind


def test_build_route_two_years_with_a_missing_filing_takes_the_level2_path():
    # The keyword router never reaches this branch (the refusal comes first), but the AI router can.
    r = router.build_route("two_years", ("BA",), (2019, 2025), FILINGS)
    assert r.path == "level2" and r.reason == "two-year wording, but no BA filing for fiscal [2019]"


def test_the_docs_say_who_decides_the_refusal_and_that_the_path_can_change():
    doc = router.build_route.__doc__
    assert "may return a different path" in doc and "refusal_years" in doc
    d59 = (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8").split("## D59.")[1]
    for needle in ("refusal_years", "the path that comes back", "keyword_routes_made_up.json",
                   "git show b53ba9a:src/procrisk/agent/router.py"):
        assert needle in d59, needle
    r4 = (ROOT / "specs/004-ai-router/research.md").read_text(encoding="utf-8").split("## R4.")[1].split("## R5.")[0]
    assert "refusal_years" in r4


@pytest.mark.parametrize("path,tickers,years", [
    ("two_years", (), (2024, 2025)),          # no company
    ("two_years", ("BA",), (2025,)),          # one year
    ("many", ("BA",), ()),                    # one company is not a many-companies question
    ("elsewhere", (), ()),                    # unknown path
])
def test_build_route_rejects_a_route_it_cannot_build(path, tickers, years):
    with pytest.raises(ValueError):
        router.build_route(path, tickers, years, FILINGS)
