# Implementation Plan: Skip GitHub checks on draft pull requests

**Branch**: `ci/skip-draft-checks` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/008-ci-minutes/spec.md`

## Summary

The tests job, the image build and the text check get the condition "not a draft pull request". The image push stays as it is: it runs only on main, so it is skipped on every pull request anyway. The checks workflow also runs on `ready_for_review`. So drafts start no job, marking a pull request ready runs every check once, and main runs as today. Tests pin the conditions. AGENTS.md and the workflow comments say when checks run.

## Technical Context

**Language/Version**: GitHub Actions workflow files (YAML). Tests in Python 3.13.

**Primary Dependencies**: none new. The existing pinned actions stay as they are.

**Storage**: N/A

**Testing**: pytest, in `tests/test_ci_workflow.py`, which already parses `checks.yml` with PyYAML.

**Target Platform**: GitHub-hosted runners (ubuntu-latest, ubuntu-24.04-arm).

**Project Type**: CI configuration of the existing repository.

**Performance Goals**: 0 billed minutes for a draft pull request (SC-001).

**Constraints**: no step is removed or weakened, no new action, every action stays pinned to a SHA, and the image push's gate and the cloud role's trust do not change.

**Scale/Scope**: two workflow files, one test file, the text in AGENTS.md and the workflow comments.

## Constitution Check

- **I. Evidence-backed answers**: no product behaviour changes. Pass.
- **II. Measured escalation**: no retrieval level changes. Pass.
- **III. Test-first, reviewed changes**: the tests come first, in a red commit, then the change, then the review loop. Pass.
- **IV. Cost and account safety**: the change lowers cost. It touches no AWS resource and no secret, and keeps the image push's gate. Pass.
- **V. Sources and honest records**: GitHub's docs were read (research.md, with dates). One point is an inference, checked after the change. Pass.

Post-design: no change. All five pass.

## Project Structure

### Documentation (this feature)

```text
specs/008-ci-minutes/
├── spec.md
├── plan.md
├── research.md
├── quickstart.md
├── checklists/requirements.md
└── tasks.md
```

No data model or contracts: the only "interface" is the set of workflow events, described in spec.md and research.md.

### Source Code (repository root)

```text
.github/workflows/checks.yml     # the condition on tests-and-scans and image-arm64, and ready_for_review
.github/workflows/pr-text.yml    # the condition on pr-text
tests/test_ci_workflow.py        # the tests that pin both
AGENTS.md                        # when checks run, and when the agent reads them
```

**Structure Decision**: the existing files only.

## Complexity Tracking

None.
