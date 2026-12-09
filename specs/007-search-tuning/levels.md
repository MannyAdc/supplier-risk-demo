# How the five levels are compared on the hidden questions (M8 step 5)

Written before any run. The owner's decision: "Yes, every level takes the same exams" (3 Dec 2026), and the report covers more than the score: "it's also about a cost and the architecture, like lead time" (4 Dec 2026). A fresh reader checked a first version and found nine essential flaws. This version fixes them.

## The question

What does each level of the tool add, and what does it cost? There is no overall winner. A reader picks a level for a kind of question.

## The levels

| Level | What it does | What it adds to the system |
|---|---|---|
| 0 | answers from the AI model's memory | nothing |
| 1 | searches by meaning, 8 passages | a database with vectors |
| 2 | adds keywords, and filters for the company and the year. For a question about one company, up to 24,000 characters of text | a keyword index |
| 3 | an AI model first picks a path. "Which companies" and two-year questions search each report on its own | a router call, and a judge call for each report |
| 4 | as Level 3, with search words that the AI chooses, and a path for many companies over two years | one more path, up to 50 judge calls |

Each level runs as the product runs it: the AI router at Levels 3 and 4, the judge `m6` at Level 4, 8 passages, 1,024 dimensions, `deepseek.v3.2` at temperature 0, one attempt for a call.

**One row more.** Level 1 sends 8 passages and Level 2 sends more text, so a gain could come from the amount of text alone. So the table also shows **Level 2 with 8 passages**. Its answers are saved from the final test (`today`), and cost nothing again.

## The questions

The 52 hidden questions about one company, with checked keys (`key-check.md`). The comparisons use the 40 about the 6 companies. The 12 about 4 new companies are shown apart and decide nothing.

What they can show: Levels 0, 1 and 2 against each other. Levels 3 and 4 were built for other questions. Here they show only what the router costs, and whether it does harm.

**The 146 older questions wait for M7** (the owner's yes of 5 Dec 2026, D111). They hold the "which companies" and two-year questions, where Levels 3 and 4 differ. M7 runs Level 4 on them anyway. All five levels then answer them together, with the same code, in the same days.

## What is measured

For each level, on the questions that every level answered:

- **Right answers:** facts and numbers with `m8_answers.right_or_stated`, as in the final test, also for Levels 3 and 4. Explanations with the two AI graders (`grader.md`), counted only where both agree for every level. The comparisons below use the same questions as the table.
- **Refused answers.** A "checked no" of Level 4 is counted apart.
- **Cost:** the average for a question, with the router and every judge call.
- **Time:** the median and the slowest, from the question to the answer, with the search. Each question is answered at all five levels in turn, so a slow hour of the AI service hits every level. The question vectors are saved, so a visitor waits a little longer. Level 2 with 8 passages has no time, because it ran on another day.
- **Model calls** for a question.

**"Better" needs more than luck.** Only two comparisons may say it: Level 1 against Level 0, and Level 2 with 8 passages against Level 1. The limit is an exact McNemar p below 0.025, because there are two. That needs for example 7 wins and no loss, or 9 wins and 1 loss. Anything else is "no clear difference". If a level wins 10 in 100 questions and loses none, 40 questions show that only about 1 time in 10 [computed], so "no clear difference" does not mean "equal".

**Noise, for free:**

- Level 2 answers the hidden questions again. Its answers are compared with those of the final test (`today24`).
- When Level 3 or 4 sends a question down the Level 2 path, the AI gets the same text as at Level 2. So a difference there is noise. Only a question that took another path can show harm by the router. The table gives both counts, and of how many questions.

## The tool

`scripts/m8_levels.py`:

- `--rehearse` uses 7 of the 20 open questions, and its result counts for nothing. Without it, the hidden questions load through `hidden_m8.final`.
- Without `--confirm-cost` it only prints the number of answers left and their estimated cost.
- The 12 questions about new companies need their reports. So all levels use the throwaway schema of the final test, with the names and reports of the new companies (`m8_hidden.prepare_schema`, `m8_hidden.aliases`), also in both routers.
- Every answer is saved at once, with its level, settings, cost, time and path, in the git-ignored folder `data/processed/m8_hidden/levels/`. Nothing is paid for twice. The first error stops the run, also a failed search that the product itself would report and pass over. An answer that was not finished is asked again in the next run. If the process is killed in the middle of an answer, its cost (at most USD 0.25) is not counted, and the throwaway schema stays until the next run.
- The table is printed only when every level has answered every question with the settings above, and every explanation is marked. Nothing printed or written outside that folder holds a question, a key or a reply.

## Cost

About USD 0.90 for the 52 questions at five levels [computed from saved logs of these levels], and about USD 0.05 for the graders. The rehearsal costs about USD 0.13. The limit in the code is USD 1.50 for everything. It needs the owner's yes, and only after this design and the tool are merged.

M8 has spent about USD 5.40 so far. Without the runs that moved to M7 (D111), its budget is about 5.50 expected and at most 8. This run brings it to about 6.50.

## Result (5 Dec 2026)

The owner said "Yes, run it". The rehearsal and the run cost USD 1.01 together [tested]. The table is in `eval/results/m8_levels_2026-12-05/table.txt`, and its report in `docs/EVALUATION.md`.

- Level 1 against Level 0: won 30, lost 0 of 36 (p = 1.9e-09). It is not a fair comparison, because Level 0's instructions contradicted each other: refuse when the text does not hold the answer, and answer from your own knowledge.
- The fair test of Level 0, later that day: Level 1 won 25 and lost 1 of 35 (p = 8e-07), so it is better (`level0.md`).
- Level 2 with 8 passages against Level 1: won 4, lost 2 of 36 (p = 0.69): no clear difference.
- The routers of Levels 3 and 4 sent all 40 questions down the Level 2 path. The answers differed from Level 2 for 0 and 1 of 36 (noise).

## Limits, stated before the run

- Level 2's amount of text was chosen on these questions (39 texts found against 37 with 8 passages, `confirm.md`). So the rows of Levels 2 to 4 are not a fresh test of it. The two comparisons that may say "better" use 8 passages.
- One run for each question, so only the noise counts above show how much answers change by themselves.
- All hidden questions are about one company. They cannot show what Levels 3 and 4 are for.
- The first noise count assumes that Level 2 sends the same text as in the final test. A question that names its company only by its ticker would get 8 passages (since 5 Dec 2026, most tickers count as the company). None of the 20 open questions does that.
- The time is measured on one laptop, on one day. At Levels 3 and 4 it includes the quote check, about 0.1 to 0.2 seconds [estimated].
