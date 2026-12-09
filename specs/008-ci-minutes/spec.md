# Feature Specification: Skip GitHub checks on draft pull requests

**Feature Branch**: `ci/skip-draft-checks`

**Created**: 2026-12-07

**Status**: Draft

**Input**: The owner's yes on 7 Dec 2026 ("Yes, build it"), after the GitHub Actions usage of this private repository ran out on 6 Dec 2026.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Draft pull requests cost no minutes (Priority: P1)

The agent works on draft pull requests through its review loop: it pushes fixes and edits the pull request text several times. Today each push and each text edit starts paid GitHub jobs. The pre-commit hook already runs the tests and the scans of the staged changes before each commit, and the agent runs the remaining checks locally before marking a pull request ready. With this change, a draft pull request starts no GitHub job.

**Why this priority**: In 1.5 days, runs used about 440 minutes [tested, from the run records], 117 of them for the text check on every edit and 83 for the image build on every push. The month's included usage ran out on 6 Dec 2026.

**Independent Test**: Open a draft pull request, push a commit and edit its text. Every job of both workflows shows as skipped, and no billed minute is used.

**Acceptance Scenarios**:

1. **Given** a draft pull request, **When** a commit is pushed to it, **Then** no job of the checks workflow runs.
2. **Given** a draft pull request, **When** its text is edited, **Then** no job of the text workflow runs.
3. **Given** a draft pull request, **When** it is opened or reopened, **Then** no job of either workflow runs.

---

### User Story 2 - Marking a pull request ready runs every check once (Priority: P1)

When the agent marks a pull request ready after its review loop, every check runs: the tests and scans, the image build and the text check. Every later push or text edit on a ready pull request runs them again. So the final gate before the owner's merge stays as it is today.

**Why this priority**: Skipping checks on drafts must never weaken the gate the owner relies on.

**Independent Test**: Mark a draft pull request ready. The tests and scans, the image build and the text check all run and report.

**Acceptance Scenarios**:

1. **Given** a draft pull request, **When** it is marked ready, **Then** the tests and scans, the image build and the text check each run once.
2. **Given** a ready pull request, **When** a commit is pushed, **Then** the tests and scans and the image build run.
3. **Given** a ready pull request, **When** its text is edited, **Then** the text check runs.
4. **Given** a ready pull request whose text lacks its finished audit loop, **When** the text check runs, **Then** it fails, as today.

---

### User Story 3 - Main runs every job as today (Priority: P1)

A push to main runs every job as today: the tests and scans, the image build, and the image push when its gate allows. A manual run from main stays possible.

**Why this priority**: The release depends on the image push from main.

**Independent Test**: Merge a pull request. The tests and scans and the image build run, and the image push runs under its existing gate.

**Acceptance Scenarios**:

1. **Given** a merge to main, **When** the checks workflow runs, **Then** every job runs as before, and the image push keeps its existing gate.
2. **Given** main, **When** the owner starts the checks workflow by hand, **Then** every job runs as before.

---

### User Story 4 - The project's files describe the new triggers (Priority: P2)

AGENTS.md, the workflow comments and the docs say when GitHub runs checks. AGENTS.md says the agent reads the check results only after marking a pull request ready, because draft checks show as skipped.

**Why this priority**: The rule that the agent reads every run before "ready" must still work, and the files must not disagree.

**Independent Test**: Search the files for each description of when checks run. Each agrees with the new triggers.

**Acceptance Scenarios**:

1. **Given** AGENTS.md, **When** an agent reads the pull request rules, **Then** it learns that drafts run no GitHub job, that the checks run when a pull request is marked ready, and that it reads the results after that.

### Edge Cases

- A pull request opened as ready, not as a draft: every check runs at once, as today.
- A ready pull request turned back into a draft: later pushes and edits run nothing until it is marked ready again.
- A run of main that GitHub never started (for example when the usage limit blocked it on 6 Dec 2026) has no log. The scan of main's newest log then reads the newest run whose log exists, instead of failing on "log not found". Found when this feature's own pull request was first marked ready.
- A draft pull request cannot be merged ("Draft pull requests cannot be merged" [read 7 Dec 2026, GitHub Docs, "About pull requests"]). So every merge goes through "ready", and the checks always run once before the owner can merge.
- A text check that failed on a ready pull request and was fixed by a text edit: the newest run decides, as today (D94).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The checks workflow MUST run no job for a pull request event while the pull request is a draft.
- **FR-002**: The text workflow MUST run no job while the pull request is a draft.
- **FR-003**: Both workflows MUST run their jobs when a pull request is marked ready.
- **FR-004**: The checks workflow MUST run the tests and scans and the image build for every push to a ready pull request. The text workflow MUST run for every opening, edit, push and reopening of a ready pull request.
- **FR-005**: A push to main and a manual run MUST run every job as before. The image push's condition and the cloud role's trust MUST NOT change.
- **FR-006**: No check's content changes: no step is removed or weakened, and no new third-party action is added. Every action stays pinned to a full commit SHA.
- **FR-007**: Tests MUST parse both workflow files and fail if any of FR-001 to FR-006 no longer holds.
- **FR-009**: The scan of main's newest log MUST skip a run whose log cannot be read and scan the newest run whose log exists. If no run of the last 89 days has a log, it reports that and passes, as it does today when main has no run.
- **FR-008**: AGENTS.md and the workflow comments MUST describe when checks run, and that the agent reads the results only after marking a pull request ready.

### Key Entities

- **Pull request state**: draft or ready. It decides whether GitHub jobs run.
- **Workflow event**: an opening, edit, push, reopening or marking ready of a pull request, a push to main, or a manual run.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A draft pull request with any number of pushes and text edits uses 0 billed GitHub minutes.
- **SC-002**: A pull request that goes through a full review loop as a draft and is then marked ready and merged runs the tests and scans and the image build once at "ready" and once on main, and the text check once at "ready" (it runs only on pull requests).
- **SC-003**: No check that ran before this change is lost for ready pull requests or for main.
- **SC-004**: The tests fail on a workflow file that runs a job on a draft, or that skips a job on a ready pull request or on main.

## Earlier decisions this changes

- D116 (5 Dec 2026) recorded that the owner left out skipping the image build on some pull requests. This feature skips every job of a draft, the image build included, by the owner's decision of 7 Dec 2026 ("Yes, build it"). Every ready pull request and main still build the image.

## Assumptions

- GitHub reports the draft state of a pull request in the event of both workflows, and a job whose condition is false counts as skipped and uses no billed minute [inference, to check against GitHub's docs in the plan].
- The local guards stay as they are: the pre-commit hook runs the full tests, and the secret scan and gitleaks on the staged changes, before each commit. Before marking a pull request ready, the agent also runs the whole-history gitleaks scan, pip-audit, the lock-file check and the text checker locally (AGENTS.md). The scan of main's newest log and the arm64 image build have no local stand-in.
- No branch rule makes these checks required. The repository is private on GitHub Free, so GitHub enforces no ruleset (AGENTS.md).
