# Evaluation

How the question tool was measured, with every result. Decisions and sources: `docs/DECISIONS.md`.

## The findings in short

The last column leads to the numbers behind each finding. Small test sets can mislead, so a difference of a few questions can be luck.

| Question | Finding | Numbers |
|---|---|---|
| Does the AI need to search the reports? | Yes. Without search (Level 0), the AI answered 5 of 35 questions right. With the simplest search (Level 1) it was 29. An earlier test gave 0 of 50, but it does not count, because its instructions contradicted each other: in 34 of its 47 refusals it names the missing text. | [level test](#all-five-levels-on-the-same-questions-5-dec-2026), [refusals](../eval/results/level0_refusals_2026-12-05/refusals.txt) |
| Is searching by meaning enough? | There is no clear difference, before the search was tuned. Adding keywords and filters for the company and the year got 29 of 50 right instead of 24 (6 won, 1 lost, p = 0.125), and in a later test with the same 8 passages 4 won and 2 lost (p = 0.69). Taking the keywords away made no clear difference. | [first test](../eval/results/level1_vs_level2_test_2026-11-25.txt), [later test](../eval/results/m8_level0_2026-12-05/table.txt), [keywords](../eval/results/m8_tuning_2026-12-03/today.txt) |
| What helps with "which companies" questions? | Searching each report on its own: 8 of 16 right, instead of 0 of 16, before the search was tuned. | [comparison](../eval/results/answers_2026-12-01_m5_compare.txt) |
| Can an AI model choose how to search? | Yes. It got 27 of 48 questions right, and fixed rules got 17, before the search was tuned. | [comparison](../eval/results/answers_2026-12-01_m5_compare.txt) |
| Is a more complex tool better? | On 48 harder questions, before the search was tuned, one search (Level 2) got 10 right. An AI model that picks a search path (Level 3) got 25. Level 4 also lets the AI choose words to look for in each report. It got 28, and is on the live demo since 5 Dec 2026. Levels 3 and 4 do not clearly differ. A question costs USD 0.003, 0.019 and 0.027, and typically takes 3.9 seconds, 7.4 seconds and 7.4 seconds. With a later fix of the scoring, the scores are 13, 26 and 29. | [scores](../eval/results/m6_t11_2026-12-03/compare.md), [after the fix](../eval/results/m6_t11_2026-12-03/compare_unit_rule.md), [cost and time](../eval/results/levels_2026-12-03_m6/cost_time.txt) |
| Did Level 4's new judge help? | Not clearly. On 20 new questions about many companies, it got 13 right and the old judge 9 (4 won, 0 lost, p = 0.125). On the 54 older questions where both judges judged each report, it won 7 and lost 4, so no harm was seen. It is Level 4's default since 7 Dec 2026. A stricter judge tried on 8 Dec got 12 of 23 against 15, so it is not used. | [new judge](#level-4s-new-judge-7-dec-2026), [stricter judge](#a-stricter-judge-8-dec-2026), [levels](../eval/results/m7_levels_new_set_2026-12-07.txt), [harm check](../eval/results/m7_harm_2026-12-07.txt) |
| Is a higher level better for questions about one report of one company? | Among Levels 1 to 4, no clear difference: 29, 33, 33 and 34 of 35 right. | [level test](#all-five-levels-on-the-same-questions-5-dec-2026), [counts](../eval/results/m8_level0_2026-12-05/table.txt) |
| What would more companies cost? | A question about one report of one company stays at about USD 0.004 (Level 2). A "which companies" question grows with the number of companies, to about USD 1.70 for 500 (Level 3, calculated). | [costs](#what-more-companies-would-cost), [how it is calculated](../eval/results/m8_levels_2026-12-05/cost_by_size.py) |
| What goes wrong most often? | The search, in questions about one company: in 13 of 16 wrong answers to practice questions, the search with 8 passages did not send the text. In questions over several reports, these are counts of reports, not answers. On the 32 questions both levels took on a per-filing path, 98 reports hold the topic. Of them, Level 3 did not search 19 and did not find the text in 20 more, and gave no checked "yes" for 9 it found: the AI said "no", or its quote failed the quote check. Level 4's search found the text in all 98, but it gave no checked "yes" for 21 of them. In 7 of Level 4's 20 wrong answers, the AI said "no" to such a report. | [answer test](../eval/results/m8_answers_2026-12-04/result.txt), [searched reports](../eval/results/m6_t11_2026-12-03/sc005.md), [wrong answers](../eval/results/m6_t11_2026-12-03/miss_review.txt) |
| Which search is best for questions about one company? | The standard search that sends more passages was chosen. The earlier search, the chosen one and a multi-size search found the needed text for 37, 39 and 40 of 40 questions. The test was too small to judge the multi-size search. | [search test](#search-test-4-dec-2026), [counts](../eval/results/m8_final_2026-12-04/text_found.txt) |
| Does a second AI that sorts the passages help? | Not for the money. More text did about as well for the same price. | [re-ranking](HOW_IT_WORKS.md#why-the-search-has-no-re-ranking) |
| Is a swarm of AI agents better? | Too close to tell: 18 of 20 right, against 16 for the multi-size search. It costs about 17 times as much. | [swarm test](../specs/007-search-tuning/swarm.md) |
| Are the company pages right? | Mostly. 848 of 948 quotes were found in the reports, and another AI judged 295 of 303 risk themes fair. But only 23 of 69 named suppliers and customers were confirmed, so only these are shown. | [themes and quotes](checks/theme-check.md), [suppliers and customers](checks/party-check.md) |

## How the questions were chosen

The questions are a **test set**, not a feature list. Each one has a known answer (the key) and the passage that proves it (the evidence). They measure, for each retrieval level and each question type, whether the evidence was found and whether the answer was right. The project's rule is to build the next level only when a level fails on a type.

The intended user (from the project plan) is a risk or procurement analyst who screens companies from their own public filings. How each part of the set was made, and how far it reflects that user:

| Type | How it was made | Grounding |
|---|---|---|
| A to D | Pattern rules written by Claude (employee count, auditor, net income, revenue, year-on-year change, which companies mention a term). Chosen because a script can find and check the answer. | The four types come from the project plan. The specific questions come from no external list of analyst questions. |
| P | Two supplier financial-standing ratios, acid ratio and operating margin, computed from XBRL. | The UK Government Commercial Function's guidance note "Assessing and monitoring the Economic and Financial Standing of Suppliers", Appendix I, which lists these among its standard ratios (read 25 Nov 2026). |
| R | Hand-made by Claude from a scan of which Risk Factors topics appear in one year's 10-K and not the other. Checked by a second review. | Change in risk wording is a type C example in the project plan. |

The structure (question, answer, evidence string) matches FinanceBench, a public benchmark of 10,231 financial questions about listed companies (arXiv 2311.11944, abstract read 25 Nov 2026). Its questions were not copied.

What the set does **not** cover:
- **Dependence on a few suppliers or customers.** SEC Regulation S-K Item 101 asks only smaller reporting companies to name principal suppliers and major-customer dependence (read 25 Nov 2026). The 20 large companies here describe supply risk in their own words, and phrase searches missed obvious cases, so no key could be made reliably.
- Credit scores, forward-looking information and contract-specific ratios from the same guidance note.
- The questions have had no outside professional review. All are marked `needs_review` (a full check is open).

Question types:
- **A**: one fact from one filing (employee count, auditor).
- **B**: a number from the text, with XBRL as the answer key (net income, revenue).
- **C**: change between the two years of one company.
- **D**: across companies ("which companies mention X"), keyed by a full text scan.
- **R**: hand-made questions on risk wording, for example which of two years' Risk Factors mention a topic.
- **P**: supplier financial standing: acid ratio and operating margin, keyed from XBRL.

The 99 questions in `eval/questions_draft.jsonl` were made by pattern rules and are marked `needs_review`. Every evidence phrase is an exact substring of the filing text. Review decisions (for example, a filing that gives two valid figures) are recorded with a reason and evidence in `config/question_review.json`. 18 hand-made questions on risk wording, type R (`eval/questions_handmade.jsonl`), mostly ask which year's Risk Factors mention a topic. Their keys are recomputed from the filings on every build. Type P adds 31 ratio questions. Total: 148 questions. The first answer results below cover the first 99 questions. The rerun covers all 148. The test-set section covers the 50 sealed test questions.

Retrieval is scored without any answer model: does the top-k contain the evidence passage from the right filing?

Results: see `eval/results/` and the sections below.

## Retrieval results, 25 Nov 2026 (draft questions)

Share of evidence found in the top-k chunks, whole corpus, 99 questions (A 29, B 34, C 28, D 8). Exact search. File: `eval/results/retrieval_2026-11-25.json`.

| Level | Dims | k | A | B | C | D | All |
|---|---|---|---|---|---|---|---|
| 1 (vector) | 256 | 5 | 0.55 | 0.82 | 0.84 | 0.15 | 0.69 |
| 1 (vector) | 1024 | 5 | 0.62 | 0.79 | 0.79 | 0.20 | 0.69 |
| 2 (hybrid + filters) | 256 | 5 | 0.76 | 0.97 | 0.93 | 0.19 | 0.83 |
| 2 (hybrid + filters) | 1024 | 5 | 0.79 | 0.97 | 0.95 | 0.19 | 0.85 |
| 1 (vector) | 256 | 10 | 0.72 | 0.97 | 0.91 | 0.22 | 0.82 |
| 1 (vector) | 1024 | 10 | 0.83 | 0.97 | 0.93 | 0.20 | 0.85 |
| 2 (hybrid + filters) | 256 | 10 | 0.86 | 1.00 | 0.96 | 0.25 | 0.89 |
| 2 (hybrid + filters) | 1024 | 10 | 0.93 | 1.00 | 0.96 | 0.27 | 0.91 |
| 1 (vector) | 256 | 20 | 0.83 | 0.97 | 1.00 | 0.24 | 0.88 |
| 1 (vector) | 1024 | 20 | 0.86 | 1.00 | 0.98 | 0.22 | 0.89 |
| 2 (hybrid + filters) | 256 | 20 | 0.97 | 1.00 | 0.98 | 0.39 | 0.94 |
| 2 (hybrid + filters) | 1024 | 20 | 0.97 | 1.00 | 0.98 | 0.35 | 0.93 |
| 0 (no retrieval) | none | none | no search, so nothing to find | | | | |
| 3 | not built yet | | | | | | |
| 4 | not built yet | | | | | | |

What this shows:
- Level 2 finds more evidence than Level 1 for every k, at both sizes.
- Type D (which companies mention a term) is the clear failure. Even at k = 20, Level 2 finds the passages for under 40 percent of the companies. Top-k retrieval cannot cover many companies at once. By the project rule, this is the measured failure that would justify the next level. It led to Level 3 (M2, see "Test-set results" below).
- 256 against 1024: no clear winner. 1024 is ahead by 0.02 at Level 2 with k = 5 and 10 (about two questions) and behind by 0.01 at k = 20. Changing only how ties are broken (below) moved the "All" column by up to 0.03, so differences this size are noise.
- These are retrieval scores only. Answer results are in the next section.

**A correction.** A first version of this table (committed earlier on 25 Nov) gave different Level 2 numbers, for example 0.80 at k = 5 and 0.95 at k = 20. The keyword search sorted by rank only, and many chunks share a rank. Postgres then returned tied rows in storage order, which changed when the 1024 vectors were written. Ties are now broken by chunk id, so results repeat. Level 1 numbers did not change.

## Answer results, 25 Nov 2026 (draft questions)

Model `deepseek.v3.2`, temperature 0, 1024-dimension vectors, 8 chunks per question, exact search. 99 questions per level, one call each, no errors. Logs: `eval/runs/`. Scores: `eval/results/answers_2026-11-25.txt`. Cost of all three runs plus one test call: 864,585 input and 35,324 output tokens, about USD 0.62.

Share of correct answers:

| Level | A (29) | B (34) | C (28) | D (8) | Refused |
|---|---|---|---|---|---|
| 0 (no retrieval) | 0.00 | 0.00 | 0.00 | 0.00 | 99 of 99 |
| 1 (vector) | 0.86 | 0.85 | 0.75 | 0.00 | 7 |
| 2 (hybrid + filters) | 0.93 | 0.82 | 0.79 | 0.00 | 2 |
| 3 | not built yet | not built yet | not built yet | not built yet | not built yet |
| 4 | not built yet | not built yet | not built yet | not built yet | not built yet |

Quote check at Level 2: 160 quotes. 144 found in the filing (141 exact, 3 after typographic clean-up), 14 too short to check (under 25 characters, for example the auditor signature "/s/ Ernst & Young LLP"), 2 not found. 21 of the found quotes were outside the chunk the model cited.

What this shows:
- **Level 0 refused every question.** The model said it has no access to these filings. But its instructions contradicted each other: refuse when the text does not hold the answer, and answer from your own knowledge. So this does not show what it knows.
- **Many wrong answers at Levels 1 and 2 come from unclear questions, not from the model.** Of the 14 wrong A, B and C answers at Level 2, a manual check sorts them like this:
  - 8 are "net income" questions. The answer key is the XBRL figure for net income attributable to the company. The model gave consolidated net income, which also includes minority owners' share. Both are in the filing. The question did not say which one. [inference from the numbers. The model's Walmart answer itself says "consolidated net income". Not checked in each filing.]
  - 2 are Johnson & Johnson employee counts. The filing gives 140,800 employees and 138,200 full-time equivalent positions. The key used the second, the model the first. [tested]
  - 3 change answers gave the value in millions instead of dollars, and the score compares raw numbers. The prompt did not say which unit.
  - 1 is a retrieval miss (Ford's auditor).
- **Type D scores 0** at both levels. No type D answer matched the full list of companies. This matches the retrieval failure above.
- The scores above are kept as measured. The fixes (clearer question wording, a unit rule in the prompt) belong to the question review and need a new run.
- **An answer leaked into the first run's prompt.** The prompt's example value was Apple's real net income, the key of one question. Level 0 still refused that question. At Levels 1 and 2 the answer came with an exact quote from the retrieved excerpt, so the leak probably did not change the score, but this cannot be proven. The example is replaced, and a test now checks prompt numbers against every answer key (`docs/DECISIONS.md`, D14 and D15).

## Answer results, rerun, 25 Nov 2026 (148 questions)

After the question review (D15), the hand-made risk questions (D16) and the supplier-standing questions (D17). Same model and settings as above. Logs: `eval/runs/20261125_09*`. Scores: `eval/results/answers_2026-11-25_rerun.txt`. Retrieval: `eval/results/retrieval_2026-11-25_rerun.json`. Cost: 1,292,416 input and 58,931 output tokens, about USD 0.94, plus 7,162 Titan tokens for new question vectors.

Share of correct answers:

| Level | A (29) | B (34) | C (28) | D (8) | P (31) | R (18) | Refused |
|---|---|---|---|---|---|---|---|
| 0 (no retrieval) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 145 of 148 |
| 1 (vector) | 0.90 | 0.97 | 0.93 | 0.00 | 0.81 | 0.67 | 4 |
| 2 (hybrid + filters) | 0.97 | 1.00 | 1.00 | 0.00 | 0.87 | 0.61 | 1 |
| 3 (agentic, M2, later run) | 0.97 | 1.00 | 1.00 | 0.88 | 0.87 | 0.94 | 1 |
| 4 | not built yet | not built yet | not built yet | not built yet | not built yet | not built yet | not built yet |

The Level 3 row comes from a later run, after Level 3 was built and fixed on these questions (`eval/results/level3_dev_run_2026-11-25.txt`, D27). So it is not a fair test. The fair test is the sealed test set below.

On the 99 questions of the first run, scored with the same keys for both runs: Level 1 went from 77 to 85 correct, Level 2 from 79 to 90. No answer that was right before became wrong.

What this shows:
- **The fixes worked for A to C.** Clearer wording and the unit rule removed almost all of the earlier errors.
- **Comparing two years is a measured failure.** At Level 2, 4 of the 5 control questions whose answer is "both years" were answered "only the newer year". Retrieval returned passages from one filing, so the model never saw the other. Together with type D (0 at both levels), this is the measured reason for the next level, which retrieves from each filing separately: Level 3 (M2, see "Test-set results" below).
- **Ratios (type P) are mostly right, with telling misses.** For Ford the model gave 3.6%, the company's own "adjusted EBIT margin", instead of operating income divided by revenue as the question defines it (-4.9%). Chevron's acid ratio left out part of the inventory. Two other ratios were off in the second decimal.
- **Level 0 refused 145 of 148 questions and got the other 3 wrong.** Its instructions contradicted each other, so this does not show what it knows.

## Test-set results, 25 Nov 2026 (50 sealed questions, Level 3 frozen)

Level 3 (M2, planned as "agentic retrieval", though its path was chosen by fixed rules at the time) searches each named filing separately, has the model judge whether each filing mentions the term, and builds the answer in code. It was built and fixed on the 148 development questions above, then frozen (D28). A separate session wrote 50 new questions and sealed them before any Level 3 prompt existed (D21). The building session did not read them before the unseal (D29). The questions were checked by the separate session's reviewer agents, so they count as agent-reviewed (every one is marked `needs_review`). Each level ran once to the end on them. Two earlier Level 1 runs stopped on a Bedrock timeout and are kept as failed runs (D31). Same model and settings as above. Logs: `eval/runs/*_test.jsonl`. Scores: `eval/results/level3_test_run_2026-11-25.txt`. Details: `docs/DECISIONS.md`, D32.

Share of correct answers:

| Level | A (8) | B (8) | C (6) | D (6) | P (8) | R (14) | Refused |
|---|---|---|---|---|---|---|---|
| 0 (no retrieval) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 47 of 50 |
| 1 (vector) | 0.12 | 1.00 | 0.33 | 0.00 | 0.88 | 0.43 | 9 |
| 2 (hybrid + filters) | 0.50 | 1.00 | 0.67 | 0.00 | 0.88 | 0.43 | 2 |
| 3 (agentic) | 0.50 | 1.00 | 0.67 | 1.00 | 0.88 | 0.93 | 2 |
| 4 | not built yet | not built yet | not built yet | not built yet | not built yet | not built yet | not built yet |

Cost: Level 2 USD 0.15, Level 3 USD 0.50 (237 model calls). Type D accounts for USD 0.32 of Level 3's cost.

What this shows:
- **Level 3 largely fixes the two measured failures.** "Which companies mention X" (type D) went from 0 of 6 to 6 of 6, with every key company found, no wrong company, and a passing quote from each listed company's own filing. Type R (12 two-year questions and 2 reading questions) went from 6 to 13 of 14. At Level 2, the two-year answers "both years" and "only the older year" were each 0 of 3. Level 3 got 2 of 3 and 3 of 3. All 13 changed questions went from wrong to right. None went the other way.
- **It does not help the other types.** A, B, C and P take the Level 2 path, so they score the same as Level 2.
- **The result holds for one wording style.** Level 3 picked its path with fixed wording rules then. Every type D and two-year test question took the per-filing path: 6 "many", 12 "two_years" and 32 "level2" (`eval/results/level3_test_run_2026-11-25.txt`). The likely cause is that the test questions followed the development questions' wording [inference: the building session wrote the rules from the development questions]. A visitor's own wording may not match, and then it gets Level 2's behaviour. It was measured on 1 Dec 2026: the fixed rules picked the right path for 18 of 48 questions in natural wording, so an AI model replaced them. See `docs/LIMITS.md`.
- **A target was missed.** For two-year questions whose answer is "both years", the target was 80 percent. The test set has 3 such questions, and Level 3 got 2 right.
- **One right answer has weaker evidence than it seems.** The "quote from its own filing" count checks only that a passing quote comes from each named filing. A stricter count, added after an outside review, also asks that the quote contain the term the question asks about. At Level 3 on the test set, type D keeps 6 of 6. Of the 8 two-year answers that name a filing (the other 4 of the 12 name none), 7 now pass, against 8 before: NVIDIA's "both years" is right, but its quote from the fiscal 2025 filing does not mention Mellanox. Neither count proves that a quote supports the answer (D44, `eval/results/quote_term_check_2026-11-27.txt`).
- **Type A is lower than on the development set** (0.50 against 0.97 at Level 3). In 3 of its 4 misses the answer text gives the right number, but the reply leaves its `value` field empty, and the score reads only that field. The rule was not changed after seeing the test results. Level 3's other 5 misses (all types): two refusals where the key passage was in none of the retrieved chunks, a rounded figure, one wrong figure, and one two-year question where both filings were judged "no" (D32).
- **Speed.** The median Level 3 question took 11.3 seconds (target: under 60). The slowest took 181 seconds, on an evening when Bedrock was slow (D31).
- **Small sample, agent-reviewed.** 6 type D questions and 3 per two-year answer kind. One question moves those scores by 17 to 33 points. One run per level. The questions were checked by AI agents.
- Retrieval alone on the test set (Level 2, 1024 dimensions, top 20 chunks, while the answer runs use 8) found the evidence for A, B, C and P every time, but for only 0.37 of type D and 0.27 of type R. That is the same pattern as on the development set. File: `eval/results/retrieval_2026-11-25_test.json`.

## The company profiles

The profile run and its checks are measured in `docs/checks/`: the themes in `theme-check.md` (295 of 303 judged fair), the named suppliers and customers in `party-check.md` (23 of 69 shown), and the ratio inputs and risk headings in `balance-sheet-check.md` and `risk-heading-check.md` (D50 to D52).

848 of 948 quotes were found in the filings. 96 risk-theme quotes are not exactly in the filing. They are still shown and never counted as checked. For 78 of them, a script found the filing's own words when it ignored capital letters, the last mark and page breaks. For the other 18 it found no match. The page says which. The author read the 8 themes that Claude flagged.

## Hidden natural-wording set, 1 Dec 2026 (AI router)

A separate session wrote 48 questions in natural, varied wording, 16 of each kind ("which companies", one company over two years, and other questions), and sealed them before the AI router's prompt existed (D60). The rules for scoring were written before the unseal (`specs/004-ai-router/measurement-rules.md`). Details: `docs/DECISIONS.md`, D69 (routing) and D70 (answers and the key check).

**Routing alone** (`eval/results/routing_2026-12-01_m5_ai.json`, `routing_2026-12-01_m5_keyword.json`): the AI router picked the right route for 43 of 48 questions, the keyword router for 18. Exact McNemar test: 28 questions right only with the AI router, 3 only with the keyword router, p = 4.6e-06. On the 50 old test questions the AI router picks the same route as the keyword router for all 50.

**Answers** (`eval/results/answers_2026-12-01_m5_compare.txt`), one run each, 95% Wilson intervals:

| Run | which companies | two years | other | All |
|---|---|---|---|---|
| Level 0 | not run | not run | not run | not run |
| Level 1 | not run | not run | not run | not run |
| Level 2 | 0 of 16 | 8 of 16 | 8 of 16 | 16 of 48 (0.22 to 0.47) |
| Level 3, keyword router | 1 of 16 | 8 of 16 | 8 of 16 | 17 of 48 (0.23 to 0.50) |
| Level 3, AI router | 8 of 16 | 11 of 16 | 8 of 16 | 27 of 48 (0.42 to 0.69) |
| Level 4 | not built yet | not built yet | not built yet | not built yet |

The AI router against the keyword router: 11 questions right only with the AI router, 1 only with the keyword router (p = 0.00635). All 12 differences came from a changed route, none from run noise. A "which companies" answer counts only with the exact list of companies.

**Each miss of the AI run, read one by one.** Key is the expected answer, got is the answer. Refusals count as wrong (rules, section 3).

| Question | Path | Key | Got | Note |
|---|---|---|---|---|
| `N-M-01` | many | CVX, F, JNJ, TSLA, XOM | CVX, F, TSLA, XOM | Missed J&J, whose only "lithium" is a medicine. Two blind teams split on this key, and three judges ruled it right |
| `N-M-02` | many | AMD, COST, F, INTC, PFE, WMT | AMD, COST, WMT | Missed three companies |
| `N-M-04` | many | CAT, INTC, JPM | JPM | Missed two companies |
| `N-M-05` | many | TSLA | none | The router named the two carmakers, so only Ford's and Tesla's filings were searched. The search missed Tesla's GDPR passage |
| `N-M-10` | many | CVX, JNJ, PG, XOM | CVX, JNJ, PG | Missed ExxonMobil |
| `N-M-11` | many | AMD, CVX, F, GOOGL, INTC, JNJ, JPM, PFE | the same without JPM | Missed JPMorgan. One of the four keys with two fair readings (Lockheed Martin's "fires"). Wrong under either reading |
| `N-M-12` | many | MSFT, NVDA | NVDA | Missed Microsoft's one "generative AI" sentence. A key with two fair readings (Apple). Wrong under either reading |
| `N-M-15` | many | CVX | none | Missed Chevron's ransomware passage |
| `N-T-02` | two years | both | only fiscal 2024 | Missed the fiscal 2025 mention |
| `N-T-08` | two years | only fiscal 2025 | neither | Missed the fiscal 2025 mention |
| `N-T-09` | two years | only fiscal 2024 | neither | Missed the fiscal 2024 mention. A key with two fair readings ("synthetic media" in fiscal 2025). Wrong under either reading |
| `N-T-11` | two years | both | only fiscal 2025 | Missed the fiscal 2024 mention |
| `N-T-15` | two years | only fiscal 2025 | neither | Missed the fiscal 2025 mention |
| `N-L-01` | many (route miss) | BA, INTC, JPM, LMT, XOM | BA, INTC, LMT | The router dropped "each of their two latest" and searched one filing per company. No path exists for many companies across two years |
| `N-L-03` | Level 2 | a change of USD -3,674 million | refused | The capital spending figures were not in the retrieved passages |
| `N-L-05` | Level 2 | no | refused | The reply says "No, ... do not mention lithium", which is the key, but the tool marked it as a refusal, so it counts as wrong. The model set the refusal flag itself, as the answer prompt asks when the excerpts do not hold the answer, and 8 excerpts cannot show that a filing never says a word (D81) |
| `N-L-07` | Level 2 | a change of -5,000 employees | refused | The headcount was not in the retrieved passages |
| `N-L-10` | Level 2 | PricewaterhouseCoopers LLP | refused | The auditor's name was not in the retrieved passages |
| `N-L-12` | Level 2 (fallback) | GOOGL | AMD | The router asked for many companies over two years, which does not fit, so code fell back to Level 2. The answer named a wrong company |
| `N-L-14` | Level 2 (fallback) | CVX, XOM | XOM | The same fallback. Missed Chevron |
| `N-L-15` | many (route miss) | AAPL, F, INTC, NVDA | AAPL | The router dropped "last two" and searched one filing per company |

What the misses show:
- **Missed mentions, not invented ones.** 16 answers left out a company or a year that the key holds, and 1 named a wrong company (`N-L-12`). One sentence in a long filing is easy for a search by meaning to miss [inference].
- **The missing path.** Four misses (`N-L-01`, `N-L-12`, `N-L-14`, `N-L-15`) ask about many companies across two years, which Level 3 cannot do (D69).
- **Refusals on Level 2-kind questions.** 3 of the 4 refusals are figures or names the search did not bring back. The fourth (`N-L-05`) is a right "no" that counts as a refusal. The refusal itself was honest (D81).

**The answer keys** were checked after the runs, at the owner's request (`eval/results/key_check_2026-12-02/`, D70). Two blind agent teams, three judges for each doubtful key and an audit of all 48 keys found none wrong. Four keys allow two fair readings: `N-M-11`, `N-M-12`, `N-M-16` and `N-T-09`. They stay as written, because a key never changes after the unseal (rules, section 5). No run gave the other reading's answer. If either reading were accepted, no score would change. Under the other reading alone, the AI router would lose `N-M-16`, where it gave the key's answer, and get 26 of 48. No comparison changes either way. Without those four questions the scores are 26 of 44 (AI router), 17 of 44 (keyword router) and 16 of 44 (Level 2). The owner checked 8 keys and agreed with all 8.

**Limits of this set.** Agents wrote and checked the questions and keys. Most keys rest on an exact word search, so the set measures "does the filing mention X" questions best. One run per setup.

## Level 4 on 48 hidden questions, 3 Dec 2026

This is the test that Level 4 was built for: 12 questions of each kind, in natural wording (`eval/results/m6_t11_2026-12-03/compare.md`). The questions were new to the levels. The search was not tuned yet.

| Level | All | "Which companies" | Many companies, two years | One company, two years | Other questions |
|---|---|---|---|---|---|
| Level 0 | not run | not run | not run | not run | not run |
| Level 1 | not run | not run | not run | not run | not run |
| Level 2 | 10 of 48 | 0 of 12 | 0 of 12 | 5 of 12 | 5 of 12 |
| Level 3 | 25 of 48 | 9 of 12 | 1 of 12 | 9 of 12 | 6 of 12 |
| Level 4 | 28 of 48 | 7 of 12 | 3 of 12 | 12 of 12 | 6 of 12 |

Level 4 is better than Level 2, and it did not clearly beat Level 3 (6 won, 3 lost, p = 0.51). It failed its own pass rule, which asked for more right answers than Level 3 on the 36 questions without the many-companies two-year kind, and a small p. It got 25 and Level 3 got 24. With a later fix of the scoring, Level 4 got 29, Level 3 26 and Level 2 13.

## Search test, 4 Dec 2026

The search picks the passages of a report that the AI reads before it answers. Three versions were compared on 40 hidden questions about one company. The README gives the main table.

| Name here | Name in the result files | What it does |
|---|---|---|
| Standard search, 8 passages | `today` | Looks for passages by meaning and by keywords, and sends the best 8. This was the live search until 5 Dec 2026. |
| Standard search, more passages | `today24` | The same search. It sends up to 24,000 characters instead of about 14,500. |
| Multi-size search, more passages | `new24` | Cuts each report into passages of three sizes and searches all of them. It also sends up to 24,000 characters. |

**How one was chosen.** The rules were written before the questions were opened. Each version had to find the needed text for at least 2 more questions than the one before. The standard search with more passages found 39, against 37. The multi-size search found 40. It could not find 2 more, because only one was left to find.

**What the test does not show:**

- Whether the AI answers better with more passages. 26 of 27 answers against 24 is no clear difference (p = 0.5).
- Whether the multi-size search is better. On 88 older questions it found the text for 79, against 72 for the standard search with about as much text. Those questions follow fixed patterns, and they did not decide anything.
- How fast the multi-size search can be. It was timed as an early version, on other questions and on a smaller database server than the standard search. Most of its 0.5 seconds is a part that was never sped up.
- How long the AI takes to write the answer with each search.

A larger test could settle the second point: [FUTURE_IDEAS.md](FUTURE_IDEAS.md#a-larger-test-of-the-search). The rules and all results: [confirm.md](../specs/007-search-tuning/confirm.md), `eval/results/m8_final_2026-12-04/`.

## All five levels on the same questions, 5 Dec 2026

Every level answered the same 52 hidden questions, each about one company and one of its reports, with the same answer keys, scoring and AI model (`eval/results/m8_level0_2026-12-05/table.txt`). "Level 2, 8 passages" is the search that was live until 5 Dec 2026, with answers saved one day earlier, so its time was not measured. "Level 2" sends more text, as the search test chose. Each question was answered at all levels before the next one, so a slow hour of the AI service hit every level. Level 0 was asked again later that day, because its first instructions contradicted each other. So its time does not compare.

**The 40 questions that decide**, about 6 companies. Right answers count the 27 facts and numbers, and the 8 of 13 explanations on which the AI graders agree for every level. Refusals, cost and time count all 40:

| Level | Facts and numbers right | Explanations right | Refused | Cost of an answer | Time, median | Time, slowest | AI calls |
|---|---|---|---|---|---|---|---|
| Level 0 | 4 of 27 | 1 of 8 | 29 | USD 0.0003 | 1.6 seconds | 5.1 seconds | 1.0 |
| Level 1 | 22 of 27 | 7 of 8 | 4 | USD 0.0026 | 3.6 seconds | 16.2 seconds | 1.0 |
| Level 2, 8 passages | 24 of 27 | 7 of 8 | 3 | USD 0.0027 | not measured | not measured | 1.0 |
| Level 2 | 26 of 27 | 7 of 8 | 1 | USD 0.0041 | 3.8 seconds | 13.3 seconds | 1.0 |
| Level 3 | 26 of 27 | 7 of 8 | 1 | USD 0.0047 | 4.7 seconds | 15.2 seconds | 2.0 |
| Level 4 | 26 of 27 | 8 of 8 | 1 | USD 0.0050 | 5.2 seconds | 19.4 seconds | 2.0 |

**The 12 questions about 4 new companies** decide nothing. 8 facts and numbers and 3 of 4 explanations could be marked for every level:

| Level | Facts and numbers right | Explanations right | Refused | Cost of an answer | Time, median | Time, slowest | AI calls |
|---|---|---|---|---|---|---|---|
| Level 0 | 2 of 8 | 1 of 3 | 6 | USD 0.0003 | 1.5 seconds | 2.0 seconds | 1.0 |
| Level 1 | 8 of 8 | 2 of 3 | 0 | USD 0.0027 | 2.8 seconds | 5.2 seconds | 1.0 |
| Level 2, 8 passages | 8 of 8 | 2 of 3 | 0 | USD 0.0027 | not measured | not measured | 1.0 |
| Level 2 | 8 of 8 | 3 of 3 | 0 | USD 0.0043 | 3.2 seconds | 6.5 seconds | 1.0 |
| Level 3 | 8 of 8 | 3 of 3 | 0 | USD 0.0049 | 4.1 seconds | 5.7 seconds | 2.0 |
| Level 4 | 8 of 8 | 3 of 3 | 0 | USD 0.0051 | 4.2 seconds | 5.9 seconds | 2.0 |

**What it shows:**

- **The AI needs the search.** Level 1 won 25 and lost 1 of 35 against Level 0 (p = 8e-07). Level 0 refused 29 of the 40 questions, and gave 4 wrong answers among the 35 marked ones. In 12 of its 29 refusals it still named missing text. Even if it had answered all 12 right, it would have at most 17 of 35, still below Level 1's 29.
- **Keywords and filters: no clear difference.** With the same 8 passages, Level 2 won 4 and lost 2 against Level 1 (p = 0.69).
- **Levels 3 and 4 show no harm and no clear gain here.** Their router sent all 40 questions down Level 2's own path. The answers then differed from Level 2 for 0 and 1 of 35, which is noise. They cost USD 0.0006 and 0.0009 more for an answer, and take about a second longer.

**What it does not show:**

- What Levels 3 and 4 are for. All questions are about one report of one company. "Which companies" and two-year questions are tested later, at all five levels.
- A fresh test of Level 2's amount of text. It was chosen on these questions.
- What the AI knows in general. All questions are about reports of 2025 and 2026, which may be newer than its training.
- How much answers change by themselves. Level 2 answered the questions twice, and 0 of 35 answers changed between right and wrong, but that is only one repeat.

The design and its limits: [levels.md](../specs/007-search-tuning/levels.md).

## Level 4's new judge, 7 Dec 2026

In Level 4, an AI model judges each report on its own. It often refused a report for a condition about another year or another company, which code already checks. The new judge is told that it sees one report only. A tiny test on 3 Dec 2026 showed the cause first (D89). The rules were written before the new questions were opened (`specs/006-judge-fix/measurement-rules.md`).

**On 23 new hidden questions** (24 written, one left out after the owner's checks), every level answered every question, with the same answer keys, scoring and AI model (`eval/results/m7_levels_new_set_2026-12-07.txt`). The run came after the search was tuned on 4 Dec 2026, and after three smaller changes: on 5 Dec 2026, after that day's test, the companies and years of a question are read more exactly (PR #188); on 6 Dec 2026, the keyword search's word list lost 11 words (D119), and Level 2 searches every company when a company is only the topic of a question (D121). So Levels 2 to 4 here did not run the exact search of the 4 Dec and 5 Dec tests. Level 1 searches by meaning only, which none of these changes touches. The right answers of each level:

| Level | All | Many companies | Many companies, two years | One company (numbers) |
|---|---|---|---|---|
| Level 0 | 1 of 23 | 1 of 8 | 0 of 12 | 0 of 3 |
| Level 1 | 3 of 23 | 1 of 8 | 0 of 12 | 2 of 3 |
| Level 2, 8 passages | 2 of 23 | 0 of 8 | 0 of 12 | 2 of 3 |
| Level 2 | 2 of 23 | 0 of 8 | 0 of 12 | 2 of 3 |
| Level 3 | 7 of 23 | 4 of 8 | 1 of 12 | 2 of 3 |
| Level 4, old judge | 11 of 23 | 6 of 8 | 3 of 12 | 2 of 3 |
| Level 4, new judge | 15 of 23 | 7 of 8 | 6 of 12 | 2 of 3 |

The "All" column is the sum of the other three [computed by a script from the file].

The cost of an answer, median, from the same file:

| Level | Many companies | Many companies, two years | One company (numbers) |
|---|---|---|---|
| Level 0 | USD 0.0004 | USD 0.0004 | USD 0.0003 |
| Level 1 | USD 0.0023 | USD 0.0025 | USD 0.0030 |
| Level 2, 8 passages | USD 0.0028 | USD 0.0028 | USD 0.0030 |
| Level 2 | USD 0.0028 | USD 0.0028 | USD 0.0046 |
| Level 3 | USD 0.0285 | USD 0.0036 | USD 0.0052 |
| Level 4, old judge | USD 0.0356 | USD 0.0662 | USD 0.0055 |
| Level 4, new judge | USD 0.0359 | USD 0.0667 | USD 0.0055 |

Level 4 with the new judge against Level 3, kind by kind: on many companies, only Level 4 got 3 right and only Level 3 got 0 (p = 0.25). On many companies over two years, it was 5 and 0 (p = 0.0625). Both are "no clear difference" under the rules' limit of 0.025. Level 3 has no path for questions about many companies over two years, so a win there is expected.

**What it shows:**

- **The new judge did not do worse.** On the 20 questions about many companies, it got 13 right and the old judge 9. Only the new judge got 4 right, and only the old one 0 (exact McNemar p = 0.125). That is no clear difference, and luck alone meets this pass rule 26 to 33 percent of the time (`eval/results/m7_new_set_2026-12-07.txt`).
- **No harm seen on the older questions.** Of 98 older questions, both judges sent 54 down a per-report path. The rules, set before the run, count only these. On them, the new judge won 7 and lost 4. The old judge's right answers minus the new judge's came to -3 in total and at most +2 on any kind, within the allowance of 2 that the rules set before. On the other 44, shown apart, the new judge got 33 right and the old one 34 (`eval/results/m7_harm_2026-12-07.txt`). A pass shows "no harm seen", not "no harm": a judge that loses 5 percent of its answers would still pass about 5 to 7 times in 10.
- **The cost stays inside the limit.** On the new questions, the most one question cost was USD 0.128 with either judge. On the older ones it was USD 0.104 with the new judge and USD 0.102 with the old one. The limit is USD 0.25.

So the new judge is Level 4's default since 7 Dec 2026, because the rules made it the default when all three checks passed. It reaches the live demo at its next update. The old judge stays available by name, so its results can be run again (D128).

**What it does not show:**

- That the new judge is better. The difference can be luck.
- How the levels compare on the 146 older questions. Many of them shaped the search and Level 4, so they are no fresh test (D127 gives the counts, and `eval/results/m7_levels_older_2026-12-07.txt` gives them by kind, and the table in [Older tests of the harder questions](#older-tests-of-the-harder-questions) shows the totals).
- How much answers change by themselves. Each setup answered once.

The decisions: D125, D127 and D128 in [DECISIONS.md](DECISIONS.md).

## A stricter judge, 8 Dec 2026

M9 (D131, D132, `specs/014-judge-year-check/`) tried a stricter judge, `m9`. It is told to say yes to an event only if the report states that it was completed in the report's own fiscal year, not planned, pending or in another year. A mention still counts for questions about mentions. Only Level 4 with this judge ran. Every other row is its saved run of 6 and 7 Dec 2026, with the same questions, answer keys, scoring and AI model. The pass rule was fixed before the runs.

**Practice, the 48 M6 questions** (`eval/results/m9_practice_2026-12-08.txt`). The judge was written after reading this set's wrong answers, so this is no fresh test. It passed the rule set before the run: 19 against 16 exact list answers, 5 against 12 company errors (a company listed wrongly or missed), and 21 against 21 right on the other questions. Overall it got 40 of 48 right, against 37 for today's judge, with a mean F1 of 0.967 against 0.922 on the 24 list questions.

**Final, the 23 M7 questions** (`eval/results/m9_final_2026-12-08.txt`, M7-L-01 left out as in D124):

| Level | Exact, all 23 | Exact, 20 lists | Exact, 3 numbers | Mean F1, 20 lists | Company errors |
|---|---|---|---|---|---|
| Level 0 | 1 | 1 | 0 | 0.086 | 67 |
| Level 1 | 3 | 1 | 2 | 0.252 | 61 |
| Level 2 | 2 | 0 | 2 | 0.224 | 61 |
| Level 2, 8 passages | 2 | 0 | 2 | 0.240 | 61 |
| Level 3 | 7 | 5 | 2 | 0.473 | 40 |
| Level 4, old judge | 11 | 9 | 2 | 0.747 | 23 |
| Level 4, today's judge | 15 | 13 | 2 | 0.906 | 12 |
| Level 4, stricter judge | 12 | 10 | 2 | 0.842 | 19 |

On the 20 list questions, none was right only with the stricter judge, and 3 were right only with today's judge (exact McNemar p = 0.25). Under the rules that reads "worse", though p = 0.25 can still be luck. So the stricter judge is not used, and today's judge stays the default. This is a negative result.

Today's judge against Level 3 on the same 23 questions (7 Dec 2026, moved here from the README's older table): there was no clear difference on either kind of question about many companies. It was 7 against 4 on 8 questions, and 6 against 1 on 12 questions over two years. Level 3 has no path for the second kind, so Level 4's lead there is expected.

**Limits.** One run per side, and 20 list questions are few. The 8 Dec re-read of the logs that led to this judge also listed this set's wrong answers, so neither set was unseen. The other levels ran a day earlier. The two runs cost USD 2.5278 in all (USD 1.3328 and USD 1.1950) [computed from the logs], under the owner's ceiling of USD 4.50.

## Older tests of the harder questions

Moved from the README on 8 Dec 2026, where the 23-question test above now stands alone. Three of these tests ran before the search was tuned on 4 Dec 2026. The first row repeats their 146 questions on the tuned search, with Level 4 on the old judge. The search and Level 4 were shaped on many of those questions, so that row is no fresh test and does not show that any level is better.

| Test | Level 0 | Level 1 | Level 2 (hybrid search: meaning and keywords) | Level 3 | Level 4 |
|---|---|---|---|---|---|
| The three older tests' 146 questions again, on the tuned search (6 and 7 Dec 2026) | 6 of 146 | 58 of 146 | 62 of 146 | 94 of 146 | 106 of 146 with the old judge |
| 48 questions, 12 of each of 4 kinds (3 Dec 2026, before tuning) | not run | not run | 10 of 48 | 25 of 48 | 28 of 48 |
| 48 questions in natural wording (1 Dec 2026, before tuning) | not run | not run | 16 of 48 | 27 of 48, and 17 of 48 with fixed rules | not built yet |
| 50 questions (25 Nov 2026, before tuning) | 0 of 50, not a fair test | 24 of 50 | 29 of 50 | 42 of 50, with fixed rules | not built yet |

- In the three older tests, Levels 3 and 4 did much better than Level 2, apart from Level 3 with fixed rules on 1 Dec. Level 4 did not clearly beat Level 3. 28 against 25 can be luck. With a later fix of the scoring, the 3 Dec scores are 13, 26 and 29 for Levels 2, 3 and 4.
- An AI model that picks the path did better than fixed rules, by more than chance would give.
- In the oldest test, Level 0's instructions contradicted each other, so its 0 does not count. That test's "which companies" and two-year questions used the wordings that the old fixed rules match.

In full: [the 146 questions again, by kind](../eval/results/m7_levels_older_2026-12-07.txt) and [Level 4 on 48 hidden questions, 3 Dec 2026](#level-4-on-48-hidden-questions-3-dec-2026).

## What more companies would cost

The tool covers 20 companies. This is the cost of the AI calls for more, calculated from saved runs and not tested (`eval/results/m8_levels_2026-12-05/cost_by_size.py`):

| AI cost | 20 companies | 500 companies | 5,000 companies |
|---|---|---|---|
| Adding the companies, once, with two yearly reports each | USD 0.61 | USD 15 | USD 150 |
| A question about one company and one report (Level 2) | USD 0.004 | USD 0.004 | USD 0.004 |
| A "which companies" question (Level 3) | USD 0.06 | USD 1.70 | USD 17 |
| The time of that question | 40 seconds | 18 minutes | 3.1 hours |

- **Adding companies** means reading each report once, to make it searchable and to write its risk themes. The check of the themes by another AI (Claude) is not included.
- **A question about one report of one company** searches that company only. So 1,000 such questions cost about USD 4 at Level 2, with any number of companies. A question about one company over two years costs about USD 0.007 at Level 3. Finding the passages in a larger database may take longer.
- **A "which companies" question** is different: the tool searches one report of each company, one by one, and the AI judges the passages it finds. After a "no", the tool searches a report once more. Its limit of 30 calls now skips some of these repeat searches. For more than 20 companies, the table counts them all. The tool has safety limits that stop such a question long before 500 companies. With so many, a cheap keyword search would first have to pick the companies to look at. That is not built.
- **The server is not included.** It costs about USD 7 a month for about 20 hours of use now, without AI calls. A larger database needs more disk and memory, which has not been priced.

## Appendix: the judges of Level 4

Level 4 searches each company's report on its own. An AI model, the judge, then reads what the search found in that one report and decides whether the report says what the question asks about. A quote check confirms that the judge's quote is really in the report. Three judges were tried:

- **First judge (3 Dec).** Level 4's judge since Level 4 was built, first measured on 3 Dec 2026 (D88). It got the question as asked. It often said no to a report because of a condition about another year or another company, which it cannot see in one report.
- **Single-filing judge (used now).** It is also told that it sees one report only, so it decides only whether that report mentions the topic. Code checks the years and companies. It has been Level 4's judge since 7 Dec 2026 (D128).
- **Strict date-and-status judge (tested 8 Dec, not used).** It is also told to say yes to an event only if the report states that it was completed in the report's own fiscal year, not planned, pending or in another year. A plain mention still counts for questions about mentions. It did better on the practice questions it was written from, but worse on the 23 hidden questions, so it is not used (D132).

On the same 23 hidden questions (`eval/results/m9_final_scores_2026-12-08.txt`), with the first two judges' runs of 6 and 7 Dec 2026 and the strict judge's run of 8 Dec. The score gives each list its F1, from 0 to 1, and each number 1 or 0, so the most is 23:

| Judge | Score out of 23 | Exact, all 23 | Exact, 20 lists |
|---|---|---|---|
| First judge (3 Dec) | 16.9 | 11 | 9 |
| Single-filing judge (used now) | 20.1 | 15 | 13 |
| Strict date-and-status judge (tested 8 Dec, not used) | 18.8 | 12 | 10 |

The same file gives the score of every other level: Level 0 1.7, Level 1 7.0, Level 2 6.5 (6.8 with 8 passages) and Level 3 11.5. Each judge answered once, and 23 questions are few, so a gap of a point or two can be luck.

