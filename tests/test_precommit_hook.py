"""The pre-commit hook runs the tests without any of git's variables.

Git exports "Environment variables, such as `GIT_DIR`, `GIT_WORK_TREE`, etc." to hooks, and a hook
that runs git elsewhere "should clear these environment variables" [read: githooks manual, git
2.54.0, 28 Nov 2026]. From a linked worktree they are absolute paths [inference from the damage
below]. A test that runs git in a temporary folder then reaches the real repository. On 28 Nov
2026 that set core.bare, user.name and user.email in the real .git/config and made a stray commit
on a local branch (BUILD_LOG.md). The hook must clear every GIT_ variable before pytest, and the
scan before it must still see them.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOK_PATH = Path(__file__).resolve().parent.parent / ".githooks" / "pre-commit"
HOOK = HOOK_PATH.read_text(encoding="utf-8")

# A stand-in for the venv's Python. It records the environment of each call, so the test can see
# what the scan and pytest each received. "--only-tests-staged" answers "no" (not a red commit).
STUB = """#!/bin/sh
case "$*" in
  *--staged*) env > "$RECORD.scan" ;;
  *--only-tests-staged*) exit 1 ;;
  *"-m pytest"*) env > "$RECORD.pytest" ;;
esac
exit 0
"""


def _names(path):
    return {line.split("=", 1)[0] for line in path.read_text(encoding="utf-8").splitlines()
            if "=" in line}


@pytest.mark.skipif(shutil.which("sh") is None or shutil.which("git") is None,
                    reason="needs sh and git")
def test_the_hook_runs_pytest_with_no_git_variable_and_the_scan_with_them(tmp_path):
    clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True, env=clean)
    stub = repo / ".venv" / "bin" / "python"
    stub.parent.mkdir(parents=True)
    stub.write_bytes(STUB.encode("utf-8"))
    stub.chmod(0o755)
    record = tmp_path / "env"
    gitleaks = tmp_path / "bin" / "gitleaks"          # a stand-in, so the test needs no gitleaks
    gitleaks.parent.mkdir()
    gitleaks.write_bytes(b"#!/bin/sh\nexit ${GITLEAKS_RESULT:-0}\n")
    gitleaks.chmod(0o755)
    clean["PATH"] = str(gitleaks.parent) + os.pathsep + clean["PATH"]
    env = dict(clean, RECORD=str(record), GIT_DIR=str(repo / ".git"),
               GIT_INDEX_FILE=str(repo / ".git" / "index"), GIT_CONFIG_PARAMETERS="'x.y=1'")
    run = subprocess.run(["sh", str(HOOK_PATH)], cwd=repo, env=env, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    scan, tests = _names(Path(f"{record}.scan")), _names(Path(f"{record}.pytest"))
    assert {"GIT_DIR", "GIT_INDEX_FILE"} <= scan            # the scan reads the index git chose
    leaked = {n for n in tests if n.startswith("GIT_")}
    assert tests and not leaked, leaked
    refused = subprocess.run(["sh", str(HOOK_PATH)], cwd=repo, env=dict(env, GITLEAKS_RESULT="1"), capture_output=True, text=True)
    assert refused.returncode == 1 and "gitleaks" in refused.stderr


def test_the_hook_says_why_it_changes_folder():
    # PR #82 review, finding 8: the `cd` before pytest carries its reason.
    lines = HOOK.splitlines()
    cd = next(i for i, l in enumerate(lines) if l.startswith('cd "$top"'))
    assert lines[cd - 1].startswith("#"), lines[cd - 1]


def test_every_test_runs_without_git_variables():
    # PR #82 review, finding 2: one rule for every test, cs._git included.
    conftest = (Path(__file__).resolve().parent / "conftest.py")
    assert conftest.exists(), "no tests/conftest.py"
    text = conftest.read_text(encoding="utf-8")
    assert "autouse=True" in text and 'startswith("GIT_")' in text and "delenv" in text
