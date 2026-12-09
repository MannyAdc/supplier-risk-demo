"""The wording check for the M5 sealed set (specs/004-ai-router research R7).

The separate session that writes the sealed set runs this check on it, with
M5_OVERLAP_QUESTIONS pointing at the sealed file, and reports only pass or fail with the count
of close matches. The building session never sets M5_OVERLAP_QUESTIONS. Without it, only the
tests on made-up text below run.
"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import wording_overlap as wo  # noqa: E402


def test_example_wordings_are_the_quoted_questions_in_the_plan(tmp_path):
    (tmp_path / "a.md").write_text('Ask "Which firms sell boats?" or "What is it?" but not "a word".', encoding="utf-8")
    assert wo.example_wordings([tmp_path / "a.md"]) == ["Which firms sell boats?", "What is it?"]


def test_the_plan_has_example_wordings():
    found = wo.example_wordings(wo.plan_files(ROOT))
    assert len(found) >= 5
    assert "Which firms mention tariffs?" in found


def test_a_close_match_is_found_and_a_different_question_is_not():
    examples = ["Which firms mention tariffs?"]
    assert wo.close_matches(["Which firms mention tariffs?"], examples) == 1
    assert wo.close_matches(["which firms mention   Tariffs ?"], examples) == 1      # case and spaces
    assert wo.close_matches(["Which firms mention tariff risks?"], examples) == 1    # one word changed
    assert wo.close_matches(["Name every company whose risk section brings up cyber attacks."], examples) == 0


def test_a_swapped_word_or_a_reworded_subset_is_close():
    # PR #117 review, finding 3: the character score alone missed these.
    examples = ["Which firms mention tariffs?", "Which companies mention tariffs?"]
    assert wo.close_matches(["Which firms discuss tariffs?"], examples) == 1
    assert wo.close_matches(["Which of the 20 companies mention tariffs in their risk factors?"], examples) == 1
    assert wo.close_matches(["Did any of these businesses report a drop in pension costs last year?"], examples) == 0
    # The same natural shape on another topic is not a copy. Flagging it would push the writer
    # away from ordinary wordings, which would be unfair to the keyword router.
    assert wo.close_matches(["Which firms mention climate risk?"], examples) == 0
    assert wo.close_matches(["Which companies mention cyber attacks in their risk factors?"], examples) == 0


def test_a_quoted_phrase_inside_a_question_is_close(tmp_path):
    # PR #117 review, finding 4: example phrases that are not whole questions.
    (tmp_path / "a.md").write_text('for wordings such as "in both of its last two filings" and "a word"', encoding="utf-8")
    examples = wo.example_wordings([tmp_path / "a.md"])
    assert examples == ["in both of its last two filings"]
    assert wo.close_matches(["Did Pfizer talk about patents in both of its last two filings?"], examples) == 1
    assert wo.close_matches(["Did Pfizer talk about patents in each of its two latest reports?"], examples) == 0


def test_the_router_prompt_is_checked_once_it_exists(tmp_path):
    # PR #117 review, finding 4: R7 also compares with the router prompt.
    (tmp_path / "specs" / "004-ai-router").mkdir(parents=True)
    (tmp_path / "specs" / "004-ai-router" / "spec.md").write_text("x", encoding="utf-8")
    assert [p.name for p in wo.example_files(tmp_path)] == ["spec.md"]
    (tmp_path / "src" / "procrisk" / "agent").mkdir(parents=True)
    (tmp_path / "src" / "procrisk" / "agent" / "ai_router.py").write_text("x", encoding="utf-8")
    assert [p.name for p in wo.example_files(tmp_path)] == ["spec.md", "ai_router.py"]


def test_a_failing_run_prints_no_question_text(tmp_path):
    # PR #117 review, finding 1: pytest shows the arguments of a call inside a failing assert.
    import subprocess
    secret = "SECRETWORD"
    sealed = tmp_path / "q.jsonl"
    sealed.write_text(json.dumps({"question": f"Which firms mention tariffs {secret}?"}) + "\n", encoding="utf-8")
    env = {**os.environ, "M5_OVERLAP_QUESTIONS": str(sealed)}
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider",
                          str(Path(__file__)) + "::test_the_sealed_set_has_no_close_match"],
                         capture_output=True, text=True, env=env, cwd=ROOT)
    out = run.stdout + run.stderr
    assert run.returncode != 0 and "(fail)" in out
    assert secret not in out


def test_the_report_gives_counts_only():
    text = wo.report(["Which firms mention tariffs?", "Something else entirely, about pensions?"],
                     ["Which firms mention tariffs?"])
    assert text == "wording check: 1 of 2 questions close to an example (fail)"
    assert "tariffs" not in text


def test_the_sealed_set_has_no_close_match():
    path = os.environ.get("M5_OVERLAP_QUESTIONS")
    if not path:
        pytest.skip("M5_OVERLAP_QUESTIONS is not set (only the separate session sets it)")
    qs = [json.loads(l)["question"] for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    examples = wo.example_wordings(wo.example_files(ROOT))
    n = wo.close_matches(qs, examples)
    text = wo.report(qs, examples)
    print(text)
    # Assert on a plain number: a call inside the assert would make pytest print its arguments,
    # which are the sealed questions (PR #117 review, finding 1).
    assert n == 0, text
