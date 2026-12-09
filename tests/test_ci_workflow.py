"""The CI workflow (M3 task T009, security review 1 finding 8).

- Every action is pinned to a full-length commit SHA, with its release in a comment. GitHub's
  "Secure use reference" says: "Pin actions to a full-length commit SHA" [read, 26 Nov 2026].
- Every ready pull request and main build the API image for linux/arm64 (the t4g.small is arm64), build
  only, on GitHub's native arm64 runner `ubuntu-24.04-arm`. That runner is listed for private
  repositories and draws from the account's included Actions usage [read: GitHub-hosted runners
  reference and Actions billing page, 26 Nov 2026]. The image gets the commit as GIT_COMMIT.
"""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8")
FLOW = yaml.safe_load(TEXT)
JOBS = FLOW["jobs"]


def triggers():
    return FLOW.get("on", FLOW.get(True))   # PyYAML reads the key `on` as True


def all_steps():
    return [step for job in JOBS.values() for step in job.get("steps", [])]


def test_every_action_is_pinned_to_a_full_commit_sha_with_its_release():
    uses_lines = [line.strip() for line in TEXT.splitlines() if line.strip().startswith(("- uses:", "uses:"))]
    assert uses_lines
    for line in uses_lines:
        assert re.search(r"@[0-9a-f]{40}\s+#\s*v\d+\.\d+\.\d+$", line), line


def test_every_buildx_setup_pins_the_buildkit_image_by_digest():
    # Security review 2, finding 8: setup-buildx pulls BuildKit for the docker-container driver
    # ("by default, moby/buildkit" [read: Docker docs, docker-container driver]). The image is
    # pinned by digest, read with `docker buildx imagetools inspect` on 27 Nov 2026 [tested].
    setups = [s for s in all_steps() if "docker/setup-buildx-action@" in s.get("uses", "")]
    assert len(setups) == 2
    for step in setups:
        assert step["with"]["driver-opts"].strip() == (
            "image=moby/buildkit:buildx-stable-1@sha256:"
            "baf6138eb8c37644800c7c913fba051e840ebb9ba13eaf92d92ef9a1712d0b4c")


def test_the_dockerfile_uses_the_built_in_parser_not_a_moving_tag():
    # Security review 2, finding 8: `# syntax=docker/dockerfile:1` pulls "the latest stable
    # version" at every build [read: Dockerfile reference], and no page shows a digest for it.
    # Without the line, BuildKit's built-in parser is used. `docker buildx build --check` passed
    # on the Dockerfile without the line, with its secret mount and COPY --chmod [tested].
    # The full build in CI (run 45931514493, BuildKit v0.35.1) built all 12 steps [tested].
    # PR #75 review: the directive is case-insensitive and allows spaces, so a regex.
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert not re.search(r"(?im)^#\s*syntax\s*=", dockerfile)
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    assert "## D43." in decisions and "BuildKit v0.35.1" in decisions[decisions.index("## D43."):]


def test_the_buildkit_digest_names_its_release_and_how_to_update_it():
    # PR #75 review: nothing warns when the digest ages, so the comment says what it is.
    assert "BuildKit v0.35.1" in TEXT and "Update the digest on purpose" in TEXT


# This test reads .claude/settings.json, not the workflow: the local guard that matches the
# GitHub commands the workflow rules forbid (AGENTS.md, "Branches, commits and pull requests").
def test_the_local_guard_also_refuses_graphql_calls():
    # Security review 2, finding 1: `gh api*/merge*` does not match a GraphQL mergePullRequest
    # call. PR #75 review: `gh api graphql*` missed flags or a path before the endpoint, so the
    # rule matches "graphql" anywhere after `gh api`.
    settings = (ROOT / ".claude" / "settings.json").read_text(encoding="utf-8")
    assert '"Bash(gh api*graphql*)"' in settings and '"PowerShell(gh api*graphql*)"' in settings
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "GraphQL" in agents


def test_every_job_has_a_time_limit_and_only_reads_contents():
    assert FLOW["permissions"] == {"contents": "read"}
    for name, job in JOBS.items():
        assert "timeout-minutes" in job, name
        if name in ("push-image", "tests-and-scans"):
            continue   # the one job that may ask for an OIDC token (tested below), and the one that also reads logs (test_secret_filter.py)
        # A job without its own `permissions` key inherits the read-only workflow setting above.
        assert job.get("permissions", {"contents": "read"}) == {"contents": "read"}, name


def test_no_checkout_keeps_the_token_on_the_runner():
    # PR #58 review: actions/checkout stores the token in .git/config unless told not to.
    checkouts = [s for s in all_steps() if "actions/checkout@" in s.get("uses", "")]
    assert checkouts
    for step in checkouts:
        assert step.get("with", {}).get("persist-credentials") is False, step


def test_pull_requests_build_the_arm64_image_without_pushing():
    assert "pull_request" in triggers()
    job = JOBS["image-arm64"]
    assert job["runs-on"] == "ubuntu-24.04-arm"
    build = next(s for s in job["steps"] if "docker/build-push-action@" in s.get("uses", ""))
    w = build["with"]
    assert w["platforms"] == "linux/arm64"
    assert w["push"] is False
    # The pull request's own head commit, not GitHub's temporary merge commit (PR #58 review).
    # On a push to main there is no pull request, so github.sha is used.
    assert "GIT_COMMIT=${{ github.event.pull_request.head.sha || github.sha }}" in str(w["build-args"])
    assert any("docker/setup-buildx-action@" in s.get("uses", "") for s in job["steps"])


NOT_DRAFT = "github.event_name != 'pull_request' || !github.event.pull_request.draft"
PR_TEXT = yaml.safe_load((ROOT / ".github" / "workflows" / "pr-text.yml").read_text(encoding="utf-8"))


def test_the_build_runs_on_every_ready_pull_request_and_on_main():
    """specs/008-ci-minutes: a draft runs no job (US1), every ready pull request and main still build the image (US2,
    US3). The condition reads only the draft flag, so a pull request turned back into a draft also runs nothing."""
    job = JOBS["image-arm64"]
    assert job["if"] == NOT_DRAFT
    assert all("if" not in s for s in job["steps"])


def test_draft_pull_requests_run_no_job_of_the_checks_workflow():
    assert JOBS["tests-and-scans"]["if"] == NOT_DRAFT and JOBS["image-arm64"]["if"] == NOT_DRAFT


def test_marking_a_pull_request_ready_runs_the_checks():
    """By default a pull_request workflow runs only on opened, synchronize and reopened [read 7 Dec 2026, GitHub Docs,
    "Events that trigger workflows"], so "ready" must be listed (spec FR-003)."""
    assert triggers()["pull_request"]["types"] == ["opened", "synchronize", "reopened", "ready_for_review"]
    assert {"push", "workflow_dispatch"} <= set(triggers())


def test_draft_pull_requests_run_no_text_check_and_ready_ones_run_it_on_every_change():
    on = PR_TEXT.get("on", PR_TEXT.get(True))
    assert on["pull_request"]["types"] == ["opened", "edited", "synchronize", "reopened", "ready_for_review"]
    job = PR_TEXT["jobs"]["pr-text"]
    assert job["if"] == "!github.event.pull_request.draft"
    assert [s.get("run") for s in job["steps"] if s.get("run")] == ["python scripts/check_pr_body.py --git"]


def test_skipping_drafts_removes_no_step():
    """Spec FR-006: a check is only skipped on drafts, never weakened."""
    names = [s.get("name") or s.get("run") or s.get("uses") for s in JOBS["tests-and-scans"]["steps"]]
    for needed in ("python -m pytest -q", "python scripts/check_secrets.py --all", "Scan the whole history",
                   "Scan the newest log of main", "Check that the lock files match their requirements"):
        assert needed in names, needed


def test_the_build_uploads_no_build_record():
    # The record holds the pull request text. DOCKER_BUILD_RECORD_UPLOAD [read: build-push-action
    # README at v7.4.0, line 278].
    build = next(s for s in JOBS["image-arm64"]["steps"] if "docker/build-push-action@" in s.get("uses", ""))
    assert str(build.get("env", {}).get("DOCKER_BUILD_RECORD_UPLOAD")).lower() == "false"


def test_the_build_gets_no_secret_token_or_aws_access():
    job = str(JOBS["image-arm64"])
    for word in ("secrets", "github.token", "GITHUB_TOKEN", "github-token", "aws-actions", "id-token"):
        assert word not in job, word


# The push job (T009 second part)

PUSH = JOBS.get("push-image", {})
ROLE = "${{ secrets.AWS_PUSH_ROLE_ARN }}"   # it holds the AWS account number, and GitHub hides a secret in the logs, not a variable


def push_step(action):
    return next(s for s in PUSH["steps"] if action in s.get("uses", ""))


def test_the_owner_can_run_the_first_push_by_hand():
    assert "workflow_dispatch" in triggers()


def test_the_push_job_runs_only_on_main_after_the_checks_and_only_once_the_repository_is_set():
    # No image with a known security hole is pushed: the push also waits for the audit.
    assert set(PUSH["needs"]) == {"tests-and-scans", "image-arm64"}
    # The exact condition, so an added "|| true" would fail this test (PR #59 review).
    assert PUSH["if"] == ("github.event_name != 'pull_request' && github.ref == 'refs/heads/main' && "
                          "vars.ECR_REPOSITORY != ''")
    assert PUSH["concurrency"]["group"] == "push-image"


def test_no_trigger_runs_with_the_base_repository_s_rights_and_the_manual_run_takes_no_input():
    assert "pull_request_target" not in triggers() and "workflow_run" not in triggers()
    assert triggers()["workflow_dispatch"] is None


def test_only_the_push_job_may_ask_for_an_oidc_token():
    assert PUSH["permissions"] == {"contents": "read", "id-token": "write"}
    for name, job in JOBS.items():
        if name != "push-image":
            assert "id-token" not in str(job), name


def test_the_push_job_logs_in_with_oidc_and_no_access_key():
    login = push_step("aws-actions/configure-aws-credentials@")
    assert login["with"]["role-to-assume"] == ROLE
    assert login["with"]["aws-region"] == "ap-southeast-2"
    assert not any(k in login["with"] for k in ("aws-access-key-id", "aws-secret-access-key", "aws-session-token"))
    assert re.findall(r"\$\{\{[^}]*secrets\.(\w+)", TEXT) == ["AWS_PUSH_ROLE_ARN"]   # an address, no key
    # The run in the AWS audit log, and no account number in the logs (PR #59 review).
    assert login["with"]["role-session-name"] == "push-image-${{ github.run_id }}"
    assert str(login["with"]["mask-aws-account-id"]).lower() == "true"


def test_the_pushed_image_has_no_provenance_attestation():
    # Without it, build-push-action adds provenance mode=min on a private repository and mode=max
    # on a public one [read: build-push-action src/context.ts at v7.4.0, by the PR #59 reviewer].
    assert push_step("docker/build-push-action@")["with"]["provenance"] is False


def test_the_header_no_longer_says_there_are_no_aws_calls():
    assert "No AWS or SEC calls" not in TEXT.split("jobs:")[0]


def test_the_push_job_pushes_the_arm64_image_tagged_with_the_full_commit():
    build = push_step("docker/build-push-action@")
    w = build["with"]
    assert w["push"] is True and w["platforms"] == "linux/arm64"
    assert w["tags"] == "${{ steps.ecr.outputs.registry }}/${{ vars.ECR_REPOSITORY }}:${{ github.sha }}"
    assert "GIT_COMMIT=${{ github.sha }}" in str(w["build-args"])
    assert str(build.get("env", {}).get("DOCKER_BUILD_RECORD_UPLOAD")).lower() == "false"
    ecr = push_step("aws-actions/amazon-ecr-login@")
    assert ecr["id"] == "ecr" and str(ecr.get("with", {}).get("mask-password", "true")).lower() == "true"


# Known security holes in the locked packages (T009 last part, security review 1 finding 8)

AUDIT_COMMAND = ("pip-audit --strict --require-hashes --disable-pip --progress-spinner off "
                 "-r requirements.lock -r requirements-dev.lock")


def test_every_pull_request_audits_both_lock_files():
    # --disable-pip audits the exact hashed pins without installing them; --strict fails if a
    # package cannot be checked [read: pip-audit --help, 2.10.1]. A known hole fails the job.
    job = JOBS["tests-and-scans"]
    assert job["runs-on"] == "ubuntu-latest" and job["timeout-minutes"] <= 20
    # The job audits this pull request's own lock files, so it must check out the code first
    # (PR #61 review), with Python 3.13 like the image.
    uses = [s.get("uses", "") for s in job["steps"]]
    assert uses[0].startswith("actions/checkout@")
    setup = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/setup-python@"))
    assert setup["with"]["python-version"] == "3.13"
    runs = [s.get("run", "") for s in job["steps"]]
    assert "python -m pip install --require-hashes -r requirements-dev.lock" in runs
    assert AUDIT_COMMAND in runs
    # The only condition is the draft one (specs/008-ci-minutes): every ready pull request and main still audit.
    assert job["if"] == NOT_DRAFT and "continue-on-error" not in job


def test_one_job_runs_the_tests_the_scans_and_the_audit():
    """The owner, 5 Dec 2026: only 10 percent of the month's 2,000 minutes was left, and GitHub very likely
    rounds each job up to a whole minute (D116). One job does the work of three. Each check runs even after an earlier one
    failed, so a run still reports every problem at once."""
    assert not {"tests", "secret-scan", "audit"} & set(JOBS)
    job = JOBS["tests-and-scans"]
    assert job["timeout-minutes"] == 20
    steps = job["steps"]
    checks = [s for s in steps if "run" in s and "pip install" not in s["run"]]
    runs = "\n".join(s["run"] for s in checks)
    for part in ("python -m pytest -q", "check_secrets.py --all", "gitleaks git --redact", "gitleaks stdin --redact", "pip-audit --strict", "git diff --exit-code requirements.lock"):
        assert part in runs, part
    assert len(checks) == 6 and all(s.get("if") == "${{ !cancelled() }}" for s in checks)
    names = [s["run"] for s in checks]
    assert "python -m pytest -q" in names[0] and "git diff --exit-code" in names[-1]   # the tests before the scan's download, the lock check, which rewrites the locks, last


def test_pip_audit_is_a_pinned_dev_tool():
    dev = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    lock = (ROOT / "requirements-dev.lock").read_text(encoding="utf-8")
    assert re.search(r"^pip-audit==2\.10\.1$", dev, flags=re.M)
    assert re.search(r"^pip-audit==2\.10\.1 ", lock, flags=re.M)


def test_what_the_audit_does_not_cover_is_written_down():
    # PR #61 review. pip-audit drops a lock line whose platform marker is false on the runner
    # [read: pip-audit requirement.py line 319, by the reviewer], so the Windows-only pins are
    # never audited. There is no scheduled run, and only Python packages are checked.
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    entry = decisions[decisions.index("## D34."):]
    end = entry.find("\n## ", 1)   # D34 only, not a later entry
    entry = entry if end == -1 else entry[:end]
    for needle in ("pip-audit --strict", "--ignore-vuln", "colorama", "tzdata", "httpx2-jsfetch",
                   "schedule", "base image"):
        assert needle in entry, needle
    limits = (ROOT / "docs" / "LIMITS.md").read_text(encoding="utf-8")   # moved from the README (M4 task 9)
    for needle in ("pip-audit", "Windows-only", "schedule", "base image"):
        assert needle in limits, needle
    audit_comment = TEXT[TEXT.index("# Known security holes"):TEXT.index("run: pip-audit")]
    assert "Windows-only" in audit_comment
