# Re-ranking test (M8 step 3)

Approved by the owner on 4 Dec 2026 ("Yes, up to 0.50"). Written before any run. A fresh reader checked a first version and found three essential flaws: a cost of about half the real one, a confirmation that a useless re-ranker could pass, and no room for the model's own reasoning. This version fixes them. The hidden questions are not used.

## Why

The fixed setting of `confirm.md` finds the answer to 120 of the 131 tuning questions. For 9 of the 11 it misses, every needed passage is among its first 25 pieces, just not high enough, and all 9 would fit the text limit [tested]. A model that reads the question and those pieces together may move them up. So it can win 9 questions at most.

## What runs

1. The search of `confirm.md` gives its first 25 pieces, without text already covered by half or more (about 31,000 characters).
2. A model reads the question and the numbered pieces, each with its company, fiscal year and Item, and names the most useful ones first, at most 10. The prompt is general. It names no company, topic or question type.
3. The chosen pieces come first, the rest keep their order, and the same text limit as today's search applies.
4. A reply that is not in the asked form keeps the search's own order and is counted as unusable. With more than 5% unusable replies, the run is invalid and is not read as "no gain".

**Models:** `openai.gpt-oss-120b-1:0` first. `qwen.qwen3-235b-a22b-2507-v1:0` only if the first one fails and the money left covers it. The plan starts with DeepSeek, but a full run with it costs about USD 0.70, above the approved amount. Prices are in `config/rerank_models.json`. Temperature 0, one attempt, the first error stops the run.

## Two stages, to save money

1. **The 11 missed questions.** With fewer than 3 of them won, the model cannot pass, so it stops there.
2. **The other 120**, to see what it loses. The replies of stage 1 are kept.

**Cost:** about USD 0.02 for stage 1 and about 0.20 for all 131 questions with the first model, about 0.30 with the second. The limit of USD 0.50 covers everything here, the confirmation included (about 0.14).

## When it counts

- **On the tuning questions:** against the fixed setting without re-ranking, on the same questions and text, it wins at least 3 more questions than it loses (the tuning rule of `plan.md`). With about 10 changed questions, luck alone passes that about 1 time in 5, so this is only a reason to go on.
- **On the questions of step 1 of `confirm.md`:** against the fixed setting without re-ranking, not against today's search. Again at least 3 more wins than losses, and no net loss on group A. Only 12 of these 88 questions are missed now, so "no clear gain" is a likely result.
- If both pass, the re-ranker becomes part of the setting, and `confirm.md` and the final test are changed in the same pull request, before any hidden question is opened. If one fails, the search stays without it.

## The first confirmation was invalid, and what runs again

Written on 4 Dec 2026 after the first confirmation and before the second. On the tuning questions the model won 5 and lost 0. On the confirming questions it won 3 and lost 0, but 8 of 88 replies could not be used, so by the rule above that run decides nothing (`eval/results/m8_rerank_2026-12-04/first_prompt.txt`) [tested]. All unusable replies, 12 with the tuning questions, had one cause: the question says how to answer it ("say both or neither"), and the model answered it.

- One general line is added after the question: do not answer it, reply with numbers. Nothing else changes: not the model, the pieces, the rules or the limit of USD 0.50.
- First the 4 tuning questions with unusable replies, to check the fix (about USD 0.01). Then the whole confirmation again (about USD 0.14).
- The second run decides, whatever it shows. The first one is reported next to it. A second look at the same questions gives luck a little more room, and the report says so.

## Result: no clear gain shown, in a weak test

4 Dec 2026, `openai.gpt-oss-120b-1:0` [tested]. Found with the fixed setting, then with re-ranking too:

| Questions | Found | Won | Lost | Unusable replies |
|---|---|---|---|---|
| 131 tuning questions, first prompt | 120 to 125 | 5 | 0 | 4 |
| 88 confirming questions, first prompt (invalid) | 76 to 79 | 3 | 0 | 8 |
| 88 confirming questions, second prompt (decides) | 76 to 78 | 2 | 0 | 1 |

The rule needs 3 more wins than losses, so it does not pass, and the search stays without re-ranking for now. The rule is not changed after the result.

**The test was weak.** Of the 12 confirming questions the search misses, re-ranking could win only 4 (`python scripts/m8_rerank.py --stage confirm`, free). For the others the text is not among the 25 pieces shown or does not fit. So the rule asked for 3 of 4, and the model won 2 and lost none. This count is free and should have come before the paid run. The first, invalid run won 3: one question, whose reply was usable both times, changed between the two prompts. A second look at the same questions also gives luck a little more room.

The second model was not tried: the approved money was nearly spent (USD 0.47 of 0.50). DeepSeek, which the plan names first, was not tried for its price.

## Re-ranking against more text, at the same cost

The owner said that re-ranking is known to be effective, and asked what was blocking it (4 Dec 2026). It does sort the pieces better: with half of today's text it finds 118 tuning questions, and the search alone 110. But a call to the re-ranker costs about as much as sending two thirds more text to the answer model. A fresh reader found that comparison missing from a second test, before it ran. So the second test was dropped, and this free check took its place (`eval/results/m8_rerank_2026-12-04/equal_cost.py`) [tested, 131 tuning questions]:

| Version | Found | Cost of text and re-ranking per question |
|---|---|---|
| Search alone, today's text | 120 | USD 0.0023 |
| Search alone, 16% more text | 124 | USD 0.0026 |
| Re-ranking, half of today's text | 118 | USD 0.0026 |
| Search alone, 66% more text | 126 | USD 0.0038 |
| Re-ranking, today's text | 125 | USD 0.0038 |

On the 88 confirming questions, at the same cost, more text finds 79 and re-ranking 78. With smaller budgets it is 77 against 78 and 75 against 73 (`equal_cost_confirm.txt`) [tested]. So more text does about as well, without a second model, a server change or one more call to wait for. The table uses the questions the setting was chosen on, so its figures say which versions to test next and not how good they are. Whether the AI answers better with more text, or worse because it must read more, is for the paid test of the answers (`plan.md`, step 4).

## Limits

- The questions of step 1 were already used once, to open the way to the hidden questions. They were not used to choose a setting.
- It adds a model call to every question in the product, and the live server may call one answer model and one embedding model only, so using it there needs a stack update by the owner.
