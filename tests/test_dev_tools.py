"""Development-only tools (M3 task T001).

The CloudFormation template linter, cfn-lint, is used by the template tests (T010). It is a
development tool only: it is pinned in requirements-dev.txt, not in the image's
requirements.txt, and CI installs both. Facts read on 26 Nov 2026: version 1.61.0, licence
MIT-0, Python 3.11 to 3.15, used from the command line (pypi.org/project/cfn-lint, GitHub
aws-cloudformation/cfn-lint).
"""
import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINTER_VERSION = "1.61.0"


def test_linter_is_pinned_in_the_dev_requirements_only():
    dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8").splitlines()
    assert f"cfn-lint=={LINTER_VERSION}" in dev
    assert "cfn-lint" not in (ROOT / "requirements.txt").read_text(encoding="utf-8")


def test_ci_installs_the_dev_requirements_in_the_tests_job():
    # Only the tests job's own lines count, so the install cannot sit in the wrong job (PR #41 review).
    workflow = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
    tests_job = workflow.split("\n  tests-and-scans:\n", 1)[1].split("\n  image-arm64:\n", 1)[0]
    # Since PR #60 the dev tools come from their hashed lock file (docs/DECISIONS.md, D34).
    assert "-r requirements-dev.lock" in tests_job


def test_readme_setup_installs_the_dev_requirements():
    # A fresh checkout that follows the README must pass the test below (PR #41 review).
    assert "-r requirements-dev.lock" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_linter_runs_from_this_python_environment():
    # sysconfig gives the scripts folder of this environment, also for a pip --user install.
    folders = {Path(sysconfig.get_path("scripts")), Path(sys.executable).parent}
    candidates = [f / name for f in folders for name in ("cfn-lint.exe", "cfn-lint")]
    exe = next((p for p in candidates if p.exists()), None)
    assert exe is not None, f"cfn-lint is not installed in {sorted(map(str, folders))}"
    out = subprocess.run([str(exe), "--version"], capture_output=True, text=True, timeout=120)
    assert LINTER_VERSION in out.stdout + out.stderr
