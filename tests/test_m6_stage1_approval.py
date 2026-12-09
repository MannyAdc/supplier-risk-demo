"""AGENTS.md rule 12 records the owner's approval of M6 stage 1 (2 Dec 2026, 01:06 by `Get-Date`).

The owner's words in chat: "Yes, approve M6 stage 1". Stage 1 is a plan only. Stage 2 needs the
owner's own approval.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The title gained "called Level 4 since D74" in PR #144 (the owner's naming decision).
START = ("M6 (Level 3 search and the many-companies two-year path, called Level 4 since D74) "
         "stage 1 was approved by the owner on 2 Dec 2026")


def rule_12():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    return next(line for line in text.splitlines() if line.startswith("12. **Milestones.**"))


def test_rule_12_records_m6_stage_1():
    rule = rule_12()
    m6 = rule[rule.index(START):]
    assert m6.startswith(START + ' ("Yes, approve M6 stage 1")')
    needles = ("D70", "`specs/005-level3-search/`",
               "writes no product code, makes no paid call and changes nothing on AWS",
               "Stage 2 needs the owner's own approval", "about 18 to 24 hours", "USD 3 to 6")
    for needle in needles:
        assert needle in m6, needle
    assert "M6 and later milestones are not approved" not in rule
    assert rule.rstrip().endswith("M10 and later milestones are not approved.")   # M7 approved, 3 Dec 2026


def test_pr137_review_fixes():
    m6 = rule_12()[rule_12().index(START):]
    # Finding 1: an approved figure for stage 1, as M4 and M5 have.
    assert "at about 2 to 3 hours" in m6 and "Any raise needs the owner's yes" in m6
    # Finding 2: the data the analysis may read.
    assert "the M5 run logs, the unsealed M5 set (D64) and the filing texts" in m6
    # Finding 3: the source of the estimate.
    assert "Claude's rough estimate in chat" in m6
    # Finding 4: the two terms are explained.
    assert "missed mentions (" in m6 and "(which companies mention a topic in both of two years" in m6
