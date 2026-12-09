# Research: Level 3 agentic retrieval

Phase 0 of the plan. Sources read on 25 Nov 2026 unless marked. Tags: [read] official page,
[tested] a real run in this project, [inference] reasoning. Revised after the fresh review on
25 Nov (PR #5): R1, R3, R5, R6, R7 and R9 changed, and R10 was added.

## R1. Orchestration: LangGraph or plain Python

- **Decision**: LangGraph `StateGraph` for the control flow only. Retrieval, model calls, the
  quote check and scoring stay in the existing `procrisk` functions, called from small node
  functions that can be tested without LangGraph. Filings are searched one after another in a
  loop (a conditional edge back to the search node), not in parallel.
- **Rationale**: The flow has a router, a loop over filings, a judgement with a capped re-search,
  and a merge of findings. LangGraph gives shared state in channels with reducers (for example,
  appending findings), and `add_conditional_edges` for routing and looping [read, LangGraph docs,
  "Graph API overview"]. Node boundaries give a natural place to log every step (FR-006).
  LangGraph is also named in the project plan, which is a demonstration reason, stated openly.
- **Why not parallel `Send` fan-out**: `Send` invokes nodes dynamically for fan-out [read, same
  page]. Parallel branches make the per-question call cap and the run spending cap harder to
  enforce exactly, and make the step order differ between runs (review finding 3). The loop costs
  time: about 21 calls of about 3 seconds for a 20-company question, about 60 seconds
  [inference from the measured 3 seconds per call]. Only 8 development questions take that path,
  so the median stays well under 60 seconds.
- **Alternatives considered**: A plain Python loop, with no new dependency. Rejected because
  the routing, loop, re-search and merge would be hand-written state handling, and the graph
  makes the flow explicit for review and for the explain-aloud sheet. The dependency is tracked
  under Complexity Tracking in the plan.
- **Facts [read, pypi.org/project/langgraph]**: version 1.2.24, released 20 Nov 2026, MIT
  license, requires Python 3.10 or later, classifiers include Python 3.13. The default recursion
  limit is 10,007 super-steps [read, Graph API overview], so the graph sets its own limit.
  Not read: the full dependency list. Task T003 installs it and records what it pulls in.

## R2. Model calls

- **Decision**: Keep `procrisk.answer.call_model` (boto3 Converse, one attempt, no retries).
  No LangChain model wrapper.
- **Rationale**: It already enforces the cost rules (named model setting, no retries, token
  counts from the reply) [tested, two answer runs on 25 Nov].
- **Alternatives considered**: `langchain-aws` chat models. Rejected: a second way to call
  Bedrock, more dependencies, and retry behaviour that would need to be checked and switched off.

## R3. Routing a question

- **Decision**: Rules only, from the question text (FR-011), into three paths:
  - **two-year mention**: one company and two fiscal years named in the text, plus wording like
    "which of ... 10-Ks ... mention".
  - **many companies**: "which companies" or "which of the companies" with no single company.
  - **Level 2 path**: everything else, answered exactly as Level 2 does today. That includes
    type C numeric change questions, which name one company and two years but are not mention
    questions (review finding 4).
- **Rationale**: Free, fast and testable. Types A, B, C and P keep Level 2's measured behaviour,
  which protects SC-003. A test routes all 148 development questions and checks every A, B, C
  and P question takes the Level 2 path.
- **Alternatives considered**: A model router. Rejected for cost and because its mistakes would
  be harder to test.

## R4. Searching each filing

- **Decision**: Reuse `retrieve.level2` with the existing `Filters.accessions` restriction, one
  call per filing. The question is embedded once and the vector is reused for every filing. The
  accessions come from the filings table, looked up by the companies and years parsed from the
  question text, never from the question's stored metadata (FR-011).
- **Rationale**: No new store and no extra embedding cost [tested, the filter exists].
- **Alternatives considered**: One search with a larger k. Rejected: measured to miss companies
  even at 20 passages (type D 0.35 to 0.39) [tested, D13 and D18].

## R5. Judging evidence

- **Decision**: On the two multi-filing paths, one short model call per filing returns "yes or
  no" plus a quote. The answer is assembled from the findings by code (which companies or years
  have a "yes" with a passing quote), with no final model call.
- **Cost**: Level 2 costs about USD 0.003 per question [tested: 626,137 input and 24,191 output
  tokens for 148 questions on 25 Nov]. A judgement call sees one filing's passages, so it should
  cost about the same [inference]. A 20-company question then costs about USD 0.06 to 0.09, and a
  two-year question about USD 0.006 to 0.012 [inference].
- **Alternatives considered**: One big prompt with all filings' passages. Rejected: the same
  one-filing bias Level 2 showed.

## R6. Caps

- **Decision**: A re-search uses a keyword query built by code from the question text (no model
  call), then one judgement call. So every re-search costs exactly one model call. Model calls per
  question: Level 2 path 1 (the unchanged Level 2 answer), two-year path 4 (2 judgements, up to 2
  re-searches), many-companies path 30 (20 judgements, up to 10 re-searches). At most one
  re-search per filing. When a cap is reached, the filings not yet searched are reported as
  "not searched". The run-level meter (R8) is checked before every call.
- **Rationale**: Predictable worst case for the USD 3 cap, and one way to count a re-search
  (second review). Worst case for the 148 development questions: 125 x 1 + 15 x 4 + 8 x 30 = 425
  calls, about USD 1.28 at USD 0.003 per call [inference].

## R7. XBRL lookup

- **Decision**: Deferred out of M2.
- **Rationale**: Every figure question in both sets is keyed from XBRL, so the lookup would be
  off in every scored run and could not be evaluated. No measured failure calls for it
  (constitution, principle II) (review finding 7).

## R8. Spending cap

- **Decision**: A run-level meter adds the cost of every call from the tokens in the reply and
  the prices in `config/prices.json` (with source and read date). A call is not started if the
  worst case for it could pass USD 3. The run then stops and says so.
- **Rationale**: FR-008. Prices: DeepSeek V3.2 Sydney USD 0.6386 per million input and USD 1.9055
  per million output, Titan USD 0.026004 per million [read, D12].

## R9. The sealed test set

- **Decision**:
  1. A **separate Claude Code session**, started from this one with a short brief, writes about
     50 new questions (facts, terms and topics not in the 148 development questions) and has its
     own fresh reviewer agent check every key against the filing text. It saves the questions
     and its build script only in the git-ignored folder `eval/sealed/`, and reports back only the
     SHA-256 and counts per type. The building session never reads its files or its transcript.
  2. Seal: commit `eval/test_set_seal.json` (SHA-256, counts per type, `"unsealed": false`) and
     local blocks in `.claude/settings.json` so Claude Code cannot read `eval/sealed/` (the Read
     tool, and shell commands naming the folder). A test fails if those blocks are missing while
     the seal file says `"unsealed": false`, so removing them shows in a pull request diff.
  3. Build and tune on the development set only. No level is run on the test set before the
     freeze.
  4. Freeze Level 3 (record the commit). The separate session runs the prompt-leak check of the
     frozen prompts against the test keys and reports only pass or fail. On a fail, only the
     offending example constant changes, recorded in `docs/DECISIONS.md`, and the freeze is
     redone.
  5. Unseal: Claude writes a pull request that sets `"unsealed": true`, removes the blocks and adds
     a test-set option to the run script that checks the file's SHA-256. It needs no read of the
     file. The owner merges it.
  6. Run Levels 0 to 3 on the test set once. The report pull request then commits the test file.
- **Rationale**: FR-009, the owner's choice C. The test set stays out of the building session's
  view, and no test result is visible before the freeze (review findings 2 and, second review, 1).
- **Limits**: The seal is best effort. Local blocks match command text. The separate session is
  the same kind of model as the builder: a separate session, not an independent person. Both are
  reported.

## R10. New metrics on existing logs

- **Decision**: Extend `scripts/score_answers.py` with company recall and wrong companies per
  type D question (the existing `evaluate.set_scores` already gives precision and recall), and a
  "passing quote for every named company or year" check. Rescore the existing Level 2 logs with
  them at no model cost.
- **Rationale**: SC-002 and SC-004 need these metrics, and FR-007 needs the same scoring for all
  levels (review finding 5).
