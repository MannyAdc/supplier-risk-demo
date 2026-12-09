# Tasks: Level 4's judge checks the time and status (M9)

**Input**: [spec.md](spec.md), [plan.md](plan.md)

## Pull request A: design and tools

- [x] T001 Record the owner's approval in AGENTS.md rule 12, docs/STATUS.md and D131 in docs/DECISIONS.md. About 0.2 h.
- [x] T002 Write spec.md, plan.md and tasks.md, run speckit-analyze, and have a fresh strict reviewer check the design against the rule 9 list. Fix its findings. About 0.7 h. (The design check ran before the build. speckit-analyze ran only after the build commits, an AI mistake in BUILD_LOG: no finding.)
- [x] T003 [US1] Red: tests for the `m9` note in every judge prompt, none with `m6` or `m7`, M7's quote check for `m9`, and the default still `m7` (FR-001, FR-002). Commit test files only. About 0.2 h.
- [x] T004 [US1] Green: `JUDGE_NOTE_M9` and `"m9"` in `graph4.py`, the freeze step. About 0.2 h.
- [x] T005 [US1] Red, then green: the `L4-m9` variant and `--m9-judge` in `scripts/m7_runs.py` (FR-003). About 0.4 h.
- [x] T006 [US1] Red, then green: `set_f1` in `scripts/score_answers.py` and the `m9` command in `scripts/compare_m7_runs.py` (FR-004, FR-005), with a test that an `L4-m9` log with other settings is refused. About 0.6 h.
- [x] T007 Checklist pass, speckit-converge, local checks, draft pull request, review loop until two clean rounds in a row, then ready after PR #235. About 1.0 h. (The checklist pass ran before the first review, with its findings in BUILD_LOG at 16:43 and 16:44. speckit-converge found no remaining work. PR #238 merged after 13 review rounds, the last two clean.)

## Pull request B: results (after the owner merges A and says yes to a ceiling)

- [x] T008 Dry runs, the practice run, its grading and report. Each ceiling is set from its dry run. No question may cost over USD 0.25 (SC-C). The final run and its report (`scripts/compare_m7_runs.py m9 --set m7 --drop M7-L-01 --out <file>`, which stops without the drop) only if the practice passes. About 0.5 h, not counting the owner's waits.
- [x] T009 Results in docs/EVALUATION.md, D132 and STATUS. README: the 23-question test with exact and F1 and a plain note that 20 list questions are few; the older rows of 25 Nov, 1 Dec, 3 Dec and "146 questions again" move to docs/EVALUATION.md only. About 0.6 h.
- [ ] T010 Review loop until two clean rounds, local checks, ready. About 0.6 h.

**Total:** 0.2 + 0.7 + 0.2 + 0.2 + 0.4 + 0.6 + 1.0 + 0.5 + 0.6 + 0.6 = 5.0 hours [computed].

## Dependencies

T003 before T004. T004 before T005. T005 and T006 before T007. T007 merged before T008.
