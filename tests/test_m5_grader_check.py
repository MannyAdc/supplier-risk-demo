"""M5 task S7d: the hybrid grader's check before any M5 answer run (D67).

Two runs. The first used an easy check set: its 12 M2 replies were bare option words, so the
grader saw only the 41 made-up free-text items (PR #130 review). The second adds a harder part
and a grader instruction for replies that could not see one of the filings. D67's figures must
match the result files.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import choice_grader as cg  # noqa: E402

FIRST = ROOT / "eval/results/grader_check_2026-12-01.json"
SECOND = ROOT / "eval/results/grader_check_2026-12-01_harder.json"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def d67():
    return (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8").split("## D67.")[1].split("\n## ")[0]


def figures(result):
    rows = result["rows"]
    free = [r for r in rows if cg.exact_option(r["answer"], r["options"]) is None]
    return {"items": len(rows), "agree": sum(r["got"] == r["expected"] for r in rows),
            "free": len(free), "free_agree": sum(r["got"] == r["expected"] for r in free)}


def test_the_first_run_is_recorded_with_its_honest_figures():
    f = figures(load(FIRST))
    assert (f["items"], f["agree"], f["free"], f["free_agree"]) == (56, 55, 41, 40)
    text = d67()
    assert "55 of 56" in text and "40 of 41" in text and "bare option words" in text
    assert "no real free-text reply from any run was graded" in text


def test_the_grader_is_told_what_to_do_with_a_filing_it_could_not_see():
    assert "could not see" in cg.SYSTEM


def test_the_harder_part_is_harder():
    items = cg.harder_checks(ROOT)
    assert len(items) >= 30
    long_with_quotes = [i for i in items if len(i["answer"]) > 200 and '"' in i["answer"]]
    assert len(long_with_quotes) >= 15
    companies = {i["question"].split(" ")[1] for i in items}
    assert len(companies) >= 4
    unseen = [i for i in items if i["expected"] == "unclear" and "not" in i["answer"].lower()
              and ("retrieved" in i["answer"].lower() or "excerpt" in i["answer"].lower())]
    assert len(unseen) >= 6
    assert {"both", "neither", "yes", "no", "unclear"} <= {i["expected"] for i in items}
    for i in items:
        assert i["expected"] in i["options"] + ["unclear"]


def test_the_check_now_has_three_parts():
    assert len(cg.harder_checks(ROOT)) + len(cg.made_up_checks(ROOT)) + len(cg.m2_checks(ROOT)) >= 86


def test_the_second_run_passed_and_d67_gives_its_figures():
    r = load(SECOND)
    f = figures(r)
    assert r["passed"] is True and f["agree"] / f["items"] >= cg.THRESHOLD
    assert abs(r["agreement"] - f["agree"] / f["items"]) < 1e-9
    text = d67()
    assert f"{f['agree']} of {f['items']}" in text
    assert f"{f['free_agree']} of {f['free']}" in text
    assert f"USD {r['spent_usd']:.4f}" in text
    for row in r["rows"]:
        if row["got"] != row["expected"]:
            assert row["answer"][:40] in text, row["answer"][:40]
    assert "Yes, harder check" in text
