"""AGENTS.md rule 12 records the owner's approval of M6 stage 2 (2 Dec 2026, 08:53 by `Get-Date`).

The owner's words in chat: "Yes to all your suggestions except 5. [...] Explain. Approve M6 stage 2".
After Claude explained decision 5 and changed its suggestion to paid answers on the 50 old questions,
the owner said "B, go ahead with the record PR".
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "specs" / "005-level3-search"
START = "**M6 stage 2 (building) was approved by the owner on 2 Dec 2026**"


def read(path):
    return path.read_text(encoding="utf-8")


def rule_12():
    text = read(ROOT / "AGENTS.md")
    return next(line for line in text.splitlines() if line.startswith("12. **Milestones.**"))


def test_rule_12_records_m6_stage_2():
    rule = rule_12()
    m6 = rule[rule.index(START):]
    for needle in ('("Yes to all your suggestions except 5.', 'Approve M6 stage 2")',
                   '"B, go ahead with the record PR"', "about 23 hours",
                   "about USD 6 to 6.4", "decisions 1 to 4, 6 and 7", "decision 5",
                   "More time needs the owner's yes", "dry-run cost (rule 6)",
                   "no agent creates, changes or deletes an AWS resource by any route"):
        assert needle in m6, needle
    # The stage 1 record stays as it was, and stage 2 follows it.
    assert rule.index("Stage 2 needs the owner's own approval.") < rule.index(START)
    assert rule.rstrip().endswith("M10 and later milestones are not approved.")   # M7 approved, 3 Dec 2026


def test_pr140_review_fixes():
    rule = rule_12()
    m6 = rule[rule.index(START):]
    # Finding 5: the owner's words open the record, as in the M5 record.
    assert m6.startswith(START + ' ("Yes to all your suggestions except 5.')
    # Finding 3: the cost the plan gave when the owner approved, then after decision 5.
    assert "about USD 5 to 5.7" in m6 and "about USD 6.4 with paid answers on the old questions" in m6
    plan = read(SPEC / "plan.md")
    # Finding 1: the baseline for the 50 old questions is named, with the reason.
    assert "20261125_2316_level3_deepseek.v3.2_test.jsonl" in plan
    sc003 = next(l for l in read(SPEC / "spec.md").splitlines() if l.startswith("- **SC-003**"))
    assert "20261125_2316_level3_deepseek.v3.2_test.jsonl" in sc003 and "D69" in sc003
    # Finding 2: T12 holds both paid runs, with its hours re-estimated.
    t12 = next(l for l in plan.splitlines() if l.startswith("| T12 |"))
    assert "50 old questions" in t12 and "paid" in t12 and t12.rstrip().endswith("| 1.25 |")
    # Finding 4: the withdrawn suggestion is marked.
    row5 = next(l for l in plan.splitlines() if l.startswith("| 5 |"))
    assert "withdrawn" in row5 and "paid answers, about USD 0.7" in row5
    # Finding 5: the plan's paid-run table adds up, and holds the new row.
    assert "| M6 answers on the 50 old questions (harm check, decision 5) | about USD 0.7 |" in plan
    rows = [l for l in plan.split("## Paid runs")[1].split("\n## ")[0].splitlines()
            if l.startswith("| ") and not l.startswith(("| Step", "|---", "| **All**"))]
    low = high = 0.0
    for row in rows:
        numbers = [float(x) for x in re.findall(r"[0-9]+\.[0-9]+", row.rstrip(" |").rsplit("|", 1)[1])]
        low, high = low + numbers[0], high + numbers[-1]
    assert (round(low, 1), round(high, 1)) == (6.0, 6.4)
    # Finding 6: the old questions keep M2's scoring rules, so the grader row needs no new calls.
    grader = next(l for l in read(SPEC / "price-check.md").splitlines() if l.startswith("| Grader |"))
    assert "keep M2's scoring rules" in grader


def test_the_plan_records_the_owner_choices():
    plan = read(SPEC / "plan.md")
    assert "**The owner's choices (2 Dec 2026).**" in plan
    assert "routes only (free)" not in plan and "about USD 0.03" in plan
    assert "routes only, decision 5" not in plan
    assert "about USD 6 to 6.4" in plan


def test_the_price_check_total_adds_up():
    check = read(SPEC / "price-check.md")
    assert "(decision 5, optional)" not in check
    rows = [l for l in check.split("## Estimates per paid step")[1].split("\n## ")[0].splitlines()
            if l.startswith("| ") and not l.startswith(("| Step", "|---", "| **All**"))]
    low = high = 0.0
    for row in rows:
        figure = row.rstrip(" |").rsplit("|", 1)[1]
        numbers = [float(x) for x in re.findall(r"[0-9]+\.[0-9]+", figure)]
        low, high = low + numbers[0], high + numbers[-1]
    assert (round(low, 1), round(high, 1)) == (6.0, 6.4)
    assert "**about USD 6 to 6.4**" in check


def test_status_and_spec_name_the_approval():
    status = read(ROOT / "docs" / "STATUS.md")
    assert "M6 stage 2 (the build) was approved on 2 Dec 2026" in status
    assert "Later stages are not approved" not in status
    spec = read(SPEC / "spec.md")
    assert '"Approve M6 stage 2"' in spec
