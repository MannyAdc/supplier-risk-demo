"""M5 stage 1: the AI router plan (owner, 1 Dec 2026, "Approve M5 stage 1").

The owner found that Level 3's path is chosen by a keyword match (BUILD_LOG, 1 Dec 2026) and chose
to replace it with an AI router. Stage 1 is the spec, the plan and a price check. It writes no
product code, makes no paid call and changes nothing on AWS.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def rule_12():
    agents = read("AGENTS.md")
    return next(l for l in agents.splitlines() if l.startswith("12. **Milestones.**"))


def test_the_approval_is_recorded_in_rule_12():
    rule = rule_12()
    assert 'M5 (an AI router for Level 3) stage 1 was approved by the owner on 1 Dec 2026 ("Approve M5 stage 1")' in rule
    for needle in ("about 2 to 3 hours", "specs/004-ai-router/", "writes no product code",
                   "makes no paid call", "changes nothing on AWS"):   # stage 2: test_m5_stage2_approval.py
        assert needle in rule, needle
    assert rule.rstrip().endswith("M10 and later milestones are not approved.")   # M7: 3 Dec 2026
    assert "M5 and later milestones are not approved." not in rule


def test_the_spec_keeps_the_owner_choices():
    spec = read("specs/004-ai-router/spec.md")
    for needle in ("Router only", "fails safe", "agentic RAG", "separate session",
                   "keyword router MUST stay", "No new AWS resource", "one release",
                   "90 percent", "negative result"):
        assert needle in spec, needle
    assert "production" not in spec.lower() and "scalable" not in spec.lower()


def test_the_research_loop_is_kept_as_a_future_idea():
    # The owner (1 Dec 2026): "Router only but make sure to document it as future enhancement idea".
    ideas = read("docs/FUTURE_IDEAS.md")
    start = ideas.index("## A research loop")
    part = ideas[start:ideas.find("\n## ", start + 1) if ideas.find("\n## ", start + 1) != -1 else len(ideas)]
    for needle in ("research_filing", "not approved", "USD", "hours", "switched on and off",
                   "[inference"):
        assert needle in part, needle
    assert "docs/FUTURE_IDEAS.md" in read("specs/004-ai-router/spec.md")


def test_the_plan_files_exist_and_answer_the_open_questions():
    d = "specs/004-ai-router/"
    research = read(d + "research.md")
    for needle in ("JSON", "config/companies.json", "Level 2 path", "keyword", "eval/level3_freeze.json",
                   "two fiscal years", "no company", "separate session", "sealed", "LEAK_CHECK_QUESTIONS",
                   "Decision", "Rationale", "Alternatives"):
        assert needle in research, needle
    for name in ("data-model.md", "quickstart.md", "contracts/router.md", "contracts/route-note.md"):
        assert read(d + name).strip(), name


def test_the_price_check_rereads_the_official_page():
    price = read("specs/004-ai-router/price-check.md")
    for needle in ("0.6386", "1.9055", "aws.amazon.com/bedrock/pricing", "1 Dec 2026", "[read",
                   "No new AWS resource", "dry run"):
        assert needle in price, needle


def test_the_stage_2_outline_adds_up_and_asks_for_approval():
    import re
    plan = read("specs/004-ai-router/plan.md")
    part = plan[plan.index("## Stage 2 task outline"):]
    rows = re.findall(r"^\| S\d+[a-z]? \|.*\| ([0-9.]+) \|$", part, re.M)   # S7a to S7d: D63
    total = sum(float(h) for h in rows)
    assert len(rows) >= 8
    assert f"{total:g} hours" in part, total          # the stated sum is computed from the rows
    # Stage 2 was approved after this test was written (PR #115), so the plan now says so (PR #124 review).
    assert "was approved on 1 Dec 2026" in part and "one release" in part


def test_status_names_m5():
    status = read("docs/STATUS.md")
    assert "M5 and later milestones are not approved" not in status
    assert "Milestone 5 (an AI router for Level 3)" in status and "stage 1" in status
