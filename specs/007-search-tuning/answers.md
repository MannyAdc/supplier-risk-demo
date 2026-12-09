# Paid test of the answers (M8 step 4)

Written before any run. A fresh reader checked a first version and found four essential flaws: more text was paid for before it was known to help, the noise rule was nearly empty, a rule called "not worse" a success, and the saved replies of two versions could be mixed up. This version fixes them. Each paid run needs the owner's yes.

## Why

The new search finds the needed text more often (D101), and more text finds still more. Nobody has measured whether the AI answers better with it. More text can also distract the model. The hidden questions are not used.

## The questions

122 of the 131 tuning questions: those the existing scorer (`score_answers.correct`) can mark without an AI grader, with one duplicate left out. The 7 explanations and 1 free-text choice wait for the explanation grader (`plan.md`).

Every version uses the same questions, keys, scorer, answer prompt (`answer.SYSTEM`), answer model (`ANSWER_MODEL`), temperature 0 and output limit. No answer from before the tuning is used.

## The versions

| Name | Text the model reads |
|---|---|
| `today` | today's real search, 8 pieces |
| `new` | the fixed setting of `confirm.md`, with the same amount of text |
| `new116` | the same setting, with 16% more text |
| `new166` | the same setting, with 66% more text |

## The steps

1. **`today` and `new` on all 122 questions.** About USD 0.77.
2. **More text, only where it can win.** Both amounts run on the questions whose text only they send (at most 6 each). About USD 0.05. With fewer than 3 new right answers, that amount is dropped, because it cannot pass the rule below.
3. **The smallest amount that is left runs on the other questions**, to see what it loses. About USD 0.45 to 0.60.
4. **Repeats.** Where two versions differ, both answer that question once more. A win or a loss counts only when both runs show it. About USD 0.10.

One call per question, version and run, saved, so nothing is paid for twice. The first error stops the run. One exception since 4 Dec 2026 ("Yes, with retries"): a call that never reached AWS is tried up to 3 more times. It cannot be billed. All steps together are limited to **USD 1.60**.

## The rules

- **`new` against `today`:** "better" only with an exact McNemar p below 0.05. "Not worse" when it loses at most 1 more than it wins. That is a low bar: an equally good search passes it about 85% of the time [inference]. If `new` fails it, the tuned search finds more text but does not help the answers, and the owner decides what comes next.
- **More text:** it becomes the candidate only when it wins at least 3 more questions than it loses (the tuning rule of `plan.md`). Otherwise the amount of text stays as today.
- If more text wins, `confirm.md` changes before any hidden question is opened, because its final test uses the same amount of text for both searches. The owner decides that change.
- **Search or answer model?** The wrong answers are counted apart: with the needed text sent, and without it.

## Result

4 Dec 2026, `deepseek.v3.2`, at most USD 1.4923 in all [tested]. USD 0.0072 of it is one call that never reached AWS, counted at its highest cost. Raw replies and reports: `eval/results/m8_answers_2026-12-04/`.

| Version | Right, of 122 | Cost per question |
|---|---|---|
| `today` | 106 | USD 0.0030 |
| `new` | 118 | USD 0.0032 |
| `new166` | 121 | USD 0.0050 |

- **`new` against `today`:** 11 won, 1 lost, in both runs (exact McNemar p = 0.006). By the rule, better on these questions. The table shows 12 more right answers, because it counts the first run: 2 of its 13 wins did not repeat.
- **`new166` against `new`:** 3 won, 0 lost, in both runs (p = 0.25). It passes the rule for more text, so it is the candidate. A gain of 3 can be luck, and today's search already answers 1 of the 3 right. `new116` could win at most 1 question, so it was dropped.
- Step 4 ran before step 3, and not again after it, because no new difference appeared. So the wins of more text were checked before the larger run was paid for.

**A missing comparison, added after the paid runs.** Today's search was never given more text. A free count of the text found (`today_more_text.py`, not right answers) shows what that does [tested]:

| Text sent | Tuning questions, of 122: today's search, new search | Unused questions, of 88: today's search, new search |
|---|---|---|
| as today | 102, 112 | 69, 76 |
| 66% more | 110, 118 | 72, 79 |

With the same amount of text, the new search finds more, also on the unused questions (7 won, 0 lost with 66% more). That is no confirmed result: these questions share templates or companies with the tuning questions (D110). But today's search with 66% more text comes close to the new search with today's amount: 110 against 112, and 72 against 76. That is one changed number, without a database 8 times as large, but at a higher cost per question, because the AI reads more. So the final test must include it.

## Limits

- These questions chose the search setting, so a gain here is partly luck. The hidden questions decide.
- With most answers right already, a small gain cannot be told from noise.
