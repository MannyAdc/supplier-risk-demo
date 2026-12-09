"""M9's approval is recorded where AGENTS.md, docs/STATUS.md and docs/DECISIONS.md agree (D131)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _rule_12() -> str:
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    return text[text.index("12. **Milestones.**"):text.index("## Branches, commits and pull requests")]


def test_rule_12_records_the_m9_approval():
    rule = _rule_12()
    assert "**M9 (Level 4's judge checks the time and status" in rule
    assert '"I want you to start these parts"' in rule and "8 Dec 2026" in rule
    assert "about 4.5 to 5 hours in two pull requests" in rule
    assert "specs/014-judge-year-check/" in rule and "D131" in rule
    assert rule.rstrip().endswith("M10 and later milestones are not approved.")


def test_status_and_d131_agree():
    status = (ROOT / "docs" / "STATUS.md").read_text(encoding="utf-8")
    assert "M9 (Level 4's judge checks the time and status" in status and "about 4.5 to 5 hours" in status
    assert "M10 and later milestones are not approved." in status
    d = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    d131 = d[d.index("## D131."):]
    assert '"I want you to start these parts"' in d131 and "4.5 to 5 hours" in d131 and "specs/014-judge-year-check/" in d131
