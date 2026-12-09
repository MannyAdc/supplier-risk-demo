"""The test-set folder in git (M2, T000; after the unseal, T023 and D32).

While the seal says "unsealed": false, the whole folder is git-ignored and nothing in it is
tracked. After the unseal, only the question file may be tracked (tasks.md T023 commits it).
The separate session's build script stays ignored either way.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = "eval/sealed/questions_test.jsonl"


def unsealed() -> bool:
    return json.loads((ROOT / "eval" / "test_set_seal.json").read_text(encoding="utf-8"))["unsealed"]


def ignored(path: str) -> bool:
    return subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0


@pytest.mark.skipif(shutil.which("git") is None, reason="no git")
def test_build_script_stays_ignored():
    assert ignored("eval/sealed/build_test_questions.py")


@pytest.mark.skipif(shutil.which("git") is None, reason="no git")
def test_question_file_is_ignored_only_while_sealed():
    assert ignored(QUESTIONS) is not unsealed()


@pytest.mark.skipif(shutil.which("git") is None, reason="no git")
def test_only_the_question_file_may_be_tracked():
    # `git add -f` gets past an ignore rule. This catches it, locally (pre-commit) and in CI.
    tracked = subprocess.run(["git", "ls-files", "eval/sealed"], cwd=ROOT, capture_output=True,
                             text=True, check=True).stdout.split()
    allowed = [QUESTIONS] if unsealed() else []
    assert set(tracked) <= set(allowed), f"tracked files in eval/sealed: {tracked}"
