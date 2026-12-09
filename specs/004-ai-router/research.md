# Research: An AI router for Level 3 (M5)

Each item gives a decision, its rationale and the alternatives. Facts about the code were read on 1 Dec 2026 [read: the files named]. Figures that are guesses are tagged [inference].

## R1. The router call and its reply

- **Decision**: one call to the answer model (`ANSWER_MODEL`, today `deepseek.v3.2`) per Level 3 question, temperature 0, a small output limit (about 150 tokens). The prompt holds:
  - the task: choose one of three paths, with one plain example per path
  - the 20 companies as `TICKER: name, other names` from `config/companies.json`
  - the fiscal years held for each company, from the filings table
  - the question text, marked as data, not instructions

  The reply is one JSON object: `{"path": "many" | "two_years" | "level2", "tickers": [...], "fiscal_years": [...]}`. The exact shape is in `contracts/router.md`.
- **Rationale**: the server's role already allows this model, so there is no template change and no stack update (spec FR-005, FR-013). JSON with three fixed path names is easy to check in code. Temperature 0 makes runs as repeatable as the model allows.
- **Alternatives considered**: Nova 2 Lite (cheaper, but the server's role does not allow it, so it would need a stack update and owner console time). Asking the model for free text (harder to check). Letting the model write the whole route, including the filings (the code already builds those well).

## R2. What code checks after the reply

- **Decision**: code accepts only:
  - a `path` that is one of the three names
  - `tickers` that are keys in `config/companies.json`, without duplicates
  - `fiscal_years` that are whole numbers held for those companies in the filings table

  Anything else is dropped, including a year in the reply that no filing holds. Code then builds the route with the same rules the keyword router uses today, plus one new case:
  - **two years:** exactly one company and two held fiscal years, giving that company's two filings
  - **two years, one company and no fiscal years** (new): that company's two filings, for wordings such as "in both of its last two filings". If the company does not hold exactly two filings, the route does not fit
  - **many:** no single company, and at most one year, giving the newest filing of each company or the named year
  - **a year named in the question text that no filing holds:** the existing "outside" refusal, with no call. These years come from `extract_filters` on the question text, as today, not from the model's reply, so a year the model invents can never refuse a valid question. The check runs only when the checked path is "many" or "two_years", as the keyword router does it only for mention questions

  If the checked reply no longer fits its path (for example, two years but no valid company), the question takes the Level 2 path.
- **Rationale**: the model only classifies. Every filing searched still comes from the filings table, as in M2 (M2 FR-011). A model mistake can narrow a route but never invent a filing. The case with no years named is new because the keyword router could not see "both" without two years, and US1 needs it.
- **Alternatives considered**: trusting the model's companies as written (a typo or an invented company would reach the search). Matching names again with the old alias rules (it would bring back the wording limit the router is meant to remove).

## R3. Failing safe

- **Decision**: these all lead to the Level 2 path, with the reason in the route note:
  - a reply that is not valid JSON or has the wrong shape
  - an unknown path
  - a call error (one attempt only, AGENTS.md rule 6)
  - a reply whose checked contents do not fit its path

  A spending cap reached before the router call gives the existing refusal, as for any call today.

  This holds for a visitor's question. In an evaluation run (`scripts/run_answers.py`, the routing score), a router call error stops the run, as every other call error does (AGENTS.md rule 6). A reply that is not valid or does not fit is not an error. The question takes the Level 2 path, the run log records the `fallback`, and the routing score counts it as a routing miss, even when the Level 2 path was the correct one. So a fallback can never score as a correct route.

  Code catches only replies it cannot use. A valid reply with the wrong path is not caught. The measurement counts those (R8).
- **Rationale**: the Level 2 path is the measured baseline, and it costs one call. A wrong per-filing path can cost up to 30 calls and give a confident wrong list (spec, User Story 3).
- **Alternatives considered**: falling back to the keyword router (it would hide router failures in the measurement). Refusing the question (worse for the visitor than a Level 2 answer).

## R4. Keeping the keyword router as the baseline

- **Decision**: `router.py` is split, so that the route-building part is shared:
  - `build_route(path, tickers, years, filings, refusal_years=..., why=...)` holds today's rules for building a route. The caller passes `refusal_years`, the years that give the "outside" refusal, and the returned route's path is the one to record (D59)
  - the keyword router becomes "find path, companies and years by text patterns, then `build_route`"
  - the AI router becomes "ask the model, check the reply, then `build_route`"

  A setting chooses the router for the app and for `scripts/run_answers.py` (`--router keyword` or `--router ai`). The default stays `keyword` until the measurement is done. A test runs the keyword router before and after the split on all 148 development questions and the 50 test questions, and requires the same route for every one.
- **Rationale**: both routers then build routes the same way, so the comparison measures only how the path, companies and years are chosen.
- **Alternatives considered**: a second copy of the route rules in the new file (two copies drift apart). Deleting the keyword router (there would be no baseline, against the constitution's Principle II).

## R5. Frozen files and the new freeze record

- **Decision**: these frozen files change, each with a reason in the new record:
  - `src/procrisk/agent/router.py`: the split in R4
  - `src/procrisk/agent/graph.py`: it calls the chosen router and records the router step
  - `src/procrisk/agent/wiring.py`: three changes
    - `estimate_question` calls `router.route` today, and `scripts/run_answers.py` does too for the dry run. With the AI router that would be a paid call, so the dry run makes no model call. It gives a range: the low end with every question on the Level 2 path, the high end with every question on the many-companies path, each plus one router call. The routing score (R8) shows the real paths before any answer run
    - `"route"` is added to `CALL_KINDS`, so `count_calls` counts the router call
  - `src/procrisk/agent/budget.py`: the router call gets its own counter, with a cap of one call per question. It does not use the path's `call_cap`, because `CALL_CAPS["level2"]` is 1 and a router call taken from it would block the answer. Its cost still counts against the per-question, per-switch-on and per-month limits
  - `scripts/run_answers.py`: the `--router` option, the free dry run above, and a router call error that stops the run (R3)

  One file that is not frozen also changes: `src/procrisk/api.py` reports `call_cap` from `CALL_CAPS` today, so the route it returns gains the router's own call next to the path's cap.

  New files: `src/procrisk/agent/ai_router.py` and its prompt. Unchanged: `answer.py` (its `call_model` is reused), `retrieve.py`, `nodes.py` (the judge prompt), `assemble.py`, `quotecheck.py`. When the AI router is frozen for the test run, `eval/level3_freeze.json` gets a new section for M5, with the hashes, the router prompt's hash and the reason. The M2 record stays as it is.
- **Rationale**: the freeze rule: a frozen file that changes gets its new hash and the reason in the same pull request, as in `docs/DECISIONS.md` D29 and D31 (`tests/test_level3_freeze.py` fails otherwise).
- **Alternatives considered**: building the AI router without touching frozen files (impossible: the graph has to call it).

## R6. The two open edge cases

- **A "which companies" question that names two fiscal years.** Decision: the Level 2 path, as today. The many-companies answer holds one filing per company, so two years would need a new answer shape. The test set includes at least one such question, with "level2" as its correct path, and the limit is stated.
- **"Both years" with no company named.** Decision: the same. It is a "which companies" question over two years, so it takes the Level 2 path. The test set includes one. Rationale for both: the router replaces how the path is chosen, not what each path can answer. A new answer shape would be new work, with its own measurement.
- **Alternatives considered**: a new "many companies over two years" path (more scope, a new answer builder, more calls per question).

## R7. The hidden natural-wording test set

- **Decision**: a separate Claude Code session, which never sees the router code or prompt, writes 48 questions from local data only, with no paid call. It reads only `data-model.md` and the rules in R2 and R6, plus a short brief with the counts and kinds below and no example wording. It never reads this file, the spec, the contracts or the quickstart, which hold example wordings the builder has seen. The set:
  - 16 "which companies" questions in varied natural wordings, some limited to a subset of companies or a single fiscal year
  - 16 two-year questions in varied wordings, some with the years named and some without
  - 16 questions that belong on the Level 2 path: figures, one passage, ratios, numeric changes, a mention in one named year, and the two edge cases in R6

  Before the seal record is made, the same separate session runs the wording check (`src/procrisk/wording_overlap.py`), which compares each sealed question with every quoted example wording in `specs/004-ai-router/`, and reports only pass or fail with the count of close matches. A close match is rewritten first. At the freeze (S7), the owner runs the check again, now also against the router prompt (AGENTS.md M5 rule).

  Each question has its correct path, companies and fiscal years, and an answer key built from the filings as in M2 (mention keys recomputed from the filing text). The set is sealed before the router prompt exists, as in M2 D21:
  - the file is in a git-ignored `eval/sealed_m5/` folder
  - the SHA-256 and the counts go in `eval/test_set_m5_seal.json`
  - blocks in `.claude/settings.json` stop reads of the folder, and a test checks the blocks while sealed
  - an AGENTS.md rule covers what the blocks cannot
- **Rationale**: the measurement must use wordings the router was not built on (spec, User Story 2). Sixteen per kind keeps the paid runs small and still gives a share per kind.
- **Alternatives considered**: rewording the existing 50 test questions (the building session has seen them). Asking the owner to write the questions (owner time, which the owner wants to keep low).

## R8. Scoring routing before any paid answer run

- **Decision**: routing is scored on its own first, against each question's correct path, companies and years. A question counts as correct only when all three match and no fallback was used (R3). Results are given as counts per kind:
  - the keyword router on the sealed set: free, with no model call
  - the AI router on the sealed set: one small call per question, about USD 0.03 for 48 [inference, see `price-check.md`]
  - the AI router on the 50 old test questions, for spec SC-003: about USD 0.04. This is a regression check, because the building session has seen these questions

  Only after that do the paid answer runs at Level 3 start, each with the owner's yes on a dry-run cost.
- **Rationale**: routing is the thing that changed, and it is the cheapest part to measure. If the AI router does not beat the keyword router on routing, the answer runs can be stopped and the negative result reported.
- **Alternatives considered**: answer runs only (they cost more and mix routing mistakes with answer mistakes).

## R9. Leak guards

- **Decision**: as in M2:
  - the router sees only the question text, the company list and the fiscal years held (spec FR-004)
  - the prompt-leak check in `tests/test_answer.py` also reads the router prompt, in a new router mode. Today `leaks()` flags every ticker and company name, but the router prompt must hold the whole company list. In router mode the check reads only the fixed parts of the prompt (the task and the examples), not the company list or the fiscal years held, which come from `config/companies.json` and the filings table. It still flags answer numbers, text answers, evidence phrases and company names in those fixed parts, so the prompt's own examples use a made-up company, not one of the 20. The example years can match an answer key near the same number at any scale, which can only cause a false flag. If the owner's count at the freeze shows a flag on the router prompt, the example years are changed and the owner runs the check again (PR #122 review)
  - at the freeze, the owner runs that check on the sealed set with `LEAK_CHECK_QUESTIONS` pointing at it, and reports only pass or fail with counts. The blocks refuse any command that names the folder, so the separate session cannot run it then (D28, BUILD_LOG 25 Nov 20:56, and the AGENTS.md M5 rule)
  - the building session never opens the sealed folder before the unseal
- **Rationale**: a router prompt with an example close to a test question would leak (M2 D22).
- **Alternatives considered**: none. The M2 guards worked.

## R10. The Level 2 path's own filters

- **Decision**: unchanged. A question the AI router sends to the Level 2 path is answered exactly as Level 2 answers it today, with its own company and "fiscal year 20XX" rules.
- **Rationale**: this keeps the Level 2 results comparable (spec SC-003). Feeding the router's companies and years into Level 2 would change a measured level.
- **Alternatives considered**: using the AI router's companies and years for the Level 2 filters too. It may help, but it changes Level 2, so it would need its own measurement. It is noted as a possible later idea.

## R11. When the README says "agentic RAG"

- **Decision**: only in the pull request that makes the AI router the default, after the measurement (spec FR-011). That pull request also rewrites the router limit added on 1 Dec 2026 with the measured shares. If the AI router does not beat the keyword router, the default stays, the README says so, and it does not say "agentic RAG".
- **Rationale**: the wording must follow the evidence (constitution, Principle I).
