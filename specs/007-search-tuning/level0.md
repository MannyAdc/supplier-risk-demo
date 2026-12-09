# A fair test of Level 0 (M8 step 5)

Written before any run. A check of the whole project found that Level 0 (no search) was not tested fairly (5 Dec 2026, the owner: "Yes, fix all").

## What was wrong

The answer instructions say: refuse when the excerpts do not contain the answer. Level 0 gets no excerpts. Its own note asked for an answer from the model's own knowledge. So the two contradicted each other, and most refusals name the missing excerpts (`eval/results/level0_refusals_2026-12-05/`). "0 of 50 right" was reported as what the AI model knows.

## What changes

`answer.LEVEL0_NOTE` now says that the rule about excerpts does not apply, and to refuse only when the model does not know the answer. The questions, keys, scorer, model, settings and output limit stay.

**The live demo uses the same note.** Level 0 there almost always refused. Since the release of 5 Dec 2026 it can answer from memory, possibly wrong, without a quote. So the question page now says that such an answer comes from the AI model's memory, not from a filing.

## The test

The same 52 hidden questions as in `levels.md`. `scripts/m8_levels.py --confirm-cost` asks only Level 0 again, because its instruction changed. The other levels' saved answers stay. First `--rehearse --confirm-cost` asks Level 0 the 7 open questions again (under one cent), to see whether it still refuses. The old 50 test questions are not run again here. All five levels answer them in M7 (D111).

**What is reported:**

- Level 0 against Level 1, question by question, with an exact McNemar p, on the questions marked for every level. "Better" needs p below 0.025, as in `levels.md`.
- How many it refuses, and how many it answers wrong without refusing. A wrong answer is worse than a refusal, so both stand next to the score.
- The old result stays in the repository, labelled "instructions contradicted each other".
- If the graders disagree on a Level 0 explanation, that question drops out for every level, so the other rows can change a little although their answers did not.
- Level 0's time comes from a later run, so it does not compare with the other levels' times. The table says so.
- How many of Level 0's refusals name missing excerpts. Many would mean that the new instruction did not work, and then the result is not fair either.

**The limits:** The AI model may know some answers from its training, above all for old, well-known figures. All questions are about filings of 2025 and 2026, and the model's training may end before them. So a low score says little about the model's general knowledge. One run for each question.

## Cost

About USD 0.03 for the 52 answers (the old ones were short refusals) and a cent for the graders [computed from saved runs]. The tool's limit stays at USD 1.50 in all for the hidden folder, of which about USD 1.01 is spent. It needs the owner's yes, after this design and the tool are merged.

## Result (5 Dec 2026)

The owner said "Yes, run it". The table is `eval/results/m8_level0_2026-12-05/table.txt`. The rehearsal and the run cost USD 0.02 [tested, the tool's own total before and after].

- **Level 0 got 5 of 35 right.** It refused 29 of the 40 questions, and gave 4 wrong answers among the 35 marked ones. Level 1 won 25 and lost 1 against it (p = 8e-07), so Level 1 is better.
- **Fewer refusals name missing excerpts:** 12 of 29, against 34 of 47 in the old test on 50 other questions. Even if it had answered all 12 right, it would have at most 17 of 35, still below Level 1's 29.
- One explanation dropped out for every level, as the rule above says, so 35 questions decide and not 36.
