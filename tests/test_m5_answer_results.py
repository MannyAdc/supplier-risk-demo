"""M5 task S9: the answer results and the answer key check (D70).

D70's figures must match the committed result files: the comparison from compare_m5_runs.py and
the key check's comparison and verdict files. CI has no M5 question file, so nothing here reads it.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMPARE = ROOT / "eval/results/answers_2026-12-01_m5_compare.txt"
KEYCHECK = ROOT / "eval/results/key_check_2026-12-02"
RUNS = {"Level 2": "level2", "Level 3, keyword router": "keyword", "Level 3, AI router": "ai"}


def d70():
    return (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8").split("## D70.")[1].split("\n## ")[0]


def compare_text():
    return COMPARE.read_text(encoding="utf-8")


def test_d70_gives_each_runs_counts_and_intervals():
    text = d70()
    for label in RUNS:
        line = next(l for l in compare_text().splitlines() if l.strip().startswith(label + ":"))
        total = re.search(r": (\d+ of 48 \(\d\.\d\d to \d\.\d\d\))", line).group(1)
        assert total in text, (label, total)
        for kind, share in re.findall(r"(level2|many|two_years) (\d+ of 16)", line):
            assert f"{kind} {share}" in text, (label, kind)


def test_d70_gives_sc002_and_the_paired_tests():
    text, cmp = d70(), compare_text()
    assert "SC-002" in text and re.search(r"SC-002: .*: passed", cmp)
    assert "27 against 17" in text and "19 against 9" in text
    for a, b, x, y, p in re.findall(r"(\w+) against (\w+): (\d+) and (\d+), p = ([\d.e-]+)", cmp):
        assert f"{a} against {b}: {x} and {y}, p = {p}" in text, (a, b)


def test_d70_gives_the_noise_split_routing_and_sc005():
    text, cmp = d70(), compare_text()
    m = re.search(r"route changed (\d+) .*run noise (\d+)", cmp)
    assert f"route changed {m.group(1)}" in text and f"run noise {m.group(2)}" in text
    assert re.search(r"Routing scored again from the AI run: 44 of 48", cmp) and "44 of 48" in text
    s = re.search(r"median router time ([\d.]+) s .*median router cost USD ([\d.]+)", cmp)
    assert f"{s.group(1)} seconds" in text and f"USD {s.group(2)}" in text


def _log(name):
    return [json.loads(l) for l in open(ROOT / "eval/runs" / name, encoding="utf-8")]


def test_d70_gives_the_spend_from_the_logs():
    """PR #135 review: the spend is read from the logs, not written into the test."""
    text = d70()
    price = json.loads((ROOT / "config/prices.json").read_text(encoding="utf-8"))["models"]["deepseek.v3.2"]
    stopped = sum(r.get("cost_usd") or 0 for r in _log("20261201_2141_level3_deepseek.v3.2_keyword_m5.jsonl"))
    keyword = sum(r["cost_usd"] for r in _log("20261201_2159_level3_deepseek.v3.2_keyword_m5.jsonl"))
    ai = sum(r["cost_usd"] for r in _log("20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl"))
    level2 = sum(r["input_tokens"] * price["input_per_million"] / 1e6 + r["output_tokens"] * price["output_per_million"] / 1e6
                 for r in _log("20261201_2220_level2_deepseek.v3.2_m5.jsonl"))
    grader = 0.0042   # printed by grade_choices.py (0.0019 + 0.0001 + 0.0022); the grades files hold no spend
    for usd in (stopped, keyword, ai, level2):
        assert f"USD {usd:.4f}" in text, usd
    assert f"USD {grader:.4f}" in text
    assert f"USD {stopped + keyword + ai + level2 + grader:.2f}" in text


def test_d70_gives_the_key_check_from_its_files():
    text = d70()
    for team in ("A", "B"):
        c = json.loads((KEYCHECK / f"compare_{team}.json").read_text(encoding="utf-8"))
        assert f"team {team} agreed on {len(c['agree'])}" in text, team
        for d in c["disagree"]:
            assert f"`{d['id']}`" in text, (team, d["id"])
    verdicts = json.loads((KEYCHECK / "verdicts.json").read_text(encoding="utf-8"))
    for qid, vs in verdicts.items():
        assert f"`{qid}`" in text
        if all(v[0] == "key_right" for v in vs):
            continue
        assert "two fair readings" in text
    assert (KEYCHECK / "review_sheet.md").exists() and "review_sheet.md" in text


def test_d70_gives_the_key_audit_and_the_owners_marks():
    text = d70()
    audits = json.loads((KEYCHECK / "audit.json").read_text(encoding="utf-8"))["audits"]
    assert len({a["id"] for a in audits}) == 48
    right = sum(a["verdict"] == "key_right" for a in audits)
    wrong = sum(a["verdict"] == "key_wrong" for a in audits)
    two = sorted(a["id"] for a in audits if a["verdict"] == "both_defensible")
    assert f"{right} key right" in text and f"{wrong} key wrong" in text
    for qid in two:
        assert f"`{qid}`" in text, qid
    assert "Just note as I agree for the 8 keys" in text
    sheet = (KEYCHECK / "review_sheet.md").read_text(encoding="utf-8")
    assert "Just note as I agree for the 8 keys" in sheet
