# Where Level 3 loses answers (M6 stage 1, step 1)

A free analysis of the M5 answer run with the AI router (`eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl`, 48 hidden questions, 27 right). No model call. Scripts and their printed output: `specs/005-level3-search/analysis/` (`loss_analysis.py`, `term_search_sim.py`, the `.out.txt` files and `loss_cases.json`, the cases the first script finds and the second reads). They read the unsealed M5 set (D64), the run log and `data/processed/chunks.jsonl`, which is git-ignored, so they run only on the author's machine. It was done before the M6 spec, so that the plan targets measured losses, not one guess (BUILD_LOG, 2 Dec 2026).

## 1. The 21 wrong answers by where they went wrong

From the miss table in `docs/EVALUATION.md` (M5 section):

| Where | Count | Questions |
|---|---|---|
| Search inside a filing missed the passage | 13 | `N-M-01`, `N-M-02`, `N-M-04`, `N-M-05`, `N-M-10`, `N-M-11`, `N-M-12`, `N-M-15`, `N-T-02`, `N-T-08`, `N-T-09`, `N-T-11`, `N-T-15` |
| No path for many companies across two years | 4 | `N-L-01`, `N-L-12`, `N-L-14`, `N-L-15` |
| Level 2 path: the figure or name was not retrieved (refusal) | 3 | `N-L-03`, `N-L-07`, `N-L-10` |
| A right "no" counted as a refusal | 1 | `N-L-05` |

## 2. Filing by filing, on the per-filing paths [tested]

Each key's evidence names the filings that hold the answer. For the questions that took the many-companies or two-year path, each such filing was traced through the run's steps: was it searched, did a retrieved chunk (first search or second search) hold the evidence passage, and did the judge say yes. The matcher was checked first: all 118 evidence passages are found in their own filing's chunks.

| Stage | Filings |
|---|---|
| Judged yes (found) | 68 |
| Not retrieved, although the second search ran | 15 |
| Not retrieved, and the second search did not run (call cap) | 3 |
| Filing not searched (the route covered one year only) | 9 |
| Retrieved, but the judge said no | 3 |

So the search inside a filing is the largest loss (18 filings), then the missing path (9), then the judge (3).

## 3. Why the search misses [tested]

- The first search in a filing returns the top chunks by meaning for the whole question.
- The second search runs only when the judge says no, and only while the per-question call cap allows. Its query is every word of the question joined with "or", for example "Any or referencing or Iran or annual or reports or Name or them". The one word that matters is mixed with filler words.
- Of the 18 filings where the search missed the passage, the second search ran for 15. The call cap stopped the second search for 3 of them. (The second search runs only after the judge says no, so filings already judged yes never need it.)

## 4. Would an exact term search help? An upper bound [tested, with a stand-in term]

For each of the 18 filings where the search missed the passage (`analysis/loss_cases.json`), the key's own word pattern was searched as a case-insensitive whole-word match in that filing's chunks, as the plan proposes (R2). Matching chunks were ranked by the number of matches, then by their place in the filing. It found the passage in 18 of 18, with a median of 1 matching chunk per filing (at most 24). The chunk with the key's passage was 17 of 18 within the cap of 4. The one exception is `N-T-11` (talc at J&J): 24 chunks match, and the key's passage ranks 13th. Any of those chunks shows the mention, so the judge could still answer yes [inference].

The key's pattern stands in for a term a model would choose, so this is an upper bound. It shows that the passages are easy to find by an exact term. It does not show that a model will pick that term. The proposed search is not Postgres's `websearch_to_tsquery`, which the second search uses today: that one matches word stems and drops stop words, so it is not exact.

## 5. What this means for the M6 plan [inference]

1. Give the per-filing paths an exact term search, with the terms chosen by the model from the question (no fixed word lists), next to the search by meaning. This targets 18 of the 30 lost filings.
2. Add a path for many companies across two years. This targets 4 wrong answers (9 filings never searched).
3. Look at the refusal rule for a clear "no" (`N-L-05`), as a small fix with its own test.
4. The Level 2 path's 3 refusals on figures and names are a separate loss. A term search might help there too, but that is a wider change to Level 2, and the plan should decide it with the owner.
5. The new test set must hold questions that need meaning, not only a word, so the plan is not built for the test.
