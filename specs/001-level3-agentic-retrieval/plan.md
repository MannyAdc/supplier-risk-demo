# Implementation Plan: Level 3 agentic retrieval

**Branch**: `docs/m2-spec` (planning) | **Date**: 2026-11-25 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-level3-agentic-retrieval/spec.md`

## Summary

Level 2 fails where one answer needs several filings: 0 of 8 cross-company questions right, and
4 of 5 "both years" questions answered "only the newer year" (D18). Level 3 adds a small agent
that sees only the question text: route it (rules), and on the two-year and many-companies paths
search each needed filing in turn, judge each filing with a checked quote, re-search once if
needed, then assemble the answer or refuse. All other questions take the unchanged Level 2 path.
It is measured on the 148 development questions and, frozen, on a sealed test set of about 50
questions written before any tuning (research R9). The XBRL lookup is deferred (R7).

## Technical Context

**Language/Version**: Python 3.13 (existing `.venv`)

**Primary Dependencies**: existing (boto3, psycopg, FastAPI) plus LangGraph 1.2.24 for control
flow only (research R1)

**Storage**: existing Postgres with pgvector (chunks, vectors, XBRL facts). No new store.

**Testing**: pytest. Node functions are tested without LangGraph and without AWS (fake model,
fake retrieval). The graph is tested end to end with fakes.

**Target Platform**: the developer's Windows laptop and Docker Compose. GitHub Actions for checks.

**Project Type**: Python library plus scripts plus the existing FastAPI service

**Performance Goals**: median under 60 seconds per question (SC-006)

**Constraints**: USD 3 per full run (FR-008); model calls per question capped by path (Level 2
path 1, two years 4, many companies 30), one re-search per filing with a code-built keyword query
(R6); calls run one after
another so both caps are exact; no automatic retries; the agent sees only the question text
(FR-011); no XBRL lookup (R7)

**Scale/Scope**: 40 filings, 148 development questions, about 50 test questions

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How the plan meets it | Status |
|---|---|---|
| I. Evidence-backed answers | Every company or year named needs a passing quote from its filing (FR-003). Refusals name the filings searched (FR-004). | Pass |
| II. Measured escalation | Level 3 exists because of two measured Level 2 failures (D18). Results are compared per type with Levels 0 to 2, negative results included (FR-007). | Pass |
| III. Test-first, reviewed changes | Each task starts with a failing test. The agent sees only the question text, proved by a test (FR-011). The test set is sealed before tuning, no level runs on it before the freeze, and only the owner unseals it (R9). | Pass |
| IV. Cost and account safety | Estimate before each paid run, USD 3 cap per run, named models, no new cloud resource. | Pass |
| V. Sources and honest records | LangGraph facts read on its official pages (R1). Step logs per question (FR-006). Mistakes go to `BUILD_LOG.md`. | Pass |

Re-check after Phase 1 design: still passes. The one added dependency is justified below.

## Project Structure

### Documentation (this feature)

```text
specs/001-level3-agentic-retrieval/
├── plan.md              # This file
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/           # Phase 1: API and run-log formats
└── tasks.md             # Phase 2 (speckit-tasks)
```

### Source Code (repository root)

```text
src/procrisk/
├── agent/
│   ├── __init__.py      # run_level3(question_text, ...): the only entry point (FR-011)
│   ├── router.py        # rules: Level 2 path, two-year mention, many companies
│   ├── nodes.py         # plain functions: search one filing, judge, re-search, assemble, refuse
│   ├── graph.py         # LangGraph StateGraph wiring the nodes (control flow only, sequential)
│   └── budget.py        # run-level cost meter and cap, per-question call caps
├── answer.py            # existing: call_model, prompts, quote checks (reused)
├── retrieve.py          # existing: level2 with Filters.accessions (reused)
└── api.py               # existing: /ask gains level 3

scripts/
├── run_answers.py            # existing: gains --level 3 and --max-calls (dev set only until unsealing)
└── score_answers.py          # existing: gains type D recall and quote-per-name metrics (R10)

config/prices.json            # new: model prices with source and read date (R8)
eval/sealed/                  # git-ignored: the sealed test set and its build script, written by
                              # a separate session (R9)
eval/test_set_seal.json       # committed: SHA-256, counts per type, "unsealed": false

tests/
├── test_agent_router.py
├── test_agent_nodes.py
├── test_agent_graph.py
├── test_agent_budget.py
├── test_agent_sees_text_only.py
└── test_test_set_seal.py
```

**Structure Decision**: one package `procrisk.agent` beside the existing modules. The existing
retrieval, answer and quote-check functions are reused, not copied.

## Complexity Tracking

| Addition | Why needed | Simpler alternative rejected because |
|---|---|---|
| LangGraph dependency | Explicit graph for routing, the loop over filings, the capped re-search and the merge, with step logging at node boundaries (R1) | A plain Python loop would hand-write the same state handling, and the flow would be harder to review. The graph holds no business logic, so it can be replaced. |
| A sealed fresh test set (about 50 questions) | Results tuned on the same questions overstate the gain (FR-009, owner's choice C) | A split of the 148 questions was cheaper but weaker. The owner chose C. The seal keeps the test set out of the building agent's view. |
