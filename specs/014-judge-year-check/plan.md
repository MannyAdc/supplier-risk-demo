# Plan: Level 4's judge checks the time and status (M9)

**Input:** [spec.md](spec.md). **Estimate:** about 5.0 hours of tasks ([tasks.md](tasks.md)), inside the owner's 4.5 to 5 hours.

## Where the change goes

- `src/procrisk/agent/graph4.py`: `JUDGES` gains `"m9"`. A new `JUDGE_NOTE_M9` holds the rule of FR-001. `judge_question` adds it for `"m9"`. `quote_rules` gives M7's quote check for every judge but `"m6"` (FR-002). The router, the Level 2 answer and Level 3 never see the note, as with `m7`.
- `src/procrisk/agent/wiring4.py`: only its docstring names `m9`. `level4_judge` accepts any name in `graph4.JUDGES`, so `LEVEL4_JUDGE=m9` works for a manual run, and the default stays `"m7"`.
- `scripts/m7_runs.py`: a variant `L4-m9` (Level 4, judge `m9`, the same settings as `L4-m7`) and a flag `--m9-judge` that makes it the only variant (FR-003). Without the flag nothing changes, so the saved logs and the M7 comparisons read as before.
- `scripts/score_answers.py`: `set_f1(q, reply, aliases)` next to `set_metrics` (FR-004).
- `scripts/compare_m7_runs.py`: a command `m9 --set m6|m7 --out <file> [--drop ID]` (FR-005). It reads every saved level of the set and `L4-m9`, prints exact and F1 for each, and the practice rule (m6) or the final report (m7) of the spec.
- `eval/level3_freeze.json`: a new step, task "M9", for each changed frozen file (`graph4.py`, `wiring4.py`, `m7_runs.py`, `score_answers.py`, `compare_m7_runs.py`) in the `m7` and `m7_measure` sections, so the freeze tests and the paid run's check (`m7_runs.frozen_problem`) accept them.

## Paid runs (in the results pull request, after the owner's yes on a ceiling)

| Run | Saved cost of the same run with `m7` [computed from the logs] |
|---|---|
| Level 4, 48 M6 questions | USD 1.31 |
| Grading the M6 set's 12 choice answers | under USD 0.01 (D127's grading of 336 answers cost 0.0084) |
| Level 4, 24 M7 questions (only if the practice passes) | USD 1.14 |

The dry run of `m7_runs.py --m9-judge` gives the estimate the owner sees. The note adds about 90 tokens to each judge prompt.

## Design check list (AGENTS.md rule 9)

Same questions, keys, scorer, model, settings and text: yes in the code and settings, only the note differs (spec rule 1, and Limits for the run day). Tuning and testing kept apart: the practice set gates, the M7 set reports, and neither is unseen (spec, Limits). Simple baseline: the saved `L4-m7` and every other level. Enough questions: no, stated. Luck: stated, not measured. Run-to-run noise: M7's 1 of 36, stated. Keys that favour one method: the keys were checked in M6 and M7 and are not changed. Code that produces the tables: `compare_m7_runs.py m9` is tested on made-up logs.

## Owner steps

1. A yes on a cost ceiling after the dry runs (rule 6).
2. The questions and keys sit in the git-ignored `eval/sealed_m6/` and `eval/sealed_m7/`, which exist only in the main checkout, so the runs and reports run there. `.claude/settings.json` blocked reading both folders though both sets were unsealed. Before T008 the owner lifted those read blocks, keeping the Edit blocks (D134). Agents never edit that file.
