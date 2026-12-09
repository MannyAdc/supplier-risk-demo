# Feature Specification: The review loop has no round limit

**Feature Branch**: `fix/no-round-limit`

**Created**: 2026-12-08

**Status**: Draft

**Input**: The owner's words in chat, 8 Dec 2026, about 04:30: "continue the loops even after 5 times. do your job thoroughly."

## Background

AGENTS.md says every pull request gets a review loop "until two reviews in a row find no mistake, at most 5 rounds. What is left then goes to the owner." `scripts/check_pr_body.py --ready` follows it: a ready pull request passes when its last two audits found no mistake in the final version, or when it lists 5 audits and a line "- Left for the owner: ...". All five pull requests of the bug hunt (#228 to #232) ended through that second way, and each left its last fix unread by a fresh reviewer. The owner has now removed the limit.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A pull request is ready only after two clean reviews in a row (Priority: P1)

An agent runs the review loop on a pull request. It keeps going after round 5 until two fresh reviews in a row find no mistake in the final version. The check refuses "ready" before that, whatever the number of rounds.

**Why this priority**: it is the owner's rule, and the check is what keeps it from slipping.

**Independent Test**: a pull request text with 5 audits that never had two clean ones in a row, plus a "Left for the owner" line, fails `check_pr_body.py --ready`. The same text with two more clean audits of the final version passes.

**Acceptance Scenarios**:

1. **Given** 5 or more audits without two clean ones in a row at the end, and a "Left for the owner" line, **When** the check runs with `--ready`, **Then** it fails and says that the last two audits must find 0 mistakes in the final version.
2. **Given** any number of audits whose last two found 0 mistakes in the final version, **When** the check runs with `--ready`, **Then** it passes, with or without a "Left for the owner" line.

### User Story 2 - Every file states the same rule (Priority: P1)

AGENTS.md, the pull request template and the checker's docstring and help say the loop runs until two clean reviews in a row, with no round limit. The review loop item in AGENTS.md quotes the owner's words with the date, and AGENTS.md "The check" and the checker's docstring give the date.

**Why this priority**: the project's files must never disagree (AGENTS.md, "A documentation fix").

**Independent Test**: `git grep` finds no current-rule sentence with a 5-round limit. Old records (docs/DECISIONS.md, BUILD_LOG.md, the finished M8 key check in `specs/007-search-tuning/` and `scripts/m8_keys.py`, the frozen designs `specs/007-search-tuning/stoplist.md` and `stoplist_reports.md`, and finished task lines such as T009 in `specs/010-quote-label-page-header/tasks.md`) stay as written, because they describe what happened then.

## Requirements *(mandatory)*

- **FR-001**: `check_pr_body.py --ready` passes the audit section only when the last two audits found 0 mistakes and each names a commit after which only merges follow (as today). The 5-audit exit with "Left for the owner" is removed.
- **FR-002**: A "- Left for the owner: ..." line stays an allowed line in the section, for a point the owner must decide, but it no longer ends the loop.
- **FR-003**: AGENTS.md (the review loop item and "The check"), `.github/pull_request_template.md` and the checker's docstring and help state the rule without a round limit. The review loop item in AGENTS.md quotes the owner's words with the date. AGENTS.md "The check" and the docstring give the date. A short entry in docs/DECISIONS.md records the decision.
- **FR-004**: The tests that read AGENTS.md for the loop rule (`tests/test_m8_set_rules.py`, `tests/test_check_pr_body.py`) check the new wording.
- **FR-005**: New behaviour gets a failing test first, in a commit with test files only.

## Success Criteria *(mandatory)*

- **SC-001**: The test of acceptance scenario 1 fails on main and passes after the change.
- **SC-002**: The full test suite passes.

## Edge Cases

- A loop that never reaches two clean reviews never becomes ready. The agent reports to the owner and keeps fixing. That is the owner's choice.
- The pull requests merged before this change keep their "Left for the owner" lines. Their unread fixes get a continued review on main, and what it finds is fixed in separate pull requests (the first is PR #234).

## Assumptions

- No paid call and no AWS change. The change follows the owner's words of 8 Dec 2026 (Input). Claude's rough guess, not checked: about 1 hour with the loop, and 1.2 hours by the task lines. That the bug hunt's time covers it is Claude's reading, left for the owner to confirm, as for PR #232.
