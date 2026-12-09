# Feature Specification: Level 3 search and the many-companies two-year path (M6)

**Naming (D74).** M6's version of Level 3 is called Level 4, and the graph-augmented level moves to Level 5. These files were written before that decision. Where they say Level 3 for what M6 builds or measures, including "M6's Level 3", they mean Level 4. "M5's Level 3" is Level 3, as live since 2 Dec 2026. File, folder and setting names (`005-level3-search`, `eval/level3_freeze.json`, `LEVEL3_ROUTER`) keep their names.

**Feature Branch**: `docs/m6-stage1-plan`

**Created**: 2026-12-02

**Status**: Draft (M6 stage 1, approved by the owner on 2 Dec 2026, "Yes, approve M6 stage 1"). Stage 2 approved the same day: "Approve M6 stage 2" (AGENTS.md rule 12)

**Input**: summarised from the owner's chat, 1 and 2 Dec 2026: give Level 3 the checking agents' best tool, an exact text search inside each filing, with the search terms chosen by the model, not by fixed rules. Add the missing path for "which companies, across two years". Keep the cheap model and the spending limits. Measure it on a new hidden set that also holds questions about meaning, so the plan is not built for the test. Say "a cheaper agentic RAG with higher performance" only if the measurement shows it.

## Background

The M5 answer run with the AI router got 27 of 48 hidden questions right (D70). The analysis in `analysis.md` traced every lost answer [tested]:
- The search inside a filing missed the passage the key rests on in 18 filings. In 15 of them the second search ran, but its query is every word of the question joined with "or".
- 9 filings were never searched, because Level 3 has no path for many companies across two years (D69).
- In 3 filings the passage was found, but the judge said no.
- A whole-word term search, with the key's own word as a stand-in term, finds the passage in all 18 missed filings, with a median of 1 matching chunk per filing, and within a cap of 4 chunks in 17 of 18. This is an upper bound, because a model may choose worse terms.

The checking agents in D70 did far better than the tool, mainly because they searched every line for the exact term and then read the hits.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A mention one search by meaning misses is still found (Priority: P1)

A visitor asks "Which companies mention Iran in their fiscal 2025 reports?". Today the search by meaning brings back the top chunks of each filing, and a single sentence about Iran in a long filing is missed. With M6, the model also names search terms ("Iran", "Iranian"), code runs an exact search for them inside each filing, and the judge reads those chunks too.

**Why this priority**: it is the largest measured loss (18 of the 30 lost filings).

**Independent Test**: replay the M5 misses with fake model replies that name the terms, and check that the passages reach the judge. Then measure on the new hidden set.

**Acceptance Scenarios**:
1. **Given** a filing whose only mention is one sentence, **When** the model names the term, **Then** the chunk with that sentence reaches the judge.
2. **Given** the model names no term, or a term that matches nothing, **When** the search runs, **Then** the path works as today (search by meaning only), and the route note says so.
3. **Given** a term that matches many chunks, **When** the search runs, **Then** at most a fixed number of chunks reach the judge, ranked, and the cap is stated.

### User Story 2 - "Which companies, across two years" has a path (Priority: P1)

A visitor asks "Which companies mentioned hydrogen in both fiscal 2024 and fiscal 2025?" or "Which companies wrote about wildfires in fiscal 2024 but dropped the topic in fiscal 2025?". Today these go the Level 2 way and fail. With M6, each company's filing for each year is searched and judged, and code builds the list for the relation the question asks.

**Why this priority**: 4 of the 21 wrong answers.

**Independent Test**: fake judge verdicts for a few companies and two years, and check the list for each relation.

**Acceptance Scenarios**:
1. **Given** verdicts for both years, **When** the relation is "both", "only the older year", "only the newer year" or "either", **Then** code lists the right companies.
2. **Given** a company that holds only one of the two years, **When** the list is built, **Then** that company is reported apart, not counted as yes or no.
3. **Given** the question names more than two years, **When** it is routed, **Then** it goes the Level 2 way, as today.

### User Story 3 - A fair measurement on new questions, including questions about meaning (Priority: P1)

**Why this priority**: the project rule (constitution, Principle II). The M5 set has been seen, so it can only check for harm.

**Independent Test**: a separate session writes and seals a new set before the new prompts exist. Agent teams check its keys before the seal, and the owner checks a sample. M5's Level 3, M6's Level 3 and Level 2 run on it. The scores and costs are reported, whatever they show.

### User Story 4 - The README claim is earned (Priority: P2)

"A cheaper agentic RAG with higher performance" goes into the README only if the measurement shows it, with the agent-team upper bound and the cost per question next to it.

### Edge Cases

- A term the model names appears in a company name or an unrelated phrase ("Iran" inside "Antiperspirants" is not matched by a word search, but "AI" can match many things). The judge still decides, and the term search only adds chunks.
- A question with no nameable term ("Which companies worry about their suppliers?"). The search by meaning stays, and the measurement reports such questions apart.
- A filing that is missing for one of the two years (WMT and COST hold fiscal 2025 and 2026, not 2024).
- A many-companies two-year question needs 34 filings for fiscal 2024 and 2025 (14 companies hold both), 26 for fiscal 2025 and 2026, and 40 filings for "their last two" reports. Each filing is one judge call.
- For fiscal 2025 and 2026, 14 of the 20 companies hold no 2026 filing, so most companies are reported apart (decision 7 in `plan.md`).
- The refusal flag on a clear "no" (`N-L-05`).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: On the per-filing paths, the model MUST be able to name up to a fixed number of search terms for the question. Code MUST run an exact search for them inside each filing and pass the matching chunks to the judge, next to the chunks found by meaning.
- **FR-002**: The search terms MUST come from the model's reading of the question. No word list or pattern per question type in code.
- **FR-003**: Every term search MUST be logged in the run log and shown in the route note: the terms, and how many chunks each matched.
- **FR-004**: A new path MUST answer "which companies" questions across two named or implied years, for the relations "both", "only the older year", "only the newer year" and "either". Other relations go the Level 2 way.
- **FR-005**: The per-question spending cap (USD 0.25), the per-switch-on limit (USD 1) and the monthly limit (USD 3) MUST still hold. The worst case of the new path MUST be priced before any paid run.
- **FR-006**: The M5 Level 3 (AI router, as frozen in M5) MUST stay selectable as the measured baseline. It stays Level 3, and M6's version is Level 4, a level of its own (D74).
- **FR-007**: A new hidden set MUST be written and sealed by a separate session before the new prompts exist, MUST include questions that need meaning, not only a word, and its keys MUST be checked by agent teams before the seal and by the owner on a sample before any paid run.
- **FR-008**: Each paid run needs the owner's yes on a dry-run cost (AGENTS.md rule 6).

### Key Entities

- **Search terms**: the words or short phrases the model names for one question.
- **Term hits**: the chunks of one filing that an exact search for the terms finds, with their count.
- **Two-year relation**: "both", "only the older year", "only the newer year" or "either".

## Success Criteria *(mandatory)*

The decision rules are written in full in `measurement-rules.md` before the new set is unsealed, and are not changed after the unseal without the owner's yes (as in M5).

- **SC-001**: The term search is judged on the three kinds both versions can answer (many companies, one company over two years, other), 36 questions of the new set. There, M6's Level 3 answers more questions correctly than M5's Level 3, with an exact McNemar p below 0.05. The many-companies two-year kind is left out, because M5 has no path for it and would lose those questions for that reason alone (PR #138 review). If SC-001 fails, it is reported as a negative result.
- **SC-002**: The new path is judged on its own kind, many companies over two years: M6 answers more of those questions correctly than M5, which sends them the Level 2 way, so the comparison is effectively against Level 2. The Level 2 run on the same questions is reported next to it.
- **SC-003**: No harm: on the M5 set and the 50 old test questions, M6 gets no fewer right answers than M5 on any kind, by more than run noise as measured in M5. M5 never answered the 50 old questions, so there M5 means the M2 Level 3 test log, `eval/runs/20261125_2316_level3_deepseek.v3.2_test.jsonl`: the AI router picks the same routes for all 50 (D69), and the search inside each filing is unchanged (`plan.md`, measurement outline).
- **SC-004**: The cost per question stays under the USD 0.25 cap in every run. The median cost and time per question are reported against M5.
- **SC-005**: The rate of "not retrieved" per searched evidence filing falls against M5, measured as in `analysis.md`. A rate per searched filing is used, not a share of all losses, because the new path removes most "not searched" losses and would make that share rise even if the search helped (PR #138 review).

## Assumptions

- A whole-word match in Postgres over the chunks of one filing serves the exact search, so no new AWS resource is needed (`research.md` R2). The full-text search (`websearch_to_tsquery`) is not used for it, because it matches word stems and drops stop words (PR #138 review) [inference, to be tested in stage 2 task T3].
- DeepSeek V3.2 stays the model, at the price read on 2 Dec 2026 (`price-check.md`).
- The owner does the release, as in M5.
