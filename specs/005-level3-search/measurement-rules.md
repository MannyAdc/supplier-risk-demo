# Measurement rules for M6 (task T8)

**Naming (D74).** Level 4 is M6's version. Level 3 is the AI router as frozen in M5. Where `spec.md` says "M6's Level 3", it means Level 4.

These rules were written before the unseal of the M6 set (research R8), while `eval/test_set_m6_seal.json` said `"unsealed": false`. They are not changed after the unseal without the owner's yes, and any change is recorded in `docs/DECISIONS.md` with the reason. They cover tasks T9 to T12. Every tool that decides a result was written and tested before the unseal too, so no counting rule is set after the results exist.

## 1. The runs

- **Development run (T9).** Level 4 on development questions only, never on the M6 set: 6 questions of the development set and the 2 new-path questions in `eval/questions_m6_dev.jsonl` (D83). It checks that the code runs and gives the first real times and costs. It decides nothing. After it, code changes only to fix an error (a crash, a wrong log or a wrong cost), never to improve an answer, so the development questions cannot shape Level 4 toward any topic (PR #153 review).
- **Sources written after the seal.** The freeze's wording check reads every tracked question, so also development questions written after the seal, such as `eval/questions_m6_dev.jsonl`. A sealed question cannot copy them. A flag caused only by such a file is reported by ID and is not a leak.
- **The three runs on the M6 set (T11),** back to back on the same day, after the freeze (T10) and the owner's key check (section 7):
  - Level 4: `scripts/run_level4.py --m6-set`
  - Level 3, AI router, as frozen in M5: `scripts/run_answers_m6.py --level 3 --router ai --m6-set --max-calls 1488`
  - Level 2: `scripts/run_answers_m6.py --level 2 --m6-set`

  `--max-calls 1488` is 48 questions at the AI router's worst case of 31 calls each. It is the wrapper's default too, because `run_answers.py`'s default of 150 would stop a Level 3 run partway.
- **Which run counts.** The first complete set of three back-to-back runs is the result. If a run stops at an error, all three run again, with the owner's yes, as in M5 (D70). No run is repeated after a complete set, and each log is graded once: `scripts/grade_choices.py` refuses a log that already has a grades file.
- **The wrapper.** `scripts/run_answers_m6.py` adds `--m6-set` to the frozen `scripts/run_answers.py` and runs its own code unchanged. That file's hash is in the top-level `files` section of `eval/level3_freeze.json`, and it still holds.
- **The freeze (T10)** adds an M6 section to `eval/level3_freeze.json`. Besides Level 4's own files and the router prompt, it hashes every file on the measured path of the baselines and every tool that decides a result: `run_answers_m6.py`, `src/procrisk/testset.py`, `scripts/score_answers.py`, `scripts/grade_choices.py`, `scripts/compare_m6_runs.py`, `scripts/sc005_m6.py` and `scripts/harm_check_m6.py`.
- **The harm check (T12):** Level 4 on the M5 set and on the 50 old test questions (section 6).
- Each paid run needs the owner's yes on its dry-run cost (AGENTS.md rule 6). One attempt per call.
- The question vectors of the M6 set come from `scripts/eval_retrieval.py --m6-set`, a paid embedding run with the same rule. That script has no dry run for a set (`--dry-run` goes only with `--vectors-only` and a development file), so the owner approves a cost worked out by hand, as in M5 (D68): 48 questions, 2 vector sizes, about 4 characters a token (D86).
- Before any paid run on the set, the scorer and the comparison run free on made-up replies over all 48 keys, so that a key shape the tools cannot read stops nothing later (D86).

## 2. The criteria

Every comparison of two runs on the same questions gets an exact two-sided McNemar test on the questions that only one run answers correctly. Shares get a 95% Wilson interval. `scripts/compare_m6_runs.py` prints SC-001, SC-002 and SC-004.

- **SC-001, the word search.** On the 36 questions of the kinds `many`, `two_years` and `level2`, Level 4 answers more questions correctly than Level 3, and the exact McNemar p is below 0.05. Both must hold. The 12 `many_two_years` questions are left out, because Level 3 has no path for them. If SC-001 fails, it is reported as a negative result.
- **SC-002, the new path.** On the 12 `many_two_years` questions, Level 4 answers more correctly than Level 3. The raw counts decide, and an equal count fails. Level 3 sends these questions the Level 2 way, so the Level 2 run on them is shown next to it. With 12 questions, a McNemar p is printed but does not decide.
- **SC-003, no harm.** See section 6. Its tool is `scripts/harm_check_m6.py`.
- **SC-004, cost.** No question of any run on the M6 set costs more than the question limit: at most USD 0.25. The limit lets a question reach USD 0.25 but not pass it, so "under the cap" in `spec.md` means at most USD 0.25. A Level 4 or Level 3 record gives its `cost_usd`. A Level 2 record has none, so it is priced from its tokens at `config/prices.json`, at the price of its own model. The median cost and the median time per question are reported for each run, Level 4 against Level 3.
- **SC-005, passages not retrieved.** `scripts/sc005_m6.py` counts it, with the matcher of `analysis/loss_analysis.py` unchanged: each evidence filing of a question on a per-filing path is "judged yes", "retrieved, judged no", "not retrieved" or "filing not searched". For Level 4, the chunks the judge saw include the word-search hits and the second search. The rate is "not retrieved" over the searched evidence filings. On the M5 AI router run, the tool gives `analysis.md` section 2's figures exactly: judged yes 68, not retrieved 15 with research and 3 without, not searched 9, retrieved but judged no 3, so 18 of 89 [tested, 2 Dec 2026]. SC-005 holds when Level 4's rate is lower than Level 3's on the questions that both runs took on a per-filing path. Each run's rate on all its own per-filing questions is shown too, and does not decide. The rate per searched filing is used, not a share of all losses (`spec.md`).
- **The README claim** (the owner's decision 6 in `plan.md`) is made only if SC-001 and SC-002 both pass, and it shows the agent-team upper bound next to it.

## 3. Answers

- `scripts/score_answers.py` decides each answer, as for M5. A refusal or a reply in the wrong form is wrong.
- **Choice answers** are read only through the hybrid grader (D66, `scripts/grade_choices.py --m6-set`). An answer that is exactly one option needs no call. A choice question with no grade stops the comparison.
- **A checked "no"** (Level 4 only, D81) has `checked_no` true. For a yes or no question the grader reads it, as any free-text answer. For every other kind it is wrong.
- **Sets.** The companies the reply lists, mapped to tickers, must equal the key exactly.
  - On the new path, the reply lists only the companies that fit. A company in `not_decided` (a filing was unclear or not searched) is not listed, so a key company left there makes the answer wrong. A company in `not_compared` (it holds only one of the two years) is never in the key (`writer-format.md`).
- **Quotes.** The quote check proves a quote exists in the filing, not that it supports the answer. It is reported, and it decides nothing.
  - On the new path, each listed company needs a passing quote from each year the relation says "yes" for: both years for `both`, the older year for `older_only`, the newer year for `newer_only`, and one of the two years for `either`. A "no" year needs no quote, because no passage shows that something is missing (D78's note for T8). A company with no filing for a named year has no quote for it, so the answer is "unsupported".
  - The stricter check, that the quote also holds the asked term, applies only to keys built from one pattern. An M6 key without a pattern is counted as "no pattern".

## 4. The question reported apart

Every result on the M6 set is given twice: for all 48 questions, and without `M6-L-12`, a kept question that shares a topic with the questions that leaked before the seal (D73). SC-001 is then on 35 questions and SC-002 stays on 12. A criterion counts as passed only when it passes both with and without M6-L-12. If it passes only one way, the tools say "failed (passed only with or without M6-L-12)", and no claim rests on it. This way, leaving the question out can never turn a fail into a pass.

## 5. Route changed or same route

Each question where Level 4 and Level 3 differ is "route changed" (another path, or other filings off the Level 2 path) or "same route" (the same path and filings). On the same route, the answers can differ because the search inside a filing changed or because a model reply varies from run to run. These runs cannot tell those two apart. The split is reported, and it decides nothing.

## 6. The harm check (SC-003)

- **On the M5 set,** Level 4 is compared with the M5 AI router run (`eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl`, D70), kind by kind, with the M5 set's grades for the M5 run and new grades for the Level 4 run.
- **On the 50 old test questions,** Level 4 is compared with the M2 Level 3 test log (`eval/runs/20261125_2316_level3_deepseek.v3.2_test.jsonl`), type by type, with M2's scoring rules and no grader (D66). That log stands in for M5 (`plan.md`, the owner's choice "A then").
- `scripts/harm_check_m6.py` does both. On each baseline compared with itself, it gives 27 of 48 on the M5 set and 42 of 50 on the old questions, with no loss [tested, 2 Dec 2026].
- **The rule.** SC-003 says "by more than run noise as measured in M5". In M5, the two Level 3 runs kept the same route on 18 of 48 questions, and 0 of the 18 went from right to wrong or back (D70) [tested: the two M5 run logs, 2 Dec 2026]. So the measured noise is 0, and the rule allows no loss: SC-003 fails for a set when Level 4 gets fewer right answers than its baseline on any kind. SC-003 holds only when it holds on both sets.
- **What this rule cannot show.** 0 of 18 is weak evidence. Its 95% Wilson upper bound is about 0.18. 9 of them gave a different reply with the same result, 7 of these with a different answer text. And 14 of the 18 took the Level 2 path, so the noise on the per-filing paths, where Level 4 changes the most, was hardly measured [tested: the two M5 run logs, by the PR #152 review and by Claude]. So a loss of one or two answers on a kind may be noise. Each loss is listed by question, with the McNemar p for the set, and the report says so next to the result. It does not change the rule.

## 7. The owner's key check

After the unseal and before any paid run on the M6 set, the owner checks 8 keys. They were drawn before the unseal, from the question IDs alone (they are fixed by `writer-format.md`), two of each kind, with a recorded seed:

```python
import random
r = random.Random(20261202)
[i for k in "MTBL" for i in sorted(r.sample([f"M6-{k}-{n:02d}" for n in range(1, 13)], 2))]
```

It gives `M6-M-03`, `M6-M-10`, `M6-T-01`, `M6-T-05`, `M6-B-03`, `M6-B-12`, `M6-L-04` and `M6-L-09` [tested, 2 Dec 2026]. A review sheet shows each question, its key, its `yes_rule` when it has one, and its evidence passages. A negative key (no, neither, or no company fits) has no evidence passage, so for it the sheet shows its `yes_rule` or its pattern, and the result of a search of the filings in scope, so the owner can see why the answer is no (PR #156 review).

If the owner rejects a key, that question is left out of every result, by ID, with `--drop` in `scripts/compare_m6_runs.py` and `scripts/sc005_m6.py`, and the reason goes in `docs/DECISIONS.md`. The sealed file is never edited, because a change would break its SHA-256 and the loader would refuse the set. No key is corrected after the unseal.

A question flagged by the wording check at the freeze is left out the same way, with `--drop`, by ID and with the source files the check names (D85). The writer's own check passed at the seal, so a new flag can only come from text written after the seal. That text was written by the building session, which saw the leaked topics of D73, so the flag cannot be ruled harmless, and the question does not count. A flag caused only by `eval/questions_m6_dev.jsonl` is the one exception: its questions came from the development set's own topics (D83), so the question stays, and the flag is reported.

## 8. Not decided by these numbers

- Whether the search terms the router picks are good ones. The run log shows them for every question, and the miss review in T11 reads them.
- Whether a quote supports the answer. That needs a person or a judge.
- Performance on other companies, other years or other wordings. The set is 48 questions on the 40 filings this tool holds.
