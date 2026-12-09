# Research: Make the M7 judge Level 4's default

All findings are from the repository on 7 Dec 2026, at main a613f34 [tested, `git grep` and reading the files].

## R1. Where the default lives, and who relies on it

- **Decision**: change the default in `graph4.Level4Deps.judge`, `wiring4.build_deps4` and `wiring4.level4_judge`.
- **Findings**:
  - `src/procrisk/api.py` builds Level 4 with `wiring4.build_deps4(...)` and no `judge`, and reads no judge setting. So the question page follows `build_deps4`'s default.
  - `scripts/run_level4.py` calls `wiring4.level4_judge()` and passes the result on.
  - `scripts/m7_runs.py` passes `judge=variant.removeprefix("L4-")`, so each setup names its judge.
  - `scripts/m8_levels.py` already passes `judge="m6"`. The spec's first draft said it named none. That was wrong, and the spec now says it already does. `tests/test_m8_levels.py` has no test of it.
  - `graph4.judge_of([])` gives "m6", for log lines from before M7. Its tests already hold this.
- **Rationale**: changing all three keeps them in step. Changing only `level4_judge` would leave the question page on "m6".
- **Alternatives considered**: let the API read `LEVEL4_JUDGE`. Refused, because D93 kept the server's environment from choosing the judge, and the rules ask only for a new default.

## R2. Every tracked statement that the default is "m6"

From `git grep -n -i "default.\{0,20\}m6\|m6.\{0,25\}default"`, outside run logs and results:

- To correct (they describe today's code): `src/procrisk/agent/graph4.py:121`, `src/procrisk/agent/wiring4.py:114` and `:125`, `scripts/run_level4.py:22` and `:111`, `tests/test_judge_note_m7.py:5`, `:152` and `:162`, `tests/test_quote_check_m7.py:158` and `:159`.
- To keep (records of the past, with their date or task): `docs/DECISIONS.md` D92 and D93, `eval/level3_freeze.json` steps of tasks 2 and 3, `specs/006-judge-fix/plan.md` and `measurement-rules.md`, `specs/007-search-tuning/plan.md:71` ("today's default" in M8's plan of 3 Dec).
- `tests/test_judge_note_m7.py` also has `test_the_api_is_not_changed_so_the_live_demo_stays_on_m6`. It checks that `api.py` reads no setting. Its check stays, and its name and docstring change, because the live demo will move to "m7" at the next release.

## R3. How an edit of a frozen file is recorded

- **Decision**: one new step per edited frozen file in two places, with task "8".
- **Findings**:
  - `tests/freeze_records.py`: frozen files of the M2, M5 and M6 sections change only through chains in the `m7` section. Each step holds `from`, `to`, `task` and `reason`. The first `from` is the frozen hash, and the last `to` is the file's current hash (LF line endings, SHA-256).
  - `scripts/m7_freeze.py` and `tests/test_m7_measure_freeze.py`: the `m7_measure` section froze its files before M7's runs. After answers exist, a change needs a step in that section's `changed` chains, never a new section. Its `changed` is empty today.
  - `graph4.py`, `wiring4.py` and `run_level4.py` are in both the M6 freeze and `m7_measure`. So each needs a step in the `m7` chain (from its current last `to`) and a first step in `m7_measure.changed` (from its `m7_measure` hash).
- **Rationale**: this is the mechanism the freeze tests check. It keeps every earlier step.

## R4. The figures for the docs

- From `eval/results/m7_new_set_2026-12-07.txt` and `m7_levels_new_set_2026-12-07.txt` (D125): on the 20 list questions of the new hidden set, Level 4 got 13 right with the M7 judge and 9 with the M6 judge, p = 0.125, so no clear difference. The levels table on the 23 questions is in the second file.
- From `eval/results/m7_harm_2026-12-07.txt` (D127): on 54 questions, the M7 judge won 7 and lost 4, SC-B total -3 against an allowance of 2. A pass shows "no harm seen", not "no harm".
- The docs copy these from the files, and a test or the review checks them against the files.
