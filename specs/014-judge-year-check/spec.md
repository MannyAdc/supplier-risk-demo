# Spec: Level 4's judge checks the time and status of what the question asks about (M9)

**Approved:** 8 Dec 2026 ("I want you to start these parts", AGENTS.md rule 12, docs/DECISIONS.md D131). About 4.5 to 5 hours, two pull requests: this design with its tools, then the results.

## Problem

Level 4 judges each report on its own: does this report show what the question asks about? A free re-read of saved logs on 8 Dec 2026 [tested, scripts outside the repository, run on `eval/runs/m7/L4-m7_m6.jsonl`] found that the search reached the needed text in nearly every report, and that most lost list answers come from the judge. On the 24 list questions of the M6 set, the M7 judge got 16 exact. Of its 12 wrong verdicts on those questions, 7 were a "yes" where the report shows the event in another year or not yet done (an acquisition pending or closed in another year, a pension transfer not done, a sale in an earlier year), 2 were a "no" where the words were in the text it saw, and 3 were quotes that failed the quote check. With every verdict right, those 24 would be 24 of 24. A reviewer found no key error on these questions, so clearer question wording would not help.

## User story

A visitor asks which companies did something (bought a company, moved pension plans to an insurer) in a given fiscal year. Level 4 should list a company only if its report for that year says the thing was done in that year, not that it was planned, pending or done in another year.

## Requirements

- **FR-001** A new judge setting `m9`. Its judge gets the question, then a note: it sees one report, for the fiscal year named in the prompt. For an event or action, it says yes only if the report states that it was completed during that fiscal year, and no if the report shows it only in another year or only as planned, pending, agreed but not completed, proposed or under review. For a question whether a topic is mentioned or discussed, a mention in the report is enough. Conditions about other reports or companies are left to the code, as with `m7`. The rule is general: it names no company, topic or question.
- **FR-002** `m9` uses M7's quote check. `m6` and `m7` stay runnable and unchanged. The default stays `m7`. M9 changes no default, the server and the live demo.
- **FR-003** `scripts/m7_runs.py --m9-judge` runs Level 4 with `m9` only, into its own log `L4-m9_<set>.jsonl` in `eval/runs/m7/`, with the same dry run, spending limit, settings check and one attempt per call as every other level.
- **FR-004** F1 for a list question: precision and recall of the listed companies against the key's companies, F1 = 2PR / (P + R). Companies are read with `score_answers.to_tickers` and the aliases, as in `set_metrics`. When the list and the key are both empty, F1 is 1. When only one is empty, F1 is 0. A refused answer counts as an empty list. It is computed from saved logs with no model call.
- **FR-005** `scripts/compare_m7_runs.py m9 --set m6|m7` prints, for every level on that set, exact right answers and mean F1 over the list questions, F1 next to exact, never instead. It reads the saved logs of every other level of that set (run on 6 and 7 Dec 2026, an earlier day, which it says).

## Measurement rules (fixed before any paid run)

1. **Same everything.** Each set's questions, keys, scorer (`score_answers.correct`), grader grades for choice answers (the M6 set's two-year questions), answer model (`ANSWER_MODEL`), search settings and filing texts are the ones of the saved runs. In the code and settings, only the judge note differs between `L4-m7` and `L4-m9`. The run day, and the words Level 4's model picks to search for, can still differ (Limits).
2. **Headline.** Exact right answers stay the headline. Mean F1 over the list questions is shown next to it.
3. **Practice run** (the 48 M6 questions, Level 4 with `m9` only). It passes if all three hold, against the saved `L4-m7` log of the same questions:
   - (a) exact right list answers (kinds many and many_two_years, 24 questions): at least as many as `L4-m7`.
   - (b) company errors over those 24 questions, each wrongly listed company plus each missed key company, fewer than `L4-m7`.
   - (c) right answers on the other 24 M6 questions (two-year choice questions with the grader's grades, and number questions): at least as many as `L4-m7`.
   Rule (b) catches a wrong "yes" in both forms: an extra company, and a company lost on a question about one year only. It also counts a wrong "no", so a judge that says no too often fails it.
4. **If the practice fails,** M9 stops. The result is reported as a negative result in the results pull request, with no further run and no change to the note.
5. **If it passes,** one final run of Level 4 with `m9` on the 24 M7 questions, scored on 23 (M7-L-01 left out, D124), as in D125. Reported: exact on the 20 list questions and the 3 number questions, mean F1 on the 20 list questions, for every level, and the paired count against `L4-m7` with an exact McNemar p. It says "better" only if `m9` gets more list questions right and p < 0.05. Otherwise "no clear difference", or "worse" if fewer. This decides no default. A switch would be the owner's later decision.
6. **SC-C** as in M7: no question costs more than USD 0.25, and none stops at the limit.

## Success criteria

- **SC-001** The practice rule above, on the M6 set.
- **SC-002** If SC-001 passes: the final M7 report is produced with exact and F1 for every level.
- **SC-003** The tools are tested: the note reaches every judge prompt with `m9` and none with `m6` or `m7`, the run tool writes `L4-m9` logs with `judge: m9`, F1 matches hand-worked cases, and the comparison prints exact and F1 for every level.

## Limits (stated before the runs)

- **Not a fresh test.** The note was written after reading the M6 set's wrong verdicts. The 8 Dec re-read also listed the M7 set's wrong answers, so neither set is unseen. The owner chose to keep the 23 M7 questions as the fair test with this disclaimer, without pooling the sets.
- **Few questions.** 20 list questions on the M7 set. With `L4-m7` at 13 of 20 (D125), the exact two-sided McNemar test gives p = 0.031 for 6 gained and none lost, and p = 0.0625 for 5 and none [computed: 2 x 0.5^n]. At most 7 can be gained, so most outcomes will read "no clear difference". A gain of one or two questions may be noise.
- **Luck.** One run per side. In M7, 1 of 36 per-filing questions changed between two runs of the same judge (`eval/results/m7_allowance.json`). How often a judge with no effect would meet the practice rule is not measured. Rule (a) allows a tie, so the practice is a guard against harm before the final run, not proof of a gain (rough guess, not checked: such a judge might pass about 3 to 4 times in 10).
- **Other levels ran earlier.** Levels 0 to 3 and Level 4 with `m6` and `m7` are their saved runs of 6 and 7 Dec 2026, not re-run. The model service may differ a little by day.
- **Older sets not checked.** The M5 set and the 50 old questions, heavy on mention questions, get no `m9` run. This is one reason M9 changes no default.
- F1 rewards a near miss. It is not the pass rule.
