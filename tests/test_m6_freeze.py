"""M6 task T10: Level 4 and the measurement tools are frozen before the runs on the M6 set (D85).

eval/level3_freeze.json gets an "m6" section, as M5 got one (D63). It holds the commit, the models,
the SHA-256 of the Level 4 router prompt, and a SHA-256 for each file of Level 4, of the baselines'
measured path and of every tool that decides a result (measurement-rules.md section 1). Hashes are
taken with line endings set to LF. No test here opens a sealed folder.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

M6_FILES = [
    # The baselines and their grades (measurement-rules section 6, PR #155 review finding 5)
    "eval/runs/20261125_2316_level3_deepseek.v3.2_test.jsonl",
    "eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.grades.json",
    "eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl",
    "scripts/check_m6_set.py",
    "scripts/compare_m5_runs.py",
    "scripts/compare_m6_runs.py",
    "scripts/eval_retrieval.py",
    "scripts/grade_choices.py",
    "scripts/harm_check_m6.py",
    "scripts/run_answers_m6.py",
    "scripts/run_level4.py",
    "scripts/sc005_m6.py",
    "scripts/score_answers.py",
    "src/procrisk/agent/assemble4.py",
    "src/procrisk/agent/graph4.py",
    "src/procrisk/agent/router4.py",
    "src/procrisk/agent/wiring4.py",
    "src/procrisk/choice_grader.py",
    "src/procrisk/evaluate.py",
    "src/procrisk/route_scoring.py",
    "src/procrisk/termsearch.py",
    "src/procrisk/testset.py",
    # The checks the owner runs on the sealed set after the merge (PR #155 review finding 5)
    "src/procrisk/wording_overlap.py",
    "tests/test_answer.py",
    "tests/test_m6_wording_overlap.py",
]


def lf_sha256(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def m6():
    return json.loads((ROOT / "eval" / "level3_freeze.json").read_text(encoding="utf-8"))["m6"]


def test_the_m6_section_names_the_task_the_commit_and_the_models():
    s = m6()
    assert s["task"] == "T10" and s["frozen_on"] == "2026-12-03"
    assert re.fullmatch(r"[0-9a-f]{40}", s["commit"])
    assert s["models"] == {"ANSWER_MODEL": "deepseek.v3.2", "EMBED_MODEL": "amazon.titan-embed-text-v2:0"}
    assert "D85" in s["note"]


def test_the_m6_section_holds_the_level4_router_prompt():
    from procrisk.agent import router4
    assert m6()["router_prompt_sha256"] == hashlib.sha256(router4.SYSTEM.encode("utf-8")).hexdigest()


def test_the_m6_section_lists_exactly_the_frozen_files_and_they_are_unchanged():
    files = m6()["files"]
    assert sorted(files) == M6_FILES
    # M7 may change a frozen file only through a whole chain in the m7 section (tests/freeze_records.py).
    from freeze_records import recorded
    changed = [p for p, h in files.items() if lf_sha256(p) != h and not recorded(p, h)]
    assert changed == [], f"changed after the M6 freeze without an m7 record: {changed}"


def test_the_freeze_covers_every_file_the_measurement_rules_name():
    rules = (ROOT / "specs" / "005-level3-search" / "measurement-rules.md").read_text(encoding="utf-8")
    section1 = rules.split("## 1.")[1].split("## 2.")[0]
    for name in ("run_answers_m6.py", "testset.py", "score_answers.py", "grade_choices.py",
                 "compare_m6_runs.py", "sc005_m6.py", "harm_check_m6.py"):
        assert name in section1 and any(p.endswith("/" + name) for p in M6_FILES), name


def test_the_m5_baseline_hashes_still_hold():
    # The M2 and M5 sections are not rewritten: Level 3 stays as frozen for the baseline, apart from
    # changes recorded in the m7 section. M7's defaults keep Level 3's behaviour. M8 step 6 sends more text (D110).
    import test_level3_freeze as t3
    from freeze_records import recorded
    assert [p for p, h in t3.all_frozen().items() if t3.lf_sha256(ROOT / p) != h and not recorded(p, h)] == []


def test_the_level4_router_prompt_is_a_required_source_through_its_questions(tmp_path):
    # Research R6: at the freeze, the check reads the new router prompt. Its example questions are
    # the sources that matter (quoted whole questions). Its quoted fragments are Python line pieces,
    # so they are not phrases (PR #155 review, finding 3). A missing file stops the check (finding 7).
    import pytest
    from procrisk import wording_overlap as wo
    from test_m6_wording_overlap import git, make_root, write
    assert "src/procrisk/agent/router4.py" in wo.M6_REQUIRED and not hasattr(wo, "ROUTER_PROMPTS")
    root = make_root(tmp_path / "a")
    question, piece = "Which refiners mention cobalt supply in their filings?", "choose how a search tool handles cobalt"
    write(root, "src/procrisk/agent/router4.py", f'Q = "{question}"\nS = "{piece} refinery questions"')
    git(root, "add", "-A")
    examples = wo.m6_examples(root)
    assert question in examples and not any(piece in e for e in examples)
    with pytest.raises(FileNotFoundError, match="router4.py"):
        wo.m6_examples(make_root(tmp_path / "b", skip=("src/procrisk/agent/router4.py",)))


def test_the_rules_say_what_follows_a_flag_at_the_freeze():
    rules = (ROOT / "specs" / "005-level3-search" / "measurement-rules.md").read_text(encoding="utf-8")
    section7 = rules.split("## 7.")[1].split("## 8.")[0]
    assert "flagged by the wording check at the freeze" in section7 and "--drop" in section7


def test_d85_gives_the_owners_checks_before_the_unseal():
    text = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    d85 = text.split("## D85.")[1].split("\n## D")[0]
    for needle in ("M6_OVERLAP_QUESTIONS", "LEAK_CHECK_QUESTIONS", "48", "field names", "pass or fail",
                   "router4.py", "before the unseal", "the building session never runs",
                   "scripts/check_m6_set.py", "the sources", "--drop", "git diff --stat 9f9a446",
                   "plain numbers", "PR #155 review"):
        assert needle in d85, needle
    assert "On a failure it prints only counts per prompt" not in d85 or "plain numbers" in d85
