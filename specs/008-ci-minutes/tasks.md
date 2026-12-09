# Tasks: Skip GitHub checks on draft pull requests

**Input**: `specs/008-ci-minutes/` (spec.md, plan.md, research.md, quickstart.md)

**Tests**: requested (spec FR-007, AGENTS.md "Red, then green"). They come first, in a commit with test files only.

**Estimate**: about 1.25 hours for Phases 1 to 7, plus the review loop (Claude's rough guess, not checked). Phases 1 to 7 add 1.3 hours by their task lines and Phase 8 (found at "ready", 7 Dec 2026) 0.25 hours, so the task lines add up to 1.55 hours (rough guesses, not checked).

## Phase 1: Setup

- [x] T001 Spec, plan, research and quickstart in `specs/008-ci-minutes/` (Spec Kit) - 0.25 h

## Phase 2: Foundational (the failing tests)

- [x] T002 Write the failing tests in `tests/test_ci_workflow.py` and commit them alone (red): the exact condition `github.event_name != 'pull_request' || !github.event.pull_request.draft` on `tests-and-scans` and `image-arm64`; the checks workflow's pull request types `opened, synchronize, reopened, ready_for_review`; the condition `'!github.event.pull_request.draft'` on the `pr-text` job (its workflow runs only on pull request events); the text workflow's types unchanged (`opened, edited, synchronize, reopened, ready_for_review`); `push-image` unchanged; `workflow_dispatch` kept; no step removed. Replace `test_the_build_runs_on_every_pull_request`, whose rule changes on purpose (spec US2) - 0.25 h

## Phase 3: User Story 1 - Draft pull requests cost no minutes (P1)

**Goal**: a draft starts no job. **Independent test**: T002's tests pass, and the draft pull request of this change shows every check as skipped.

- [x] T003 [US1] Add the condition to `tests-and-scans` and `image-arm64` in `.github/workflows/checks.yml` - 0.1 h
- [x] T004 [US1] Add the condition to `pr-text` in `.github/workflows/pr-text.yml` - 0.05 h

## Phase 4: User Story 2 - Marking ready runs every check once (P1)

**Goal**: "ready" runs everything, and later pushes and edits on a ready pull request run it again. **Independent test**: marking this change's pull request ready runs all three checks.

- [x] T005 [US2] Add `types: [opened, synchronize, reopened, ready_for_review]` to the `pull_request` trigger in `.github/workflows/checks.yml` - 0.05 h

## Phase 5: User Story 3 - Main runs every job as today (P1)

**Goal**: no change on main. **Independent test**: T002's tests that pin `push-image` and `workflow_dispatch` still pass.

- [x] T006 [US3] Check that `push-image` and its `needs` and `if` are untouched in `.github/workflows/checks.yml` (no edit expected) - 0.05 h

## Phase 6: User Story 4 - The files describe the new triggers (P2)

- [x] T007 [US4] Update the comments at the top of `.github/workflows/checks.yml` and `.github/workflows/pr-text.yml` - 0.1 h
- [x] T008 [US4] Update AGENTS.md ("Branches, commits and pull requests" and "What a pull request must be"): drafts run no GitHub job, the checks run when a pull request is marked ready, and the agent reads `statusCheckRollup` after marking ready. Find every other file that describes when checks run (`git grep`) and fix it in the same pull request - 0.15 h

## Phase 7: Polish

- [x] T009 Run `speckit-analyze` before the build, and `speckit-converge` after it - 0.1 h
- [x] T010 Full local tests, the review loop on the draft pull request, then mark it ready, wait until every run has finished, and read every check with `gh pr view N --json statusCheckRollup`. Check that the draft's jobs showed "skipped", and leave the billing check to the owner's budget page (quickstart steps 2 to 4) - 0.2 h (done: merged as PR #219 on 7 Dec 2026)

## Phase 8: Found at "ready"

- [x] T011 FR-009: a failing test in `tests/test_secret_filter.py`, then the scan of main's newest log in `.github/workflows/checks.yml` skips a run with no readable log and scans the newest one that has a log (the run GitHub blocked on 6 Dec 2026 has none) - 0.25 h

## Dependencies

T001 → T002 → T003, T004, T005 (one file each, T003 and T005 share `checks.yml`, so in order) → T006 → T007, T008 → T009 → T010. All stories are small enough to land in one pull request.

## Parallel opportunities

T004 (`pr-text.yml`) can be done beside T003 and T005 (`checks.yml`). T007 and T008 touch different files.

## Implementation strategy

One pull request with every story, because each is a line or two and they share the tests.
