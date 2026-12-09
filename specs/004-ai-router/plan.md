# Implementation Plan: An AI router for Level 3 (M5)

**Branch**: `docs/m5-stage1-ai-router` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-ai-router/spec.md`

**Stage**: M5 stage 1 (spec, plan, price check), approved by the owner on 1 Dec 2026. This plan writes no product code, makes no paid call and changes nothing on AWS.

## Summary

Replace the keyword match that chooses Level 3's path with one call to the answer model. The model returns the path, companies and fiscal years as JSON. Code checks every field against the company list and the filings table, and any problem sends the question down the Level 2 path. The keyword router stays as the baseline. A separate session writes and seals 48 natural-wording questions before the router prompt exists. Both routers are scored on routing first (cheap), then on Level 3 answers (paid, with the owner's yes). The README says "agentic RAG" only if the AI router is measured better and becomes the default. Details: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.13 (`.venv`), as today.

**Primary Dependencies**: the existing app: FastAPI, LangGraph (Level 3 graph), boto3 for Bedrock, psycopg. No new library.

**Storage**: Postgres with pgvector, unchanged. No table change. New data goes to run logs and a sealed question file.

**Testing**: pytest. Model calls are faked in tests. The fail-safe cases use fake replies (`contracts/router.md`).

**Target Platform**: the laptop for runs, and the same server for the live demo, after one release by the owner.

**Project Type**: web service with a question page, plus evaluation scripts.

**Performance Goals**: the router adds under 5 seconds to the median Level 3 question (spec SC-005).

**Constraints**: one attempt per call. The spending limits stay: USD 0.25 per question, USD 1 per switch-on, USD 3 per month. No new AWS resource and no template change. Frozen files change only with a new freeze record. Every paid run needs the owner's yes on a dry-run cost.

**Scale/Scope**: 20 companies, 40 filings, 48 new sealed questions.

## Constitution Check

*Checked before research and again after the design.*

| Principle | How the plan meets it |
|---|---|
| I. Evidence-backed answers | The answer path and the quote checks do not change. The README wording follows the measurement (research R11). |
| II. Measured escalation | The keyword router is measured first, on the same sealed set, as the failure that justifies the AI router. A negative result is reported, and the default then stays (research R8, R11). |
| III. Test-first, reviewed changes | Each stage 2 task starts with a failing test. The sealed set is written by a separate session, and the router never sees keys (research R7, R9). |
| IV. Cost and account safety | The model is the named setting `ANSWER_MODEL`. No new AWS resource. Every paid run has a dry run and the owner's yes (`price-check.md`). |
| V. Sources and honest records | The price was read on the official page on 1 Dec 2026. Guesses are tagged [inference]. Mistakes go to BUILD_LOG.md. |

Result: no violation. Complexity Tracking is not needed.

## Project Structure

### Documentation (this feature)

```text
specs/004-ai-router/
├── spec.md
├── plan.md              # this file
├── research.md
├── data-model.md
├── quickstart.md
├── price-check.md
├── contracts/
│   ├── router.md
│   └── route-note.md
└── checklists/
    └── requirements.md
```

### Source code (stage 2)

```text
src/procrisk/agent/
├── router.py        # frozen: split into build_route + the keyword router (research R4)
├── ai_router.py     # new: the prompt, the reply checks, the fail-safe path
├── graph.py         # frozen: calls the chosen router, records the router step
├── wiring.py        # frozen: a free dry run, "route" in CALL_KINDS
└── budget.py        # frozen: the router call's own counter
src/procrisk/api.py              # the route note fields and call_cap
src/procrisk/static/ask.html     # "Path chosen by"
scripts/run_answers.py           # frozen: --router keyword | ai, router error stops the run
eval/test_set_m5_seal.json       # new seal record
eval/sealed_m5/                  # git-ignored, the sealed questions
eval/level3_freeze.json          # a new M5 section
tests/                           # the new tests per task
```

**Structure Decision**: the existing single project. The new module sits next to the router it replaces.

## Stage 2 task outline

Each task is its own pull request with red, then green, and one fresh review. The hours are Claude's estimates [inference]. "(paid)" needs the owner's yes on a dry-run cost first.

| # | Task | Hours |
|---|---|---|
| S1 | Sealed-set rules: an AGENTS.md rule, blocks in `.claude/settings.json` and a seal test. The blocks are guard settings, so Claude proposes them and they go in only with the owner's own yes. Then a separate session writes the 48 questions from `data-model.md` and research R2 and R6 only, runs the check against the example wordings, and seals them (research R7) | 2 |
| S2 | Split `router.py` into `build_route` and the keyword router, with the equivalence test on all 198 questions (research R4). `tests/test_router_wording_limit.py` calls `route()`, so it must still pass | 1.5 |
| S3 | `ai_router.py`: the prompt, the reply checks (including two years with no years named, and refusal years from `extract_filters`) and the fail-safe path, tested with fake replies (research R1 to R3) | 3 |
| S4 | Wiring: the router setting, the router's own call counter, `"route"` in `CALL_KINDS`, the graph, the free dry run with a cost range, the API's `call_cap`, `run_answers.py --router`, and a router call error that stops an evaluation run (research R3, R5) | 2.5 |
| S5 | The route note in the API and on the question page (`contracts/route-note.md`) | 1 |
| S6 | The leak check's router mode (research R9). A small development run (paid, about USD 0.1) | 1.5 |
| S7 | Freeze: the new freeze record. The owner runs three checks on the sealed set (D28 route, AGENTS.md): a check that prints only the count (48) and the field names, compared with the list in `data-model.md` so a missing field is added by the writer session before the unseal, the wording check, and the leak check. A flag on the router prompt's example years is a false flag to fix by changing the years, then the owner runs it again (research R9) | 0.5 |
| S7a | Measurement tools, part 1: the scripts load the M5 sealed set (`testset` takes a seal path, an M5 flag on `run_answers.py`, `score_answers.py`, `compare_runs.py` and `eval_retrieval.py`), its field names are mapped (`id`, `kind`), and log names say the set and the router. `run_answers.py` is frozen, so a new freeze record | 2 |
| S7c | Written before the unseal: what a correct route is (the filings `build_route` gives for the expected fields, and the path alone for Level 2-kind questions), the decision rule for "measured better" (counts, an exact McNemar test on the questions where the routers differ, 95% Wilson intervals), and how labels that look wrong are reported. Then the owner unseals | 1 |
| S7b | Question vectors for the 48 sealed questions, after the unseal, because the embedding script reads the questions (paid, about USD 0.0001, Docker needed). They also give retrieval scores | 0.5 |
| S7d | Scorer tests with made-up records of each new question shape, so the scorer judges them right before any paid run, and the hybrid grader for free-text choice answers with its check set (D66; the grader's extra time is noted below the table) | 1 |
| S8 | Routing scores for both routers with a new `score_routes.py`: counts per kind, a confusion table, each fallback as a miss, refusals apart, and the regression check on the 50 old questions, including their full routes against `tests/fixtures/keyword_routes.json` (moved from S7d, D66) (paid, about USD 0.07) | 2.5 |
| S9 | Level 3 answer runs with both routers, and a Level 2 run on the same 48 questions (added by the owner, "Yes, add Level 2", 1 Dec 2026), run back to back (paid, about USD 1.45 to 2.35). Then a comparison of all three runs question by question, routing scored again from the runs' own route steps, differences split into a changed route or run noise, and the router's time and cost per question against spec SC-005. Disputed questions may be rerun (paid, about USD 0.2 to 0.4, with the owner's yes) | 2.5 |
| S10 | Results in `docs/EVALUATION.md`, `docs/DECISIONS.md`, `docs/LIMITS.md`, STATUS and the README ("agentic RAG" only if measured better). The router limit from PR #113 is rewritten with the measured counts, and `tests/test_router_wording_limit.py` is updated to match. The README's old claims (the "6 of 6" result and the results table) are rechecked against the AI router's full routes on the 50 old questions (S7d, S8) | 1.5 |
| S11 | Make the AI router the default if it is better, and one release by the owner (about 20 minutes of console time) | 0.5 |
| S12 | The "done" audit of M5 | 0.5 |

The tasks add up to 24 hours [computed from the rows]. The PR #114 review added work to S1, S3, S4 and S6 (2 hours in all). On 1 Dec 2026 an independent audit of the measurement plan found 12 gaps, and the owner approved about 24 hours ("Approve 24 hours"): S7a to S7d are new, and S8 and S9 grew by 1.5 hours each. The audit gave about 10 hours, and 2.5 hours of it overlap with what S8 and S9 already held [inference]. Review fixes have no line of their own.

The hybrid grader (D66, the owner's yes: "Yes, approve the hybrid, fix all") adds about 2 hours to S7d, so the rows above would add up to about 26 hours. By 17:30 on 1 Dec 2026, stage 2 had used 8.8 hours by the clock since 08:43 [tested: Get-Date and git], waits included, for tasks estimated at 15 hours (S1 to S7a, and S7c). So Claude expects M5 to stay within the approved 24 hours [inference], and will ask the owner before going over.

M5 stage 2 was approved on 1 Dec 2026 ("Approve stage 2") and raised to about 24 hours the same day ("Approve 24 hours"). Owner console time stays at one release, at the end (S11).
