"""M5 stage 2 approval (owner, 1 Dec 2026, "Approve stage 2").

The owner approved building the AI router on the 16.5-hour outline in specs/004-ai-router/plan.md.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
START = "**M5 stage 2 (building) was approved by the owner on 1 Dec 2026**"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def rule_12():
    return next(l for l in read("AGENTS.md").splitlines() if l.startswith("12. **Milestones.**"))


def m5_stage2_text():
    # Only the M5 stage 2 sentences: the M3 and M4 text before them hold some of the same
    # phrases, so a check on the whole rule could not fail (PR #115 review, finding 1).
    rule = rule_12()
    start = rule.index(START)
    return rule[start:rule.index("M6 (", start)]   # M6's record follows (owner, 2 Dec 2026)


def test_rule_12_records_the_stage_2_approval():
    text = m5_stage2_text()
    assert text.startswith(START + ' ("Approve stage 2")')
    for needle in ("about 16.5 hours of tasks", "More time needs the owner's yes",
                   "dry-run cost (rule 6)", "`.claude/settings.json`", "owner's own yes",
                   "no AWS resource is created before its price is read (rule 4)",
                   "no agent creates, changes or deletes an AWS resource"):
        assert needle in text, needle
    assert "17 to 18" not in text          # the approved figure is 16.5 hours (finding 2)
    rule = rule_12()
    assert "M5 stage 2 needs the owner's own approval" not in rule
    assert rule.rstrip().endswith("M10 and later milestones are not approved.")   # M7 approved, 3 Dec 2026


def test_status_says_stage_2_is_approved():
    status = read("docs/STATUS.md")
    assert "Stage 2, the build, is not approved yet." not in status
    assert "Stage 2, the build, was approved on 1 Dec 2026" in status
