"""The secret filter gitleaks, as in voc-demo, with rules for this project (the owner, 5 Dec 2026).

It runs before every commit, on the whole history on GitHub, and on the newest log of `main`. Fake secrets are put
together here, so that this file holds none. Without gitleaks on the computer, the tests that need it are skipped.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / ".gitleaks.toml"
JOBS = yaml.safe_load((ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8"))["jobs"]
needs_gitleaks = pytest.mark.skipif(shutil.which("gitleaks") is None, reason="needs gitleaks")
NUMBER = "9876" + "54321098"


def finds(text: str) -> bool:
    run = subprocess.run(["gitleaks", "stdin", "--redact", "--no-banner", "--exit-code", "3", "-c", str(CONFIG)], input=text, text=True, capture_output=True)
    assert run.returncode in (0, 3), run.stderr      # 1 is an error, for example in the rule file
    assert NUMBER not in run.stdout + run.stderr      # the value stays hidden
    return run.returncode == 3


@needs_gitleaks
@pytest.mark.parametrize("text", [
    f"role-to-assume: arn:aws:iam::{NUMBER}:role/demo-PushRole", f"arn:aws:s3:ap-southeast-2:{NUMBER}:x",
    f"{NUMBER}.dkr.ecr.ap-southeast-2.amazonaws.com/demo", f"Account ID: {NUMBER}", f'"accountNumber": "{NUMBER}"',
    f'"Account": "{NUMBER}"', f"https://{NUMBER}.signin.aws.amazon.com/console", f"aws ecr describe-images --registry-id {NUMBER}",
    f"AWS_ACCOUNT={NUMBER}", f"Account ID: `{NUMBER}`", f"**Account ID:** {NUMBER}", "Account ID: " + "-".join((NUMBER[:4], NUMBER[4:8], NUMBER[8:])), '{\\"accountId\\": \\"' + NUMBER + '\\"}',
    "aws_access_key_id = AKI" + "AZ7QX2M4K5PL3T6VB", "token: gh" + "p_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"])
def test_a_secret_is_found(text):
    assert finds(text)


@needs_gitleaks
@pytest.mark.parametrize("text", [
    "arn:aws:iam::***:role/demo-PushRole", "arn:aws:iam::" + "123456789012" + ":user/x", "Revenues were 391035000000 in fiscal 2024.", "accounts receivable 391035000000",
    "accession 0000320193-24-000123", "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"])
def test_masked_or_invented_numbers_and_filing_figures_pass(text):
    assert not finds(text)


def test_every_commit_is_scanned_and_refused_without_gitleaks():
    hook = (ROOT / ".githooks" / "pre-commit").read_text(encoding="utf-8")
    scan = hook.index("gitleaks git --pre-commit --staged --redact")
    assert hook.index("command -v gitleaks") < scan < hook.index("--only-tests-staged")     # a commit with only tests is scanned too


def test_github_scans_the_whole_history_with_a_pinned_gitleaks():
    steps = JOBS["tests-and-scans"]["steps"]
    assert steps[0]["with"]["fetch-depth"] == 0
    run = "\n".join(s.get("run", "") for s in steps)
    assert "sha256sum -c -" in run and "gitleaks git --redact" in run and "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb" in run


def test_github_scans_the_newest_log_of_main():
    """The AWS account number was in 107 logs, which no scan of files can see."""
    job = JOBS["tests-and-scans"]
    assert job["permissions"] == {"contents": "read", "actions": "read"}
    # The only condition is the draft one (specs/008-ci-minutes): every ready pull request and main still scan.
    assert job["if"] == "github.event_name != 'pull_request' || !github.event.pull_request.draft"
    run = "\n".join(s.get("run", "") for s in job["steps"])
    assert "gh run view" in run and "--branch main" in run and 'select(.conclusion != "cancelled")' in run and "gitleaks stdin --redact" in run
    assert run.count("--redact --verbose") == 2 and "89 days ago" in run and '[ -n "$id" ] ||' in run      # GitHub keeps logs 90 days, and a new copy of the repository has none yet


def test_the_main_log_scan_skips_a_run_that_has_no_log():
    """specs/008-ci-minutes FR-009: a run GitHub never started (the usage limit blocked it on 6 Dec 2026) has no log, and
    "log not found" failed the scan. It now tries the next run, and scans the newest one whose log exists."""
    step = next(s for s in JOBS["tests-and-scans"]["steps"] if s.get("name") == "Scan the newest log of main")
    run = step["run"]
    assert "for candidate in $ids" in run
    assert 'if gh run view "$candidate" --log > "$RUNNER_TEMP/log.txt"' in run and "break" in run
    assert "main has no readable log of the last 89 days to scan" in run
    assert run.index("break") < run.index("./gitleaks stdin")      # the scan runs on the log that was found


def test_claude_is_refused_the_easy_ways_to_open_secret_files():
    deny = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
    for rule in ("Read(//**/.env)", "Read(~/.aws/**)", "Bash(* .env)", "PowerShell(* .env)", 'PowerShell(*.env"*)', "PowerShell(*.env'*)", "Bash(*.aws/*)", "PowerShell(*.aws\\\\*)"):
        assert rule in deny, rule
