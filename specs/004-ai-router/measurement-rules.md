# Measurement rules for M5 (task S7c)

Written before the unseal, on 1 Dec 2026, so that no rule can be bent after anyone sees a result. A change after the unseal needs the owner's yes and is reported next to the result it would change. `tests/test_m5_measurement_rules.py` pins the main thresholds.

The runs: routing with each router on the 48 sealed questions (S8), and answers on the same 48 at Level 2, at Level 3 with the keyword router, and at Level 3 with the AI router (S9).

## 1. A correct route

A route counts as correct only when no fallback was used (research R3, spec FR-003). A fallback is always a miss, even when it led to the right path. The report also gives the number of fallbacks that still took the right path, so a reader can see what this rule costs the AI router. The keyword router has no fallback: its "no multi-filing wording" result is a normal choice, scored like any other.

**The expected route.** It is computed from the question's `expected_path`, `expected_tickers` and `expected_fiscal_years`, with the filings table, and with refusal years from `extract_filters` on the question text, as the AI router does:
- **"many" or "two_years":** `build_route` is called with those fields. build_route's result is the expected route, including its path. So a "many" label with two years gives the Level 2 path, and a year no filing holds gives "outside", as for both routers.
- **"two_years" with `expected_fiscal_years` empty:** the expected years are the company's years if it holds exactly two filings with different years (research R2). If it does not, the label cannot be built, and the question is reported as disputed (section 5).
- **A label `build_route` cannot build at all** (for example "two_years" with two companies) is reported as disputed, and both routers are scored on it as written.

**When a route is correct:**
- **Expected path "many", "two_years" or "outside":** the route's path and its filings (`accessions`) are the same as the expected route's. A different list of companies that gives the same filings still counts as correct.
- **Expected path "level2":** the route's path is "level2". Its companies and years are not compared, because the Level 2 path uses its own filters (research R10).
- **A refusal ("outside") on a question whose expected path is not "outside"** is a miss, and is also counted apart, because the two routers decide refusals in different ways (D59).

**A change from the spec, marked here.** This differs from spec SC-001 and research R8, which say path, companies and years. These rules compare the filings instead of the companies and years, and the path alone on the Level 2 path. That is what each route actually searches, so a harmless difference in how companies or years are written does not count as a miss. So a miss is always a route that searches different filings.

The scores are counts per kind (16 each) and in all (48), for each router, with a table of expected path against chosen path. Missed routes, fallbacks and refusals each get their own count.

## 2. Measured better

The AI router counts as **measured better**, so that it becomes the default (S11) and the README may say "agentic RAG" (research R11), only when all three hold:

1. **SC-001, routing.** The S8 routing score decides SC-001: the AI router's route is correct for at least 44 of 48 questions, and for more questions than the keyword router. Routing is also scored again from the route steps of the S9 runs. That second score shows whether the router chose the same path twice. It is reported, but it does not decide.

   **Revised after the S8 result** (1 Dec 2026, the owner's yes: "Yes, revise SC-001 that way", D69). The AI router's route was correct for 43 of 48 questions, so SC-001 failed as written above. Claude chose the bar of 44 in the stage 1 spec, and no data or standard set it. After seeing the result, the owner removed the absolute bar, and nothing replaced it. The comparison with the keyword router stays, made stricter by a test. SC-001 now holds when the AI router's route is correct for more questions than the keyword router's, the exact two-sided McNemar test (below) gives p below 0.05, and SC-003 passes. SC-003 is already its own criterion, so naming it here adds no new hurdle. Beating the keyword router was close to certain, because it fails two of the three kinds by design. The result: 43 of 48 against 18 of 48, p = 4.6e-06, SC-003 passed. So SC-001 passes as revised, and it failed as written. Both are reported. SC-002 and SC-003 are not changed.
2. **SC-002, answers.** The raw counts decide: Level 3 with the AI router answers at least as many of the 48 correctly as Level 3 with the keyword router, and more of the "many" and "two_years" kinds together. The split into "the route changed" and "run noise" (section 4) is reported next to the counts, but it does not change them.
3. **SC-003, no regression**, in the spec's words: on the 50 old test questions, no question that took the Level 2 path is sent down a per-filing path, and all 18 per-filing questions keep their path. This uses the AI router's routes only and needs no answer run. Any other difference from the keyword router's full routes (`tests/fixtures/keyword_routes.json`) is reported, not counted as a failure. If the owner agrees, the questions that differ are rerun at Level 3 with the AI router, and the result is reported next to the M2 log.

If any of the three fails, **the default stays** the keyword router, the README reports the result as a negative result, and it does not say "agentic RAG".

**Level 2 has no vote in the decision**, which chooses between the two routers. But its result on the same 48 questions is reported next to both Level 3 runs. If Level 3 with the chosen router answers fewer of the 48 correctly than Level 2, the README says so plainly: on these questions, Level 3 did worse than Level 2.

**How sure we can be.** With 16 questions per kind, one question moves a share by about 6 points. So every share is given with its 95% Wilson interval, and every comparison of two runs on the same questions with an exact McNemar test: a two-sided binomial test on the questions where the two runs differ. With 5 or fewer such questions, p can never be below 0.05, so the test cannot show a difference at all, and the report says so. If the counts favour the AI router but p is 0.05 or more, the README says it was better on these 48 questions but **not shown to be more than chance**. The decision above still uses the counts, as written, so the rule does not depend on a test chosen after the results.

## 3. Answers

Answers are scored with `scripts/score_answers.py`, with each question's `answer_kind` (number, change, text, choice, terms or set). A refusal counts as wrong, as in M2. The scorer's tests for the new question shapes (task S7d) are written before any paid answer run. A scoring bug found later is fixed for all three runs at once and reported.

**Choice answers (added after the unseal, with the owner's yes: "Yes, approve the hybrid, fix all", D66).** The M5 two-year and yes or no questions list no options, so Level 2 answers them in free text, while Level 3's two-year path writes the exact option in code. A reader that knows only the option words would favour whichever router sends more questions to the two-year path. So:
- an answer that is exactly one option is taken as it is
- any other answer is read by one grader call (`src/procrisk/choice_grader.py`), which sees the question, the options and the answer, never the key or the run, and names one option or "unclear"
- the same grader and prompt serve all three runs
- the grader counts only if it agrees with the check set on at least 95% of the items, measured before any M5 answer run
- the report gives, for each run, how many choice answers were exact, read by the grader, unclear or not valid, and lists every grader decision

## 4. Run noise

Model replies vary from run to run even at temperature 0 (D26). So each difference between the two Level 3 runs is put into one of two groups:
- **the route changed:** the two routers chose different routes
- **run noise:** the same route, but a different answer

Both groups are reported with the raw counts. Disputed questions may be rerun with the owner's yes (S9).

## 5. Disputed labels

The sealed questions and their keys were written and checked by AI agents (`needs_review`). After the unseal, every miss is read one by one, as in D32. A key or label that looks wrong is reported in `docs/EVALUATION.md` as **disputed**, with the reason. It is scored as written and never changed after the unseal.

## 6. Speed and cost (SC-005)

From the route steps of the S9 runs: the median router time and the median router cost per question, the total cost of each run, and the median time per question. SC-005 passes when the router adds under 5 seconds to the median question and under USD 0.001 to its median cost. It is reported as passed or failed, and it does not decide the default. The keyword and AI runs are made back to back, because Bedrock's speed changes from one evening to the next (D31).
