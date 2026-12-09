# Implementation Plan: Make the M7 judge Level 4's default

**Branch**: `feat/m7-judge-default` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/009-m7-judge-default/spec.md`

## Summary

M7 passed (D125, D127), so its rules make the M7 judge Level 4's default. The default "m6" becomes "m7" in three places of the code. "m6" stays selectable. The two tools behind recorded results already name their judge, and tests now hold that. The freeze records get one step per edited file. The README, the evaluation page, a new D128 and the status page say which judge runs, with M7's figures and limits. No paid call, no run, no AWS change.

## Technical Context

**Language/Version**: Python 3.13 (`.venv`)

**Primary Dependencies**: none new

**Storage**: none touched (the database is not read by the new tests)

**Testing**: pytest, `.venv\Scripts\python.exe -m pytest -q`

**Target Platform**: the question page on the live demo (after the owner's release), and the evaluation scripts on this computer

**Project Type**: library with scripts (`src/procrisk/`, `scripts/`)

**Performance Goals**: none. The M7 judge adds about 50 tokens to each judge prompt (D93). Its cost per question was measured in D125 and D127: the most one question cost with the M7 judge was USD 0.1275 on the new set and USD 0.1043 on the older questions, against SC-C's limit of USD 0.25.

**Constraints**: no change to the judge note, the quote checks, any prompt or any cost limit (FR-007). Frozen files change only through recorded steps (FR-008).

**Scale/Scope**: 3 source files, 1 script's docstring, 2 freeze chains per edited frozen file, about 5 tests, 5 documentation files.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Evidence-Backed Answers**: no change to the quote check. The README states what the M7 judge's figures show and do not show. Pass.
- **II. Measured Escalation**: no new level. The switch follows a measured pass on the same questions, keys, scorer and model as the M6 judge (D125, D127). Pass.
- **III. Test-First, Reviewed Changes**: the red commit holds only tests for FR-001 to FR-003. A fresh review loop runs before "ready". Pass.
- **IV. Cost and Account Safety**: no paid call and no AWS change. The release stays the owner's step. Pass.
- **V. Sources and Honest Records**: every figure in the docs comes from the committed result files (D125, D127), and the docs keep their limits ("no clear difference", "no harm seen, not no harm"). Pass.

Re-check after Phase 1: unchanged, pass.

## Design

1. **The default.** `graph4.Level4Deps.judge`, `wiring4.build_deps4(judge=...)` and the empty value in `wiring4.level4_judge` become "m7" (FR-001, FR-002). `src/procrisk/api.py` passes no judge, so the question page follows (FR-003). It stays free of any judge setting, as D93 decided.
2. **What does not change.** `graph4.JUDGES` stays ("m6", "m7"), so "m6" is still accepted and anything else refused (FR-004). `graph4.judge_of` keeps reading a step list without a judge as "m6", because such lines come from before M7 (FR-006). `scripts/m8_levels.py` already passes `judge="m6"`, and `scripts/m7_runs.py` passes each setup's judge (FR-005).
3. **Comments and docstrings** that say the default is "m6": `graph4.py` (the field's comment), `wiring4.py` (`level4_judge`, `build_deps4`), `scripts/run_level4.py` (module docstring and the comment at the setting). Research R2 lists them.
4. **Freeze records** (`eval/level3_freeze.json`). Each edited file that is frozen (`graph4.py`, `wiring4.py`, `run_level4.py`) gets one new step in the `m7` section's chain and one in the `m7_measure` section's `changed` chain, with task "8" and the reason. No earlier step or section is rewritten (FR-008, research R3).
5. **Tests.** Red: `tests/test_judge_note_m7.py` expects "m7" for a missing, empty or blank setting and for `build_deps4` without a judge, and the API test expects the question page's deps to have "m7". `tests/test_quote_check_m7.py` expects the field default "m7". Pins that pass before and after: "m6" accepted, "m8" refused, a step list without a judge reads "m6", `m8_levels.py` passes `judge="m6"`, `m7_runs.py` passes each setup's judge. The old test names that say "defaults_to_m6" are renamed.
6. **Docs.** README: the Level 4 row says Level 4 checks each report with the M7 judge since M7, the harder-questions section gets M7's hidden-set row with every level, and the Status section no longer lists the fix as open. `docs/EVALUATION.md`: a short M7 section with the levels on the new hidden set and the harm check. `docs/HOW_IT_WORKS.md`: one sentence in Level 4's step. D128 records the switch. `docs/STATUS.md` gets one sentence and a table row. All say the live demo changes at the owner's next release.

## Project Structure

### Documentation (this feature)

```text
specs/009-m7-judge-default/
├── plan.md              # this file
├── research.md          # Phase 0
├── quickstart.md        # Phase 1
├── checklists/requirements.md
└── tasks.md             # from speckit-tasks
```

No data model or contract file: the only interface is the judge setting, described in the spec.

### Source Code (repository root)

```text
src/procrisk/agent/graph4.py      # Level4Deps.judge default
src/procrisk/agent/wiring4.py     # level4_judge, build_deps4
scripts/run_level4.py             # docstring and comment only
eval/level3_freeze.json           # new chain steps
tests/test_judge_note_m7.py       # the setting, build_deps4, the API, and the two tools that name their judge
tests/test_quote_check_m7.py      # the field default
README.md, docs/EVALUATION.md, docs/HOW_IT_WORKS.md, docs/DECISIONS.md, docs/STATUS.md
```

## Hours

M7's plan gives task 8 (README, docs, the release and the done audit) 2.0 hours. The tasks add up to 3.0 hours with the first review round (`tasks.md`; each task's figure is Claude's rough guess, not checked). That is 1.0 hour over task 8's 2.0, before the release and the done audit. The owner approved 1.0 more hour ("Yes, approve and fix", 7 Dec 2026). More time needs the owner's yes.

## Complexity Tracking

No constitution violation.
