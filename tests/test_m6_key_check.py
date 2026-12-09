"""M6, before the paid runs: the owner's check of 8 keys, and the free check over all 48 (D87).

measurement-rules.md section 7 and D86's next steps. Free: reads committed files only, never the set.
"""
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import testset  # noqa: E402
DRAWN = ["M6-M-03", "M6-M-10", "M6-T-01", "M6-T-05", "M6-B-03", "M6-B-12", "M6-L-04", "M6-L-09"]
SHEET = ROOT / "eval" / "results" / "key_check_m6_2026-12-03" / "review_sheet.md"


def d87() -> str:
    return (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8").split("## D87.")[1].split("\n## D")[0]


def test_the_sheet_holds_the_8_drawn_questions_in_order():
    text = SHEET.read_text(encoding="utf-8")
    heads = [line for line in text.splitlines() if line.startswith("## ")]
    assert [h.split("`")[1] for h in heads] == DRAWN
    assert text.count("**Your verdict:**") == 8 and "20261202" in text


def test_d87_records_the_owners_verdict_and_the_free_check():
    text = d87()
    for needle in ['"Agree with all 8"', "review_sheet.md", "M6-T-08", "no key is dropped",
                   "27 set, 12 choice, 4 number, 3 terms, 1 change and 1 text", "no error",
                   "priced from its tokens", "[tested]", "Docker", "before any paid run"] + DRAWN:
        assert needle in text, needle


def _m6_set():
    """The unsealed M6 set through the loader. It is git-ignored, so CI skips."""
    try:
        return testset.load(ROOT, "m6")
    except testset.SealError as e:
        if "missing" in str(e):
            pytest.skip("the M6 set file is not in this checkout")
        raise


def test_d87_counts_match_the_set():
    """PR #157 review: tie D87's counts and its 4 / 3 / 1 split to the set itself."""
    qs = {q["qid"]: q for q in _m6_set()}
    assert Counter(q["answer_kind"] for q in qs.values()) == {
        "set": 27, "choice": 12, "number": 4, "terms": 3, "change": 1, "text": 1}
    for qid in ("M6-M-03", "M6-B-03"):
        assert any(e.get("pattern") for e in qs[qid]["evidence"]), qid
    for qid in ("M6-T-01", "M6-T-05"):
        assert qs[qid].get("mention_pattern"), qid
    for qid in ("M6-M-10", "M6-B-12", "M6-L-09"):
        assert qs[qid].get("needs_meaning") is True, qid
    assert qs["M6-L-04"]["answer_kind"] == "text"


def test_d87_states_the_reach_of_its_word_search_and_free_check():
    """PR #157 review findings 1 to 3: no claim beyond what the kept script prints."""
    text = d87()
    assert "not compared" in text and "MSFT" in text and "PG" in text
    assert "Of Tesla's two filings" in text and "Of Apple's" in text
    assert "not that a key is right" in text
    assert "the sheet's wording" in text


def test_the_free_check_prints_how_level_2_is_priced():
    """PR #157 review finding 4: the kept script shows the Level 2 pricing line."""
    script = (SHEET.parent / "free_check48.py").read_text(encoding="utf-8")
    assert '"  Level 2"' in script
