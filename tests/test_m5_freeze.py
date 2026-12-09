"""M5 task S7: the AI router is frozen for its test run (specs/004-ai-router research R5).

Also the owner's addition to S9 (1 Dec 2026, "Yes, add Level 2"): a Level 2 run on the 48
sealed questions, so Level 2, the keyword router and the AI router can be compared on them.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def lf_sha256(path):
    return hashlib.sha256((ROOT / path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def test_s9_includes_a_level2_run_on_the_sealed_set():
    plan = read("specs/004-ai-router/plan.md")
    s9 = next(l for l in plan.splitlines() if l.startswith("| S9 |"))
    assert "Level 2" in s9 and '"Yes, add Level 2"' in s9
    price = read("specs/004-ai-router/price-check.md")
    row = next(l for l in price.splitlines() if l.startswith("| Level 2 answers on the 48"))
    assert "about USD 0.15" in row and "D32" in row


def test_the_m5_freeze_section():
    from procrisk.agent import ai_router
    m5 = json.loads(read("eval/level3_freeze.json"))["m5"]
    assert m5["task"] == "S7" and m5["frozen_on"] == "2026-12-01"
    assert re.fullmatch(r"[0-9a-f]{40}", m5["commit"])
    assert m5["router_prompt_sha256"] == hashlib.sha256(ai_router.SYSTEM.encode("utf-8")).hexdigest()
    from freeze_records import recorded
    path = "src/procrisk/agent/ai_router.py"
    assert list(m5["files"]) == [path] and (lf_sha256(path) == m5["files"][path] or recorded(path, m5["files"][path]))      # changed only with a record
    assert m5["models"] == {"ANSWER_MODEL": "deepseek.v3.2"}
    assert "D63" in m5["note"]


def test_the_raise_to_24_hours_is_recorded():
    # The owner, 1 Dec 2026: "Approve 24 hours", after the audit of the measurement plan.
    rule = next(l for l in read("AGENTS.md").splitlines() if l.startswith("12. **Milestones.**"))
    m5 = rule[rule.index("**M5 stage 2 (building) was approved"):]
    assert '("Approve 24 hours"' in m5 and "about 24 hours of tasks" in m5


def test_the_plan_has_the_measurement_tool_tasks():
    plan = read("specs/004-ai-router/plan.md")
    for task, needle in (("S7a", "M5 sealed set"), ("S7b", "vectors"), ("S7c", "before the unseal"),
                         ("S7d", "scorer")):
        row = next(l for l in plan.splitlines() if l.startswith(f"| {task} |"))
        assert needle in row, task
    s8 = next(l for l in plan.splitlines() if l.startswith("| S8 |"))
    s9 = next(l for l in plan.splitlines() if l.startswith("| S9 |"))
    assert "score_routes.py" in s8 and "question by question" in s9 and "SC-005" in s9


def plan_rows():
    plan = read("specs/004-ai-router/plan.md")
    return [l for l in plan.splitlines() if re.match(r"^\| S\d+[a-z]? \|", l)]


def test_the_vectors_come_after_the_unseal():
    # PR #124 review, finding 1: embedding the questions opens the sealed folder.
    rows = plan_rows()
    s7b = next(i for i, l in enumerate(rows) if l.startswith("| S7b |"))
    s7c = next(i for i, l in enumerate(rows) if l.startswith("| S7c |"))
    assert s7b > s7c and "after the unseal" in rows[s7b]
    assert "Then the owner unseals" in rows[s7c]


def test_the_required_fields_are_written_before_the_check():
    # PR #124 review, finding 2: the field list exists before the owner's field-name check.
    data = read("specs/004-ai-router/data-model.md")
    part = data[data.index("## Fields the scripts read"):]
    for field in ("answer_kind", "options", "tolerance_abs", "alternatives", "evidence", "pattern",
                  "nocase", "accession", "item", "qid", "qtype", "tickers", "fiscal_years"):
        assert f"`{field}`" in part, field


def test_the_owner_checks_match_in_the_plan_and_d63():
    # PR #124 review, finding 3.
    s7 = next(l for l in plan_rows() if l.startswith("| S7 |"))
    d63 = read("docs/DECISIONS.md").split("## D63.")[1].split("\n## ")[0]
    for text in (s7, d63):
        for needle in ("field names", "48", "wording check", "leak check"):
            assert needle in text, needle


def test_agents_gives_24_as_the_approved_figure():
    # PR #124 review, finding 4.
    rule = next(l for l in read("AGENTS.md").splitlines() if l.startswith("12. **Milestones.**"))
    assert "The approved figure is 16.5 hours." not in rule
    assert "The approved figure is now about 24 hours" in rule


def test_the_price_total_includes_the_vectors_and_the_reruns():
    # PR #124 review, finding 5.
    price = read("specs/004-ai-router/price-check.md")
    assert any(l.startswith("| Question vectors for the 48") for l in price.splitlines())
    assert any(l.startswith("| Reruns of disputed questions") for l in price.splitlines())


def test_the_readme_recheck_has_a_task():
    # PR #124 review, finding 6.
    s10 = next(l for l in plan_rows() if l.startswith("| S10 |"))
    assert "6 of 6" in s10 and "full routes" in s10
    assert "M5 stage 2 needs the owner's own approval" not in read("specs/004-ai-router/plan.md")


def test_the_two_freeze_sections_do_not_overlap():
    f = json.loads(read("eval/level3_freeze.json"))
    assert not set(f["files"]) & set(f["m5"]["files"])


def test_d63_records_the_freeze_and_the_owner_checks():
    text = read("docs/DECISIONS.md").split("## D63.")[1].split("\n## ")[0]
    for needle in ("eval/level3_freeze.json", "router_prompt_sha256", "the owner runs", "48",
                   "M5_OVERLAP_QUESTIONS", "LEAK_CHECK_QUESTIONS", "pass or fail"):
        assert needle in text, needle
