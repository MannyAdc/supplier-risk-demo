# Research: Level 3 search and the many-companies two-year path (M6)

**Naming (D74).** M6's version of Level 3 is called Level 4, and the graph-augmented level moves to Level 5. These files were written before that decision. Where they say Level 3 for what M6 builds or measures, including "M6's Level 3", they mean Level 4. "M5's Level 3" is Level 3, as live since 2 Dec 2026. File, folder and setting names (`005-level3-search`, `eval/level3_freeze.json`, `LEVEL3_ROUTER`) keep their names.

**Stage 2, task T1.** `plan.md` gave a summary of each decision. This file gives the details. The writer session of the hidden set never reads this file (R6).

## R1. Who picks the search terms

- **Decision**: the AI router's one call also names the search terms. Its reply gets a field `terms`: a list of 0 to 4 short phrases, each 1 to 4 words and at most 40 characters. Code checks the shape only. It drops empty phrases and repeats, keeps the first 4, and never checks the terms against a word list (spec FR-002). A question with no nameable term gets an empty list, and the search by meaning runs alone.
- **Rationale**: one call keeps the cost and the time per question almost as in M5. The terms stay the model's choice, so no pattern per question type sits in code.
- **Alternatives considered**: a separate call per question for the terms (more cost and time, with no clear gain). Terms picked by code from the question's words (that is the hard-coded pattern the owner asked to remove).

## R2. The exact search inside one filing

- **Decision**: a case-insensitive whole-word match on the chunk text of one filing, in Postgres (`~*`), limited to the filing's accession. The term is escaped, so a dot or a bracket in it is matched as written. Word edges are written as `(^|\W)` before and `(\W|$)` after the term, not `\m` and `\M`: those need a word character at the edge, so a term that starts or ends with a sign, such as U.S. or C++, would never match. The spaces inside a phrase become `\s+`, so a line break or a double space still matches. Task T3 tests these cases, plus a hyphen and a non-breaking space, on the local database. Matching chunks are ranked by the number of matches over all terms, then by their place in the filing. At most 4 go to the judge, after the chunks found by meaning, with no repeats. The run log keeps each term's number of matching chunks (`term_hits`).
- **Rationale**: the full-text search the second search uses today (`websearch_to_tsquery`, `src/procrisk/retrieve.py:78`) matches word stems and drops stop words, so it is not exact (PR #138 review). A whole-word match finds the word as written. A filing has 141 to 748 chunks [tested: `data/processed/chunks.jsonl`], so a scan of one filing is small. In the analysis, this rank kept the key's passage within 4 in 17 of 18 missed filings (`analysis.md`, section 4). Stage 2 task T3 tests it on the local database before it is used.
- **Alternatives considered**: `websearch_to_tsquery` (not exact). `ILIKE '%term%'` (matches inside other words, so a short term matches many words that hold its letters). A new index (not needed at this size).

## R3. The second search

- **Decision**: after the judge says "no", the one second search shows the filing's next term hits (ranks 5 to 8), and Level 2's full-text search with the terms joined by "or". Chunks already shown are left out. The first version of this decision ran the search by meaning again with the terms as the query. Task T4 changed that (D77): it would need a new embedding call per question, outside the saved question vectors and the free cost estimate, and the full-text search adds word forms the exact search misses. M6's Level 3 does not use `mention_query` or the query of every question word in its second search. Its first search is Level 3's hybrid search, unchanged, which does include Level 2's full-text query of the question's words (D77, the owner's choice). M5's Level 3 keeps them, unchanged, as Level 3, because it stays selectable as frozen for the baseline (FR-006, R7). The freeze record shows that M5's files are unchanged (R8).
- **Rationale**: the first judge call already sees the top 4 term hits, so the second search must add new chunks. In M6's path no pattern is left in code, so the terms are the only source of the query (FR-002).
- **Alternatives considered**: keep the every-word query as a fallback (it is the pattern being removed, and it found few passages in M5, `analysis.md`). No second search (the call cap allows it, and some filings need more than 4 hits).

## R4. The many-companies two-year path

- **Decision**: a new route `many_two_years`, with a `relation` (`both`, `older_only`, `newer_only` or `either`) and the two years.
  - The years are the two named fiscal years. With no year named, each company's own two newest filings are used.
  - For each company, code searches and judges each filing of the two years, as the other per-filing paths do.
  - A company that holds both years is in the answer when its two yes-or-no results fit the relation.
  - A company that holds only one of the years is listed apart, as not compared, with the year it holds (`not_compared`, decision 7). A company that holds neither year is listed apart the same way, so no company in scope is left out silently.
  - Code builds the answer, as `assemble.many` and `assemble.two_years` do.
  - Any other relation (three or more years, how many years, a change in amount) goes the Level 2 way (decision 1).
  - The path gets its own call cap of about 50 (34 to 40 judge calls, plus room for second searches). Every filing whose second search the cap stops is logged. Task T5 prices the worst case before any paid run (FR-005).
- **Rationale**: the M5 analysis found 9 evidence filings that were never searched, because no path covered these questions (`analysis.md`). Building the answer in code keeps the relation exact.
- **Alternatives considered**: two runs of the many-companies path and a merge in the answer step (two router decisions, and the model would merge the lists). Leaving one-year companies out (decision 7: a visitor could read it as "no").

## R5. The refusal on a clear "no"

- **Decision**: a small task of its own (T7). Find why one M5 answer that said a clear "no" was marked as refused, fix the cause with a test, and change no prompt unless the cause is in the prompt.
- **Rationale**: a refusal counts as wrong, so a wrong refusal flag costs a right answer.
- **Alternatives considered**: leave it as a known loss (cheap to fix, and it affects scoring).

## R6. The hidden set

- **Decision**: a separate Claude Code session writes 48 questions into the git-ignored `eval/sealed_m6/questions_m6.jsonl`, from local data only, with no paid call and no AWS call. It reads only what `writer-brief.md` lists: the brief, `writer-format.md`, `config/companies.json`, the filing data, five loading modules and AGENTS.md. `writer-format.md` holds the question record, the path rules and the key shapes, and nothing about how M6 searches. The writer never reads this file, `data-model.md`, `plan.md`, `spec.md`, `analysis.md`, `docs/`, the M5 set, any run log or result, the git history, GitHub or the memory folder, so it cannot write questions around the known misses or copy wordings the builder has seen. Every subagent it starts gets the same limits.
  - 12 questions of each kind: many companies, one company over two years, many companies over two years, and questions that belong on the Level 2 path. About 16 of the 48 need meaning, not one word.
  - Keys for word questions are built from the filing text, as in M2. Keys for questions about meaning cannot come from a word scan. Each meaning question carries a one-sentence `yes_rule`. Two blind agent teams each build a key for every question without seeing the writer's key, and confirm `needs_meaning`. Judges settle every difference against the filing text and the `yes_rule` before the seal (as in D70). A question whose key the judges cannot settle is rewritten or replaced.
  - The wording check, `tests/test_m6_wording_overlap.py` (task T1, part 2, before the writer starts), compares each sealed question with every wording the building session has seen:
    - every quoted whole question in any tracked text file, which covers the docs, the README, the tests, the scripts and both specs
    - the question field of every tracked JSON lines file, which covers `eval/sealed/questions_test.jsonl`, `eval/questions_draft.jsonl`, `eval/questions_handmade.jsonl` and the grader check sets
    - the git-ignored `eval/sealed_m5/questions_m5.jsonl`, read by name
    - the question templates in `src/procrisk/questions.py`, up to their last "?"
    - quoted phrases of at least 5 content words in `specs/004-ai-router/`, `specs/005-level3-search/` and the router prompt. Shorter phrases are ordinary shapes that the brief asks the writer to use, so they are left out (PR #142 review)
    - at the freeze, the new router prompt

    A missing source stops the check. An error names a file, a line and a field, never text.

    The writer runs it with `M6_OVERLAP_QUESTIONS` pointing at its file. It prints the IDs of close matches in the writer's own transcript, so they can be rewritten. The writer reports only pass or fail with the counts.
  - Then the seal: the SHA-256, the counts, the wording check and the key check go in `eval/test_set_m6_seal.json`, and the eight blocks go in `.claude/settings.json` only with the owner's own yes (AGENTS.md).
  - The owner checks 8 keys after the unseal and before the paid runs on the set.
- **Rationale**: the M5 keys rested mostly on one word, so that set measured "does the filing mention X" best (`docs/LIMITS.md`). Questions about meaning test what the term search cannot do alone. The blind teams and the judges are the guard on the harder keys.
- **Alternatives considered**: reuse the M5 set (the builder has studied its misses). Keys for meaning questions from one agent (no second reading). The owner writes the questions (owner time).

## R7. Baselines

- **Decision**: Level 3 stays as M5 built it, with the AI router, and Level 4 is a level of its own: `level` value 4 in the API and `--level 4` in the run script (D74). So Level 3, Level 4 and Level 2 run on the new set side by side. On the 50 old test questions, M5's baseline is the M2 Level 3 test log (`plan.md`, measurement outline, the owner's choice "A then").
- **Rationale**: SC-001 compares M6 with M5 on the kinds both can answer, which needs both on the same day. Level 2 shows what the new path is really compared with on its own kind (SC-002).
- **Alternatives considered**: compare with the M5 run logs from 1 Dec (another set, so not comparable).

## R8. Freeze and measurement rules

- **Decision**: a new section of `eval/level3_freeze.json` records the hash of every Level 3 file that changed, plus the router prompt, before the paid runs on the set, as in M5 (D61, D63). That includes at least `ai_router.py`, `router.py`, `nodes.py`, `assemble.py`, `graph.py`, `budget.py`, `wiring.py`, the file that holds the exact search, and `scripts/run_answers.py` if it changes. The M5 section keeps its hashes, so the M5 baseline is shown unchanged. `measurement-rules.md` is written before the unseal (task T8) and is not changed after it without the owner's yes.
- **Rationale**: the freeze shows that the measured code is the code in the record. Rules written before the unseal cannot be fitted to the results.
- **Alternatives considered**: write the rules after the runs (they could then be fitted to the results).
