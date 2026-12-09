# Implementation Plan: Level 3 search and the many-companies two-year path (M6)

**Naming (D74).** M6's version of Level 3 is called Level 4, and the graph-augmented level moves to Level 5. These files were written before that decision. Where they say Level 3 for what M6 builds or measures, including "M6's Level 3", they mean Level 4. "M5's Level 3" is Level 3, as live since 2 Dec 2026. File, folder and setting names (`005-level3-search`, `eval/level3_freeze.json`, `LEVEL3_ROUTER`) keep their names.

**Branch**: `docs/m6-stage1-plan` | **Date**: 2026-12-02 | **Spec**: `spec.md` | **Analysis**: `analysis.md` | **Prices**: `price-check.md`

## Decisions for the owner (before stage 2)

Each of these limits what a visitor can ask, or what the measurement can show. Each needs the owner's own yes (BUILD_LOG, 1 Dec 2026: a scope decision goes to the owner as its own question). Claude's suggestion is first.

| # | Decision | Claude's suggestion | Other choice |
|---|---|---|---|
| 1 | Relations the new two-year path answers | "both", "only the older year", "only the newer year", "either". More than two years, "how many years" and comparisons of amounts go the Level 2 way | add more relations later, each with its own test |
| 2 | Level 2 path | unchanged in M6. Its 3 refusals on figures and names (`analysis.md`) stay a known loss | also give Level 2 the term search (about 3 more hours, and it changes Level 2's measured baseline) |
| 3 | Cost of one visitor question on the new path | up to about USD 0.20 (34 filings for fiscal 2024 and 2025, or 40 filings for "their last two" reports). The USD 0.25 cap holds, so about 5 such questions fit in one USD 1 switch-on | a lower call cap: cheaper, but some companies are not searched |
| 4 | Size of the new hidden set | 48 questions, 12 of each kind: many companies, one company over two years, many companies over two years, other. About a third of all questions need meaning, not one word | 64 questions (16 of each kind): about 1 more hour and USD 1 more, and tighter results |
| 5 | Harm check on the 50 old test questions | first suggestion, withdrawn (see below): routes only, about USD 0.03, as in M5 SC-003 (D69) | paid answers, about USD 0.7 (the owner's choice, below) |
| 6 | README claim | "agentic RAG that is much cheaper than the agent teams and closer to them in performance" only if SC-001 and SC-002 pass, with the agent-team upper bound next to it. M6 costs more per question than M5 (about USD 0.07 against 0.04 on the many-companies path), so "cheaper" means cheaper than the agent teams that checked the keys, not cheaper than M5 | no claim either way until a second run agrees |
| 7 | Companies that hold only one of the two years | listed apart in the answer, as "not compared: holds only fiscal X". For fiscal 2025 and 2026, that is 14 of the 20 companies, because only 6 hold a 2026 filing | leave them out silently (not suggested: a visitor could read it as "no") |

**The owner's choices (2 Dec 2026).** Claude's suggestion for decisions 1 to 4, 6 and 7. For decision 5, paid answers on the 50 old test questions. The owner asked Claude to explain decision 5. Claude then changed its suggestion to paid answers, for two reasons. M6 changes the search inside each filing, so the same path no longer means the same answers, unlike in M5. And SC-003 in `spec.md` asks for no fewer right answers on the 50 old questions, which routes alone cannot show. The owner said "B, go ahead with the record PR". The routes-only check was first called free here. In M5 it cost USD 0.0307 (D69), so it is about USD 0.03. The owner approved stage 2 the same day (AGENTS.md rule 12).

## Summary

Two changes to Level 3, measured on a new hidden set:
1. **Term search.** The AI router's one call also names up to 4 search terms for the question. On the per-filing paths, code runs an exact search for them inside each filing and gives the matching chunks to the judge, next to the chunks found by meaning. The second search uses the terms instead of every word of the question.
2. **A many-companies two-year path.** For "which companies ... in both years", "... in 2024 but not 2025" and similar, code searches and judges each company's filing for each year, and builds the list for the relation.

Model, prices, limits and AWS setup stay as they are.

## Technical context

- Search inside one filing today: `nodes.make_search` (Level 2 search limited to one accession), then on a "no" the second search `nodes.research_filing`, whose queries come from `nodes.research_queries` (the mention term, then every question word joined with "or") [read, `src/procrisk/agent/nodes.py:99`].
- Exact search: a case-insensitive whole-word match on the chunk text of one filing (a Postgres regular expression with word boundaries, over 141 to 748 chunks per filing [tested: `data/processed/chunks.jsonl`]), not the full-text search the second search uses today (`websearch_to_tsquery`, `src/procrisk/retrieve.py:78`). That one matches word stems and drops stop words, so it is not exact (PR #138 review). No new AWS resource [inference: stage 2's T3 tests it on the local database].
- Call caps: `budget.CALL_CAPS = {"level2": 1, "two_years": 4, "many": 30}` and the router's 1 [read, `src/procrisk/agent/budget.py:32`]. The new path needs its own cap: 34 to 40 judge calls, plus room for second searches. Because the term chunks go to the first judge call, fewer second searches are needed, but the cap still decides how many can run. T5 sets it at about 50 and reports in the run log every filing whose second search the cap stopped.
- Frozen files change (the router prompt, nodes, graph, budget), so a new freeze record is needed, as in M5 (D61).

## Research decisions (summary; details go in `research.md` in stage 2's first task)

- **R1. Who picks the terms.** The router call, not a new call: one prompt, one reply with `"terms"`. Cheapest, and still the model's choice (FR-002). Alternative: a separate call per question (more cost, no clear gain).
- **R2. How many term chunks reach the judge.** At most 4 per filing, found by a whole-word match, ranked by the number of matches and then by their place in the filing, after the chunks found by meaning, with no duplicates. In the analysis this rank kept the key's passage within 4 in 17 of 18 missed filings (`analysis.md`, section 4). The cap is in the route note.
- **R3. The second search.** It runs the model's terms. Every-word queries are dropped, and `mention_query` is removed, so no pattern for picking terms is left in code (FR-002).
- **R4. The new path's answer.** Code builds it from the judge's yes or no per filing, as `assemble.many` and `assemble.two_years` do today. A company missing one year is listed apart.
- **R5. Refusal on a clear "no"** (`N-L-05`). Find why the reply was marked refused, and fix it with a test, in a small task of its own.
- **R6. The hidden set.** Written by a separate session from the spec's question kinds only, before the new prompts exist. Its brief says it must not read `analysis.md`, the M5 section of `docs/EVALUATION.md`, D69 to D71 or the M5 run logs and results, so it cannot write questions around the known misses. Keys for questions about meaning cannot come from a word scan. They are made by two blind agent teams, as in D70, and settled by judges before the seal. The owner checks 8 keys before any paid run.
- **R7. Baselines.** M5's Level 3 stays selectable. It runs on the new set next to M6's Level 3 and Level 2.

## Measurement outline (written in full in `measurement-rules.md` before the unseal)

- Runs on the new set, back to back: M6 Level 3, M5 Level 3, Level 2. One attempt per call.
- SC-001 compares M6 with M5 on the 36 questions of the three kinds both can answer. SC-002 judges the new path on its 12 questions (`spec.md`).
- Every result on the new set is reported with and without `M6-L-12`, a kept question that shares a topic with the questions that leaked before the seal (D73).
- Choice answers through the grader (D66). Wilson intervals, exact McNemar tests, the noise split, per-kind counts.
- The filing-level analysis of `analysis.md`, repeated on the M6 run (SC-005).
- Harm check: M6 on the M5 set and on the 50 old questions, with paid answers on both (decision 5).
  - On the M5 set, M6 is compared with the M5 answer run (D70).
  - M5 never answered the 50 old questions (D72). There, the baseline is the M2 Level 3 test log, `eval/runs/20261125_2316_level3_deepseek.v3.2_test.jsonl`. It stands in for M5 because the AI router picks the same route as the keyword router for all 50 (D69), and the search inside each filing has not changed since the M2 freeze: no commit since 1003b2f touches `agent/nodes.py`, `retrieve.py` or `agent/assemble.py` [tested: `git log`, 2 Dec 2026]. So M5 would run the same searches. The model's replies can still differ from run to run. A change of the model on Bedrock since 25 Nov cannot be ruled out this way. A fresh M5 run on the same day (about USD 0.5) would rule it out. The owner chose the saved log ("A then", 2 Dec 2026), because this is a harm check and the main comparison runs fresh on the new set.
  - Run noise was measured on the M5 set only. The same noise rate is used for the old set [inference].
  - The 50 old questions keep M2's scoring rules, with no model (D66).

## Stage 2 task outline (estimate)

| Task | What | Hours |
|---|---|---|
| T1 | Sealed-set rule, the writer session's brief, the agent key check before the seal, the seal and its blocks (the owner's yes) | 3 |
| T2 | Router: terms and the new path in the prompt, the reply check and the routes, in a new module so no frozen file changes (D75) | 2.5 |
| T3 | Exact search inside one filing, ranked and capped, with tests on a test database | 1.5 |
| T4 | Term hits in the per-filing loop, and the second search from the terms | 2 |
| T5 | The many-companies two-year path: route, loop, relations, call cap, worst-case budget | 3 |
| T6 | Route note, API, page and the dry-run estimate, with Level 4 as its own level next to Level 3 (D74) | 2 |
| T7 | The refusal on a clear "no" | 0.75 |
| T8 | Measurement rules before the unseal, scorer and comparison support for the new answer shape | 2 |
| T9 | Small development run (paid) | 0.75 |
| T10 | Freeze, the owner's checks on the sealed set, the unseal | 0.75 |
| T11 | The three runs, the grader, the comparison, the miss review (paid) | 2.5 |
| T12 | Harm check with paid answers on the M5 set and on the 50 old questions, each compared with its baseline (decision 5) | 1.25 |
| T13 | README and docs, the owner's release, the done audit | 2 |
| **All** | | **about 23 hours** |

The rows add up to 24 hours [computed]. T12 grew from 1 to 1.25 hours for the second paid run (decision 5). T6 grew from 1.5 to 2 hours for a real Level 4, and the owner approved about 24 hours ("Real Level 4, fix all", D74). M5 ran over its first estimate (16.5 to 24 hours), so the real risk is up to about 28 hours. Claude asks the owner before going over the approved figure. Review fixes have no row of their own.

## Paid runs (estimate, details in `price-check.md`)

| Step | Estimate |
|---|---|
| Development run (T9) | about USD 0.3 to 0.5 |
| M6 Level 3 on the new 48 | about USD 2.4 |
| M5 Level 3 on the new 48 | about USD 0.7 |
| Level 2 on the new 48 | about USD 0.15 |
| M6 on the M5 set (harm check) | about USD 1.5 |
| M6 answers on the 50 old questions (harm check, decision 5) | about USD 0.7 |
| Grader | about USD 0.01 |
| Reruns of disputed questions (optional) | about USD 0.2 to 0.4 |
| **All** | **about USD 6 to 6.4** |

This is above the rough USD 3 to 6 given in chat, because both harm checks are paid. Each paid run still needs the owner's yes on a dry-run cost.

## Risks

- The model may name poor terms. The measurement shows it, and the route note logs the terms for each question.
- More chunks per judge call raise the cost of the many-companies path (about USD 0.07 a question instead of 0.04) [inference].
- On the new path, the judge calls use most of the call cap, so the cap may stop some second searches, the same loss as in M5. The run log reports each one (T5).
- The new path could make M6 look better on the whole set for one reason alone. So SC-001 judges the term search only on the kinds both versions can answer, and SC-002 judges the new path on its own kind (`spec.md`).
- Keys for questions about meaning are harder to make right. The agent key check and the owner's sample are the guard.
- One run per setup, as in M5. A second run would cost as much again.
