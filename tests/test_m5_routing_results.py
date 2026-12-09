"""M5 task S8: the routing results, and SC-001 as the owner revised it (D69).

The figures in D69 must match the three result files. The revision must be written next to the
original bar, with the result it was revised after (measurement-rules.md, section 2).
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import route_scoring as rs  # noqa: E402

KEYWORD = ROOT / "eval/results/routing_2026-12-01_m5_keyword.json"
AI = ROOT / "eval/results/routing_2026-12-01_m5_ai.json"
OLD = ROOT / "eval/results/routing_2026-12-01_test_ai.json"


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def d69():
    return (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8").split("## D69.")[1].split("\n## ")[0]


def test_d69_gives_the_counts_from_the_files():
    text = d69()
    for path in (KEYWORD, AI):
        s = load(path)["summary"]
        assert f"{s['correct']} of {s['n']}" in text
        for kind in ("level2", "many", "two_years"):
            v = s["by_kind"][kind]
            assert f"{kind} {v['correct']} of {v['n']}" in text, (path.name, kind)
        lo, hi = rs.wilson(s["correct"], s["n"])
        assert f"{lo:.2f} to {hi:.2f}" in text


def test_d69_gives_the_paired_test():
    x, y = rs.discordant(load(KEYWORD)["rows"], load(AI)["rows"])
    p = rs.mcnemar(x, y)
    text = d69()
    assert f"right only with the keyword router {x}" in text and f"right only with the AI router {y}" in text
    assert f"p = {p:.1e}" in text


def test_d69_gives_each_ai_miss():
    text = d69()
    for r in load(AI)["rows"]:
        if not r["correct"]:
            assert f"`{r['qid']}`" in text, r["qid"]


def test_the_regression_check_passed_and_the_spend_is_given():
    old = load(OLD)
    assert old["regression"]["passed"] is True and old["summary"]["correct"] == 50
    text = d69()
    total = load(AI)["spent_usd"] + old["spent_usd"]
    assert f"USD {load(AI)['spent_usd']:.4f}" in text and f"USD {old['spent_usd']:.4f}" in text
    assert f"USD {total:.4f}" in text and "50 of 50" in text


def test_sc001_is_revised_next_to_the_original_bar():
    rules = (ROOT / "specs/004-ai-router/measurement-rules.md").read_text(encoding="utf-8")
    part = rules[rules.index("## 2. Measured better"):rules.index("## 3.")]
    for needle in ("at least 44 of 48", "Revised after the S8 result", "Yes, revise SC-001 that way",
                   "p below 0.05", "43 of 48", "Claude chose", "SC-002 and SC-003 are not changed"):
        assert needle in part, needle
    spec = (ROOT / "specs/004-ai-router/spec.md").read_text(encoding="utf-8")
    sc1 = next(l for l in spec.splitlines() if l.startswith("- **SC-001**"))
    assert "revised" in sc1 and "measurement-rules.md" in sc1


def test_build_log_records_the_overruled_suggestion():
    log = (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")
    part = log[log.index("## Overruled suggestions"):]
    assert "Keep SC-001's bar" in part and "Yes, revise SC-001 that way" in part
