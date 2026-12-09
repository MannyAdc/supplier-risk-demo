# Tasks: Level 3 agentic retrieval

**Input**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`.
Revised after the fresh review on 25 Nov 2026.

Rules for every task (AGENTS.md): red then green (failing test committed alone first), one change
per pull request, one fresh review per pull request, the owner merges. A task marked **(paid)**
starts only after the owner's yes to that run's cost estimate.

Hours are guesses, revised upward after the review (see Estimate).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency)
- **[Story]**: US1 two years, US2 many companies, US4 refuse (US3, the XBRL lookup, is deferred)

## Phase 1: Test set and guards (blocking, before any Level 3 tuning)

- [ ] T000 Add `eval/sealed/` to `.gitignore`, in a pull request the owner merges before T001, so nothing the separate session writes there can be committed. (about 0.1 h)
- [ ] T001 A **separate Claude Code session** (started from this one, with a brief) writes about 50 test questions with facts, terms and topics not in the 148 development questions, has its own fresh reviewer agent check every key against the filing text, fixes the findings, and saves the questions and its build script only in git-ignored `eval/sealed/`. It reports back only the SHA-256 and counts per type. The building session never reads its files or transcript (R9). (about 3 to 4 h, in that session)
- [ ] T002 Seal: commit `eval/test_set_seal.json` (SHA-256, counts per type, `"unsealed": false`), deny rules in `.claude/settings.json` for reading `eval/sealed/` (the Read tool and shell commands naming it), and `tests/test_test_set_seal.py`: the seal file exists, the deny rules exist while `"unsealed"` is false, and if the sealed file is present its SHA-256 matches (it passes when the file is absent, as in CI). (about 0.5 h)
- [ ] T003 [P] Add `langgraph==1.2.24` to `requirements.txt`, record the packages it pulls in, confirm GitHub checks pass. (about 0.3 h)
- [ ] T004 [P] `config/prices.json` (prices with source and read date, from D12) and `src/procrisk/agent/budget.py`: run meter (refuses a call whose worst case could pass the cap) and per-question call caps by path. Tests in `tests/test_agent_budget.py`. (about 0.7 h)
- [ ] T005 [P] New metrics in `scripts/score_answers.py` (R10): type D company recall and wrong companies, and a passing quote for every named company or year. Rescore the existing Level 2 development logs (no model cost) and record the baselines. (about 1 h)

**Checkpoint**: the test set is sealed before any Level 3 prompt exists, and the baselines use the new metrics.

## Phase 2: Foundation

- [ ] T006 Entry point `run_level3(question_text, ...)` in `src/procrisk/agent/__init__.py` (it accepts a string only), and `tests/test_agent_sees_text_only.py`: `run_level3` raises on anything but a string, and a guarded question record (answer, evidence, options, alternatives, tickers and fiscal-year fields raise when read) goes through the helper that turns a record into a call, without an error (FR-011). T010 reuses that helper in the run script. (about 0.7 h)
- [ ] T007 Router in `src/procrisk/agent/router.py` (R3): rules for `level2`, `two_years` and `many` from the text only, accessions from the filings table. `tests/test_agent_router.py` routes all 148 development questions and checks every A, B, C and P question takes the `level2` path. (about 1 h)
- [ ] T008 Node functions in `src/procrisk/agent/nodes.py`: search one filing (reusing `retrieve.level2` with `Filters.accessions`, one question vector reused), judge one filing (verdict plus quote, quote checked), re-search once, assemble, refuse. Step records per the data model. Tests with a fake model and fake retrieval in `tests/test_agent_nodes.py`. (about 2 h)
- [ ] T009 Graph in `src/procrisk/agent/graph.py`: LangGraph `StateGraph`, a sequential loop over filings, a conditional edge to re-search or move on, its own recursion limit, call caps from T004, `not_searched` when a cap is reached. End-to-end test with fakes in `tests/test_agent_graph.py`. (about 2 h)
- [ ] T010 `scripts/run_answers.py`: `--level 3` on the development set only (no option for the test set), `--max-calls` counting Level 3 model calls, the run budget, and a dry run that estimates cost per path. Before any model call, the script compares the live filings table (accession, ticker, fiscal year) with `data/filing_list.json` and stops if they differ (owner's decision on the PR #14 review, 25 Nov 2026). (about 1 h)
- [ ] T011 [P] Extend the prompt-leak test in `tests/test_answer.py` to the Level 3 judgement prompt. (about 0.3 h)

**Checkpoint**: Level 3 runs end to end on fakes, sees only the text, and a dry run prints a cost estimate.

## Phase 3: User Story 1, two years (P1)

- [ ] T012 [US1] Failing tests on fakes for "both", "only newer", "only older", "neither" and a `not_searched` filing, then the assemble step for two findings. (about 1 h)
- [ ] T013 [US1] **(paid)** Smoke run on the 15 development R mention questions (60 calls at most, about USD 0.10 to 0.20, a guess). Compare with Level 2 (SC-001). (about 0.5 h)

## Phase 4: User Story 2, many companies (P2)

- [ ] T014 [US2] Failing tests for a company list built from findings (each listed company needs a passing quote, `not_searched` reported), then the code. (about 1 h)
- [ ] T015 [US2] **(paid)** Smoke run on the 8 development type D questions (about 240 calls at most, about USD 0.50 to 0.80, a guess). Compare with Level 2 (SC-002). (about 0.5 h)

## Phase 5: User Story 4, refuse instead of guess (P1)

- [ ] T016 [US4] Failing tests: no evidence gives a refusal that names the filings searched, and a failed search is never reported as "no". Then the code. (about 0.5 h)

## Phase 6: API

- [ ] T017 [P] `/ask` accepts level 3 and returns `route`, `filings_searched`, `step_count` and `cost_usd` with typed response models (contracts). Tests in `tests/test_api.py`. (about 1 h)

## Phase 7: Development run and freeze

- [ ] T018 **(paid)** Level 3 on the 148 development questions (cap USD 3). Fix only on the development set, with each fix in its own pull request. Up to two more development runs, each with its own yes. (about 2 to 4 h of fixing)
- [ ] T019 Freeze: record the commit of Level 3's prompts and settings in `docs/DECISIONS.md`. The separate session runs the prompt-leak check of the frozen prompts against the test keys and reports only pass or fail. On a fail, only the offending example constant changes, recorded in `docs/DECISIONS.md`, and the freeze is redone. (about 0.5 h)

## Phase 8: Unseal, test runs, report

- [ ] T020 Unseal: Claude writes a pull request that sets `"unsealed": true` in the seal file, removes the `eval/sealed/` deny rules, and adds a test-set option to `scripts/run_answers.py` that refuses a file whose SHA-256 does not match the seal. It needs no read of the file. The owner merges it. (about 0.5 h)
- [ ] T021 **(paid)** Levels 0 to 2 on the test set (about USD 0.40 at the measured rates).
- [ ] T022 **(paid)** Level 3 on the test set, once (cap USD 3).
- [ ] T023 Report per type, development and test, next to Levels 0 to 2, with cost per type and negative results, in `README.md` and `docs/DECISIONS.md`. Commit the test file itself in this pull request. (about 1 h)
- [ ] T024 "Done" audit: a fresh read-only reviewer checks every figure and claim in the Markdown files against the results files (AGENTS.md). (about 0.5 h)

## Dependencies

- T000 comes first. T001 and T002 come before T006 to T024. No Level 3 prompt exists before the seal.
- T003, T004 and T005 can run beside T001.
- T006 to T011 come before the user stories. US1 and US2 can follow in either order. US4 builds on both.
- T021 and T022 come only after T019 (freeze) and T020 (unseal).

## Estimate

About 21 to 26 h of work, plus waiting for reviews and merges. That is above the project plan's
16 h for M2. The review found the first estimate optimistic: 50 keyed and reviewed questions,
about 20 reviewed pull requests, and a fixing loop on the development set. A new M2 budget
needs the owner's approval with the build go-ahead [guess, based on M1 so far].

Money, each run approved separately [guess]: smoke runs about USD 0.60 to 1.00, development runs
up to USD 3 each (one to three), the test runs about USD 0.40 plus up to USD 3. In total about
USD 4 to 13.
