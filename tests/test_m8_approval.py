"""The owner's approval of M8, the search tuning (3 Dec 2026, "Approve the plan"), and the pause of M7.
The record is D97. Free: reads committed files only."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_rule_12_records_the_m8_approval_and_the_pause_of_m7():
    rule = _read("AGENTS.md").split("12. **Milestones.**")[1].split("\n## ")[0]
    m8 = rule.split("**M8 ")[1]
    for s in ('"Approve the plan"', "specs/007-search-tuning/plan.md", "about 17.5 hours", "about USD 4.5",
              "at most about 7", "M7 was paused", "D97", "on AWS", "M8 was completed on 6 Dec 2026", "D121"):
        assert s in m8, s
    assert rule.rstrip().endswith("M10 and later milestones are not approved.")
    assert "M8 and later milestones are not approved" not in rule


def test_status_and_d97_agree_with_the_plan():
    status, plan = _read("docs/STATUS.md"), _read("specs/007-search-tuning/plan.md")
    d97 = _read("docs/DECISIONS.md").split("## D97.")[1].split("\n## D")[0]
    for text in (status, d97):
        for s in ("M8", "about 17.5 hours", "about USD 4.5", "at most about 7", "paused"):
            assert s in text, s
    assert '"Approve the plan"' in d97 and '"Approve the plan"' in plan
    assert "The build is not approved yet" not in plan
    assert "M10 and later milestones are not approved." in status
