# Measurement rules for M7 (task 4)

These rules are written before the new hidden set exists, from the plan's section 4 (`plan.md`). They are not changed after the unseal without the owner's yes, and any change is recorded in `docs/DECISIONS.md` with the reason. Every tool that decides a result is written and tested before the unseal (task 6), so no counting rule is set after the results exist.

## 1. The set

- 24 questions: 12 `many_two_years`, 8 `many` and 4 number questions (kind `level2`), as `writer-brief.md` and `writer-format.md` say.
- A separate session writes them in the git-ignored `eval/sealed_m7/` and never sees `specs/006-judge-fix/` beyond its brief and format, the M6 set or the M6 results. The seal record is `eval/test_set_m7_seal.json`, with the file's SHA-256 (task 5). AGENTS.md has the M7 sealed-set rule.
- Before the seal, the writer runs `tests/test_m7_wording_overlap.py` and `scripts/check_m7_set.py` on its file and reports only pass or fail with counts.

## 2. The runs

Rewritten on 5 Dec 2026, before the unseal, with the owner's "Yes, fix all" (D113).

- **One tool runs everything.** It is built in task 6 from `scripts/m8_levels.py`. It asks each question at every level in turn, so that a slow hour of the AI service hits every level. It saves every answer, stops at the first error, and after the owner's yes asks again only what is missing, so nothing is paid for twice. It has a spending limit of its own, set by the owner's yes, because one run over all questions costs more than the old scripts' limit of USD 3.00.
- **The settings** are checked for every saved answer: Level 3 with `--router ai`, Level 4 with the judge it stands for (`LEVEL4_JUDGE=m6` or `LEVEL4_JUDGE=m7`, the judge field), the same model, vectors and amount of text. An answer with other settings is refused.
- **The order:**
  1. **Before the unseal:** the 48 questions of the M6 set at every level, with both judges at Level 4. The M6 judge's answers give the noise figure for SC-B, so that its allowance is fixed before any hidden question is opened. The M7 judge's answers are the owner's choice "B" (D89). They are reported as "after seeing the questions" and decide nothing in section 3. Both judges are also checked against the answer keys, filing by filing, as a practice test. If the M7 judge gets fewer of the 48 questions right than the M6 judge, the owner decides before the unseal whether to go on.
  2. **The new hidden set** of 24 questions, after the unseal and the owner's checks (section 5): every level, with both judges at Level 4. They decide SC-A, and SC-C for these answers.
  3. **The other 98 older questions** (the M5 set and the 50 old test questions): every level, with the M6 judge at Level 4. Only if SC-A passes, the M7 judge answers the same questions too. That decides SC-B and the rest of SC-C.
- **"Every level"** means Levels 0 to 4, and Level 2 also with 8 passages, because Level 1 gets 8 passages and Level 2 gets more text (as in M8). Both judges answer in turn.
- M6's frozen 28 of 48 may stand next to a new result only with the label "before tuning".
- **The table of the 146 older questions** (the 50, 48 and 48 of the M2, M5 and M6 sets) shows Level 4 with the M6 judge. It gives counts by kind, with no "better", because the search and Level 4 were shaped on many of these questions (D111).
- **The scorer.** `score_answers.correct`, with grades for free-text answers, decides everything. `m8_answers.right_or_stated` is shown next to it and decides nothing, because it accepts more.
- The `--m7-set` flag of `scripts/eval_retrieval.py` comes in task 6, before the unseal. The question vectors themselves are made after the unseal and the owner's key check, before step 2, with a cost worked out by hand, as in M6.
- **Before any paid run on the set** (D86's step): `scripts/check_m7_set.py` runs the scorer on made-up right replies for all 24 keys, and `scripts/compare_m7_runs.py` runs free on made-up answers over all 24, so a key shape the tools cannot read stops nothing later.
- Each paid run needs the owner's yes on its dry-run cost, or on ceilings given before the dry runs (D88). One attempt per call.

## 3. The criteria

- **One scorer** for every side of every comparison: `scripts/score_answers.py` with the unit rule (D91). A log from before M8 is history: it is labelled "before tuning" and decides nothing. The one exception is the noise figure of SC-B.
- **SC-A, the fix.** On the 20 many and many_two_years questions of the new set, M7 Level 4 answers more right than M6 Level 4, and gets fewer right on neither kind. Luck alone meets this 26 to 33 percent of the time, if 5 to 40 percent of the answers differ between two runs [computed, 3 Dec 2026]. So it decides the default only. A claim that M7 is better needs an exact McNemar p below 0.05 on these 20 questions, for example 6 wins and 0 losses. Anything less is reported as "no clear difference". The 4 number questions are reported apart, and they check the unit rule. They take the Level 2 path, which the fix does not touch.
- **SC-B, no harm.** On the M5 set and the 50 old test questions, M7's Level 4 is compared with the same Level 4 with the M6 judge, in total and on each question kind: the right answers of the M6 judge minus the right answers of the M7 judge. Only questions that both judges send to a per-filing path decide, because the judge touches no others. The rest is shown apart. Only the judge and the quote check differ, so a loss shows what they do. Level 3 is shown next to it, and decides nothing. Wins on one kind cannot hide losses on another. Both run on the tuned search of M8, never on a log from before the tuning. The allowance is fixed before the unseal, from measured noise: the new M6-judge run on the 48 M6 questions (before the unseal) is compared with the saved M6 run of 3 Dec 2026, on the questions that both send to a per-filing path, because that path does not use the new amount of text. No change there counts as one, so the allowance is never zero by luck. One number holds for the total and for each question kind: the smallest one with which a harmless change passes all the limits together at least 9 times in 10. In that calculation every question changes with the measured chance, and a change is a loss half of the time and a win the other half. The number of questions of each kind comes from the routes in the saved logs of M5 and of the 50 old questions (34 and 18 took a per-filing path). With no loss allowed, a harmless change would fail about 4 times in 10 if 1 percent of answers are lost by chance [computed, 5 Dec 2026, 52 questions]. New grades for both sides on the M5 set, and M2's scoring with no grader on the 50. **What a pass shows:** "no harm seen", not "no harm". A judge that loses 5 percent of its answers would still pass about 5 to 7 times in 10, and one that loses 10 percent about 1 to 4 times in 10 [simulated, 5 Dec 2026, 52 questions]. The README says so next to the result. Each lost and won answer is listed. Its tool is `scripts/harm_check_m6.py`, whose fixed baselines and allowance change in task 6.
- **The levels, side by side.** Results are shown by question kind, with the cost of each level and no overall winner. The README may say "Level 4 beats Level 3" only with the M7 judge and only for each kind of list question, and only with an exact McNemar p below 0.025, because there are two kinds. Level 3 has no path for the 12 questions about many companies over two years, so a win there is expected, and the README says so. Otherwise it says "no clear difference".
- **SC-C, cost.** No question of every M7 run costs more than USD 0.25: the M6 and M7 Level 4 runs and the Level 3 run on the new set, and the harm-check runs. Level 4 stops by itself before a call that could pass the limit, so a question with a `cost_stop` step also fails SC-C.
- **M7 passes** when SC-A, SC-B and SC-C all pass. Then the default becomes `m7`, and the README says so with the figures (task 8).
- **If one fails,** the result is reported as negative, the default stays `m6`, and no new level is started:
  - SC-A fails: the fix did not help on fresh questions.
  - SC-B fails: the fix harms another set, and each loss is listed.
  - SC-C fails: the run shows which question passed the limit.
- **Run noise.** One run per side. In M5 the two Level 3 runs gave the same result on all 18 questions that kept their route (D70), which is weak evidence. A gain of one or two questions may be noise, and the report says so next to the result.
- **The tool.** `scripts/compare_m7_runs.py` prints SC-A and SC-C, the per-question rows and the number questions apart, and checks the judge field. It is written and tested before the unseal (task 6).

## 4. Answers

- `scripts/score_answers.py` decides each answer. A refusal or a reply in the wrong form is wrong.
- **Sets:** the companies the reply lists, mapped to tickers, must equal the key exactly. On the new path, a company in `not_compared` is never in the key.
- **Quotes:** the quote check proves a quote exists in the filing, not that it supports the answer. It is reported and decides nothing.

## 5. The owner's key check

After the unseal and before any paid run on the new set, the owner checks 6 keys, drawn now from the IDs alone with a recorded seed:

```python
import random
r = random.Random(20261203)
spec = {"B": 12, "M": 8, "L": 4}
[i for k, n in spec.items() for i in sorted(r.sample([f"M7-{k}-{j:02d}" for j in range(1, n + 1)], 2))]
```

It gives `M7-B-01`, `M7-B-03`, `M7-M-03`, `M7-M-08`, `M7-L-02` and `M7-L-03` [tested, 3 Dec 2026]. A review sheet shows each question, its key, its `yes_rule` when it has one, and its evidence. An empty set key has no evidence passage, so for it the sheet shows its `yes_rule` or its pattern, and the result of a search of the filings in scope, so the owner can see why no company fits (as M6's PR #156 review asked). A key the owner rejects leaves that question out of every result, by ID, with `--drop` in the comparison, and the reason goes in `docs/DECISIONS.md`. The sealed file is never edited.

**A flag at the freeze.** A question flagged by the wording check or the prompt-leak check that the owner runs at the freeze is left out of every result the same way, by ID, with `--drop`, and with the source files the check names (as D85 set for M6). The writer's own check passed before the seal, so a new flag can only come from text written after the seal by the building session, and it cannot be ruled harmless. There is no exception.

## 6. Not decided by these numbers

- Whether the search terms the router picks are good ones.
- Whether a quote supports the answer.
- Performance on other companies, other years or other wordings. The set is 24 questions on the 40 filings this tool holds.
- Full blindness of the writer. It reads AGENTS.md, whose rule 12 names M7's changes in a few words, as M6's writer read M6's. The brief tells it not to aim questions at them. It calls `check_quote` and runs the two checks without opening their files, which hold M7's quote rules and made-up test lines.

## 7. The freeze

In task 6, before the first run of section 2 (so also before the unseal), a new section of `eval/level3_freeze.json` records the SHA-256 of every file on the measured path and of every tool that decides a result, and a test fails if any of them changes afterwards without a new record:
- the measured path: the one tool of section 2 and the `scripts/m8_*.py` modules it uses, `scripts/run_level4.py`, `src/procrisk/agent/wiring.py` (the Level 2 path inside Levels 3 and 4), `src/procrisk/agent/graph4.py`, `src/procrisk/agent/wiring4.py`, `src/procrisk/agent/router4.py`, `src/procrisk/agent/nodes.py`, `src/procrisk/agent/assemble.py`, `src/procrisk/agent/assemble4.py`, `src/procrisk/quotecheck.py`, `src/procrisk/termsearch.py`, and the Level 3 wrapper
- the tuned search of M8: `src/procrisk/retrieve.py`, `src/procrisk/search_text.py`, `src/procrisk/embed.py`, `src/procrisk/config.py`, `src/procrisk/answer.py`, `src/procrisk/chunking.py`, and a SHA-256 of the chunk data (chunk IDs, texts and vectors) in the database
- the tools that decide a result: `scripts/score_answers.py`, `scripts/grade_choices.py`, `scripts/compare_levels.py`, `scripts/compare_m7_runs.py`, `scripts/harm_check_m6.py`, `src/procrisk/testset.py`, `scripts/check_m7_set.py` and `tests/test_answer.py` (the prompt-leak check)
- the router prompt and the judge note (`graph4.JUDGE_NOTE`), by their SHA-256
