# Research: Skip GitHub checks on draft pull requests

## R1. Is the draft state available to a workflow?

- **Decision**: use `github.event.pull_request.draft` in a job-level `if`.
- **Rationale**: this repository already uses it. `.github/workflows/pr-text.yml` passes `github.event.pull_request.draft` to `scripts/check_pr_body.py` as `PR_DRAFT`, and the check has treated drafts and ready pull requests differently on every pull request since commit 8bf13a2 (4 Dec 2026, "Fail a ready pull request whose audit loop is not finished") [tested]. GitHub's webhook page was too long to read the `pull_request` fields verbatim [read 7 Dec 2026, partly].
- **Alternatives considered**: `paths` or `branches` filters (they cannot see the draft state), and a separate "draft guard" job that the others `needs` (more jobs, each rounded up to a minute if it runs).

## R2. Which events start the workflows?

- **Decision**: list the activity types explicitly: `opened, synchronize, reopened, ready_for_review` for the checks workflow, and keep `opened, edited, synchronize, reopened, ready_for_review` for the text workflow.
- **Rationale**: "By default, a workflow only runs when a `pull_request` event's activity type is `opened`, `synchronize`, or `reopened`" [read 7 Dec 2026, GitHub Docs, "Events that trigger workflows"]. So the checks workflow does not run on "ready" today. It must list `ready_for_review` to run when a draft is marked ready. `ready_for_review` is one of the listed activity types (same page).
- **Alternatives considered**: keep the defaults and rely on a later push after "ready" (the gate would then depend on an extra push).

## R3. Does a skipped job cost minutes?

- **Decision**: a job whose `if` is false is skipped and gets no runner.
- **Rationale**: jobs skipped by their condition show as "skipped" in the pull request's checks: `push-image` does so on every pull request today [tested, `gh pr view --json statusCheckRollup`]. GitHub bills "the total processing time used by each runner type" [read 7 Dec 2026, GitHub Docs, "GitHub Actions billing"]. A skipped job uses no runner, so it should use no billed minute [inference]. The run records cannot show it: a skipped job's start and end times lie within seconds of each other, sometimes in the wrong order. The quickstart checks it on the owner's Actions budget page instead.
- **Alternatives considered**: none. This is how GitHub runs conditions.

## R4. The image push depends on two jobs

- **Decision**: leave `push-image` as it is.
- **Rationale**: it `needs` the tests and the image build, and runs only on main. On main neither is skipped, because the new condition is true for every event that is not a pull request. So its gate does not change (FR-005).
