# Tasks: Make the M7 judge Level 4's default

**Input**: `specs/009-m7-judge-default/` (spec.md, plan.md, research.md, quickstart.md)

**Tests**: requested (spec FR-009, AGENTS.md "Red, then green"). They come first, in a commit with test files only.

**Estimate**: 3.0 hours in all, with the first review round (the sum of the 16 tasks with hours, computed by a script; T017, added by converge, has none; each task's figure is Claude's rough guess, not checked). More review rounds add time. The owner approved 1.0 more hour for task 8 ("Yes, approve and fix", 7 Dec 2026). M7's plan gives task 8 2.0 hours, so more time needs the owner's yes.

## Phase 1: Setup

- [x] T001 Spec, plan, research and quickstart in `specs/009-m7-judge-default/` (Spec Kit) - 0.5 h
- [x] T002 Run `speckit-analyze` on the spec, plan and tasks, and fix what it finds before the build - 0.15 h

## Phase 2: Foundational (the failing tests and the pins, one commit with test files only)

- [x] T003 In `tests/test_judge_note_m7.py`: expect "m7" for a missing, empty and blank `LEVEL4_JUDGE` (rename `test_the_setting_defaults_to_m6`), keep "m6" and " m7 " accepted and "m8" refused; expect `build_deps4` without `judge` to give "m7", and with `judge="m6"` and `judge="m7"` to give each (rename `test_build_deps4_passes_the_judge_and_defaults_to_m6`); run the real `main` of `scripts/run_level4.py` with no `LEVEL4_JUDGE` too, expecting "m7" in its deps and "Level 4 judge: m7" in its output (`test_run_level4_passes_the_setting_to_the_deps_it_runs_with`, SC-001); add a test that `inspect.signature(wiring4.build_deps4).parameters["judge"].default == "m7"` while `src/procrisk/api.py` still names no judge and reads no setting (rename `test_the_api_is_not_changed_so_the_live_demo_stays_on_m6`); fix the module docstring's "default m6" - 0.25 h
- [x] T004 [P] In `tests/test_quote_check_m7.py`: expect `graph4.Level4Deps.__dataclass_fields__["judge"].default == "m7"` (rename `test_level4_deps_select_the_quote_rules_and_default_to_m6`), keeping its checks that "m6" selects M6's quote rules - 0.1 h
- [x] T005 Pins that pass before and after (FR-004 to FR-006), in `tests/test_judge_note_m7.py`: the Level 4 call in `scripts/m8_levels.py` passes `judge="m6"` and the one in `scripts/m7_runs.py` passes `judge=variant.removeprefix("L4-")` (one test of both tools, beside the other judge tests rather than in `tests/test_m8_levels.py`); `graph4.judge_of([])` reads "m6" (already held, kept) - 0.15 h
- [x] T006 Run the tests: T003 and T004 fail on the "m6" default, T005 passes. Commit the test files alone (red), and note how each failed - 0.05 h (red commit 0ca9500: 7 tests failed on "m6", 46 passed)

## Phase 3: User Story 1 - Level 4 uses the M7 judge when no judge is named (P1)

**Goal**: "m7" wherever no judge is named. **Independent test**: T003 and T004 pass.

- [x] T007 [US1] Change the default to "m7" in `src/procrisk/agent/graph4.py` (`Level4Deps.judge` and its comment) and in `src/procrisk/agent/wiring4.py` (`level4_judge`'s empty value and docstring, `build_deps4`'s `judge` and docstring) - 0.15 h
- [x] T008 [US1] Correct the docstring and the comment at the setting in `scripts/run_level4.py` (no code change) - 0.05 h
- [x] T009 [US1] In `eval/level3_freeze.json`, for `graph4.py`, `wiring4.py` and `run_level4.py`: add one step to each file's chain in the `m7` section (from its last "to" to the new LF SHA-256) and one first step in `m7_measure.changed` (from its `m7_measure` hash to the new hash), each with task "8" and the reason. Edit with the editor tool, and compute the hashes with `tests/freeze_records.lf_sha256`. The freeze tests pass - 0.25 h

## Phase 4: User Story 2 - The M6 judge stays available by name (P1)

**Goal**: "m6" accepted, other values refused. **Independent test**: T003's "m6" and "m8" cases pass. No code change expected (`graph4.JUDGES` stays).

- [x] T010 [US2] Check that `graph4.JUDGES` and the refusal in `wiring4.level4_judge` and `graph4` are untouched, and that `git diff origin/main -- src scripts` changes only the three defaults and their comments and docstrings, so no prompt, quote check or cost limit changes (FR-007) - 0.05 h

## Phase 5: User Story 3 - Recorded results stay repeatable (P1)

**Goal**: the tools behind recorded results name their judge. **Independent test**: T005's pins pass after T007. No code change expected.

- [x] T011 [US3] Check that `scripts/m8_levels.py` and `scripts/m7_runs.py` are untouched and their pins pass - 0.05 h

## Phase 6: User Story 4 - The files say which judge runs, with the figures (P2)

- [x] T012 [US4] `README.md`: the Level 4 row says each report is checked with the M7 judge since M7, with 13 against 9 on the 20 list questions of the new hidden set (in plain words, "can still be luck"; the evaluation page gives p = 0.125) and the harm check (won 7, lost 4 on 54 questions, no harm seen, not no harm); the harder-questions table gets the new hidden set's row with every level, from `eval/results/m7_levels_new_set_2026-12-07.txt`; the Status section drops "a fix of Level 4's main mistake" from "Open" and says the live demo changes at the owner's next release - 0.3 h
- [x] T013 [P] [US4] `docs/EVALUATION.md`: a row in "The findings in short" and a short M7 section with the levels on the new hidden set, the harm check and their limits, citing D125 and D127 - 0.25 h
- [x] T014 [P] [US4] `docs/DECISIONS.md`: D128 records the switch, what stays (m6 by name, old log lines, the tools that name their judge, the API reads no setting), the freeze steps, the dry-run estimate's known gap (it sizes the judge prompt without the M7 note, about 1.4 percent of the judge's input tokens, D93), the owner's yes on 1.0 more hour, and that the live demo changes at the owner's next release. `docs/STATUS.md`: one sentence. Then `git grep` every statement of the default and fix any that describes today's code (research R2) - 0.2 h

## Phase 7: Polish

- [x] T015 Run `speckit-converge` and do what it appends - 0.1 h (it appended T017)
- [x] T016 Run quickstart step 3 once (done on 7 Dec 2026: it printed "Level 4 judge: m7", made no model call, and reads the database, as `quickstart.md` now says). Full local tests and the checks of AGENTS.md ("The check"), a draft pull request with the template, the review loop (until two clean rounds, at most 5), then mark it ready, wait for every run, read every check with `gh pr view N --json statusCheckRollup`, and write "PR #N is ready to merge." only if all pass - 0.4 h (done: merged as PR #221 on 7 Dec 2026)

## Dependencies

T001 → T002 → T003, T004, T005 → T006 (red commit) → T007 → T008 → T009 (hashes after the last edit of each file) → T010, T011 → T012, T013, T014 → T015 → T016.

## Parallel opportunities

T004 and T005 touch other test files than T003. T013 and T014 touch other files than T012.

## Implementation strategy

One pull request with every story: the code change is three defaults, and the stories share the tests. The release that puts the M7 judge on the live demo is the owner's step after the merge (OWNER_STEPS.md).

## Phase 8: Convergence

- [x] T017 Make the README's harder-tests link in `README.md` lead to both the 3 Dec section and the new judge section of `docs/EVALUATION.md`, without adding a line, so the new row's figures lead to their evidence per US4/AC1 (partial)
