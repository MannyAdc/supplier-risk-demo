"""The owner's approval of M7 (3 Dec 2026, "Approve as suggested") and the close of M6 without T12.
The record is D90. Free: reads committed files only."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _rule12():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    return text.split("12. **Milestones.**")[1].split("\n## ")[0]


def test_rule_12_records_the_m7_approval_and_the_m6_close():
    rule = _rule12()
    for s in ('"Approve as suggested"', "specs/006-judge-fix/plan.md", "about 14 hours", "USD 5.5",
              "about 8.9", '"Keep Level 3"', "T12", "D90", "LEVEL4_JUDGE"):
        assert s in rule, s
    # PR #160 review: the first figure (USD 4.5, at most 6.5) ignored the mix of the new set.
    m7 = rule.split("**M8 ")[0]   # M8's own budget is also about USD 4.5
    assert "USD 4.5" not in m7 and "at most about 6.5" not in m7   # not "6.5": M5 has "16.5 hours"
    assert rule.rstrip().endswith("M10 and later milestones are not approved.")
    assert "M7 and later milestones are not approved" not in rule


def test_status_states_m6_s_result_and_m7():
    status = (ROOT / "docs" / "STATUS.md").read_text(encoding="utf-8")
    for s in ("28 of 48", "SC-001", "D88", "D90", "M7", "USD 5.5", "M10 and later milestones are not approved."):
        assert s in status, s
    assert "USD 4.5" not in status.split("M8 (")[0]
    assert "M7 and later milestones are not approved" not in status


def test_d90_records_the_decisions_and_the_plan_is_committed():
    text = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    d90 = text.split("## D90.")[1].split("\n## D")[0]
    for s in ('"Approve as suggested"', "24 questions", "unit rule", "T12", "about USD 1.4",
              '"fix all findings"', '"Keep Level 3"', "about USD 5.5", "about 8.9"):
        assert s in d90, s
    plan = (ROOT / "specs" / "006-judge-fix" / "plan.md").read_text(encoding="utf-8")
    assert "Chosen: keep it" in plan and "LEVEL4_JUDGE" in plan and "eval/sealed_m7/" in plan


def test_the_cost_approval_of_6_dec_is_recorded_everywhere():
    """The owner's "Approve M7" (6 Dec 2026) on the figures of D113, and the paid run tool in rule 6 (D122)."""
    rule = _rule12()
    for s in ('"Approve M7"', "USD 12.2", "about 21.3", "D122", "M7 resumed"):   # "M7 has resumed" until the close (D129)
        assert s in rule, s
    assert "M7 resumes after the owner decides on its cost" not in rule
    money = (ROOT / "AGENTS.md").read_text(encoding="utf-8").split("6. **Money.**")[1].split("\n7. ")[0]
    assert "`scripts/m7_runs.py --confirm-cost` (free without it)" in money
    status = (ROOT / "docs" / "STATUS.md").read_text(encoding="utf-8")
    assert "M7 resumes after the owner decides on its cost" not in status and "D122" in status
    d122 = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8").split("## D122.")[1].split("\n## D")[0]
    for s in ('"Approve M7"', "USD 12.22", "21.3", "scripts/m7_runs.py", "scripts/compare_m7_runs.py", "scripts/compare_levels.py",
              "scripts/m7_freeze.py", "harm_check_m6.py"):
        assert s in d122, s
    assert "D122" in (ROOT / "specs" / "006-judge-fix" / "plan.md").read_text(encoding="utf-8")


def test_the_plan_prices_the_new_set_by_kind():
    """PR #160 review finding 2: each run's figure comes from the cost of its own mix of questions."""
    plan = (ROOT / "specs" / "006-judge-fix" / "plan.md").read_text(encoding="utf-8")
    assert "12 × 0.064 + 8 × 0.0317 + 4 × 0.004" in plan
    assert "**about 5.5**" in plan and "**about 8.9**" in plan


def test_the_close_of_m7_is_recorded_everywhere():
    """The owner's "Close M7 now" (7 Dec 2026), with the release moved out of M7, and the owner's hours (D129)."""
    rule = _rule12()
    # Phrases unique to 7 Dec 2026: "Approve 2 hours" and "Approve 4 hours" are also M3's approvals of November.
    for s in ("M7 was completed on 7 Dec 2026", '"Close M7 now"', "D129", '"Yes, include the bug hunt"',
              "1, then 2, then 4 more hours", '"Yes, approve and fix"', "fix things in next 5 hours time"):
        assert s in rule, s
    assert rule.lstrip().startswith("Work only inside an approved milestone. The one exception is the bug hunt")
    constitution = (ROOT / ".specify" / "memory" / "constitution.md").read_text(encoding="utf-8")
    assert "The one exception is the bug hunt before publishing" in constitution
    # 1.0.3 added the exception (PR #227). A later wording change may raise the patch number (1.0.4, PR #229).
    patch = re.search(r"\*\*Version\*\*: 1\.0\.(\d+) ", constitution)
    assert patch and int(patch.group(1)) >= 3
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    d129 = decisions.split("## D129. M7 is complete (7 Dec 2026)")[1]
    for s in ('"Close M7 now"', "the release leaves M7", "USD 12.72", "four times", '"Yes, include the bug hunt"',
              "The hours were not measured by task."):
        assert s in d129, s
    status = (ROOT / "docs" / "STATUS.md").read_text(encoding="utf-8")
    assert status.count("M7 is complete (D129)") == 2
