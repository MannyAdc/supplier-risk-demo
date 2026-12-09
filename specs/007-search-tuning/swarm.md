# An agent swarm against the search (M8)

Approved by the owner on 4 Dec 2026, up to USD 3, on Amazon Bedrock. Written before any run. A fresh reader checked a first version and found five essential flaws: a draw that was almost no test, parts without their Item, an empty result that made the model answer from memory, tables cut from their years, and no check for cut-off notes. This version fixes them.

## Why

The owner asked what an agent swarm costs that reads whole reports, against the tool's search. A cost alone proves nothing, because the swarm reads everything and may answer more questions right. So both are measured, on the same questions.

## The questions

20 of the 88 questions of step 1 of `confirm.md`, which were not used to choose the search setting. All can be marked without an AI grader, and each is about one company. They are drawn at random in proportion to the kinds of answer: 11 numbers, 3 changes, 3 choices, 2 texts and 1 list of terms (`scripts/m8_swarm.py`). The draw is fixed and never made again:

P-acid-COST, T-P-fcf-WMT, T-A-holders-LMT, T-A-holders-TSLA, T-B-equity-AMZN, T-B-ocf-NVDA, T-P-fcf-COST, P-margin-GOOGL, T-A-holders-COST, B-rev-AMD, B-rev-CAT, T-C-holders-JPM, C-emp-AMD, C-emp-GOOGL, T-R-mention-AAPL, T-R-mention-JNJ, T-R-mention-NVDA, A-aud-CAT, A-aud-COST, R-read-INTC

## What is compared

Same questions, keys, scorer (`score_answers.correct`), answer prompt (`answer.SYSTEM`), answer model (`ANSWER_MODEL`), output limit and temperature 0. One run each. The company and the fiscal year named in the question pick the reports, for all sides.

| Name | What it does |
|---|---|
| `today` | today's real search, 8 pieces |
| `today166` | today's search, with 66% more text |
| `new` | the fixed setting of `confirm.md`, same amount of text as today |
| `new166` | the same, with 66% more text |
| `swarm` | reads the whole reports |

**The main comparison is `swarm` against `new166`.** The others are shown next to it.

**The swarm.** Each report is cut into parts of about 50,000 characters, at line ends, never inside a table, with a marker at each Item. One agent reads each part and copies, word for word, what helps to answer the question, under its Item and with the headings of tables, or says NONE. A last call answers from these notes with the tool's own answer prompt. Every report has at least one entry, also when nothing was found in it.

The swarm's instructions are general. They are tried once on a tuning question that needs two reports and a table (about USD 0.10). They change only if the code fails or the replies have the wrong form, never to make answers better.

## Cost

About USD 2.50 in all, from the exact length of every prompt (the free dry run prints it). The searches run first, then the swarm, one whole question at a time. The limit is **USD 3.00** for everything, in a file of its own. Every reply is saved, so nothing is paid for twice. The first error stops the run, with no retry. A note that was cut off by the output limit (3,000 tokens) stopped it too, at first.

**Changed after the first 12 questions.** One agent copied a long stretch of its part, and its note was cut off. The run stopped, and the owner said to continue ("Yes, continue"). Since then, such a note is used as it is and reported. That can only hurt the swarm.

## Rules for the words

- "Better" or "worse" only with an exact McNemar p below 0.05. With 20 questions that needs at least 6 wins and no loss, so it is unlikely. Otherwise the README gives both counts and says the test is too small to tell.
- "Costs about N times less" is said from measured costs only, and only for one-company questions. It is the **cost of the model calls**. Building the index and running the server are left out.
- Questions about many companies: the swarm is not run. Its cost is calculated on exactly the reports that each Level 4 question searched, from their text, the price and the output tokens of the paid test, and is marked as calculated. The measured Level 4 cost stands next to it.

## Result

4 Dec 2026, USD 1.96 in all, with the trial [tested]. Raw replies and reports: `eval/results/m8_swarm_2026-12-04/`.

| Version | Right, of 20 | With numbers stated only in the text | Model cost per question |
|---|---|---|---|
| `today` | 14 | 17 | USD 0.0029 |
| `today166` | 16 | 17 | USD 0.0045 |
| `new` | 16 | 18 | USD 0.0031 |
| `new166` | 16 | 19 | USD 0.0048 |
| `swarm` | 18 | 18 | USD 0.0795 |

- **`swarm` against `new166`:** 4 won, 2 lost (p = 0.69), so the test is too small to tell which answers better.
- **Three of the 4 wins are no search failures.** For 3 questions about the number of shareholders, `new166` states the right number in its text, but leaves the field that the scorer reads empty. The third column counts these answers. It was added after the result, by the review (`number_in_text.py`).
- **Cost:** the swarm cost 17 times as much as `new166` and 27 times as much as `today`. One question with a very long report (JPM) drives much of it. Without it the first figure is 13.5, and the median question is 11 times.
- In the swarm's 2 losses, its agents did not copy a sentence with the number of employees that the search had quoted. Three questions had a note that was cut off, and this did not cause the losses.
- On this sample, today's search with more text does about as well as the new search.
- **Many companies (calculated, not run, and cost only):** USD 0.74 a question for one year, against USD 0.034 measured at Level 3 (22 times) and 0.032 at Level 4 (23 times). Over two years USD 1.44, against 0.064 at Level 4 (23 times). The questions and reports are the same on both sides (`many_companies.py`).

## Limits

- One way to build a swarm, with one model. Not tested: a whole report in one call, a first search before the agents, or a cheaper model for them.
- One run and 20 questions. The time a user waits is not compared.
- The questions come from AI-written sets.
