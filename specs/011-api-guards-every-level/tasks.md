# Tasks: The API's guards hold at every level

**Input**: `specs/011-api-guards-every-level/` (spec.md, plan.md, research.md, quickstart.md)

**Tests**: requested (FR-007, AGENTS.md "Red, then green"). Tests of new behaviour come first, in a commit with test files only.

**Estimate**: 1.5 hours for Phases 1 to 6, with the review loop (Claude's rough guess, not checked), part of the owner's 5 hours of 7 Dec 2026. Phase 7 (7 Dec 2026, inside those 5 hours) adds 0.2 hours, Phase 8 0.8 hours and Phase 9 0.7 hours by their task lines, so 3.2 hours by the sum of all task lines (rough guess, not checked). That the bug hunt's time covers Phases 8 and 9 is Claude's reading, left for the owner to confirm, as for PR #232.

## Phase 1: Setup

- [x] T001 Spec, plan, research and quickstart in `specs/011-api-guards-every-level/` (Spec Kit) - 0.2 h
- [x] T002 Check the spec, plan and tasks against each other (the `speckit-analyze` pass) and fix what it finds - 0.05 h (first checked by hand; after the third review the installed command ran and found 3 small gaps between the spec files, all fixed, and the round 2 change made without a red commit, logged)

## Phase 2: Foundational (the failing tests, one commit with test files only)

- [x] T003 Write `tests/test_api_guards.py`: (a) `wiring.make_level2_answer` with a fake model reply of 25 quotes and a `quote_checker` built by `api.bounded_quote_checker` checks 10 and returns 15 as "not_checked" (FR-001, SC-001); (b) with no `quote_checker` it checks all 25 (FR-003); (c) two answers through the same checker clean up each filing once, counted with a monkeypatched `api.normalize` (FR-002, SC-002); (d) `build_deps` and `build_deps4` pass `quote_checker` to the Level 2 path, and `api.make_level3` and `api.make_level4` give it the bounded checker with the shared `api.NORMALIZED` cache; (e) `/search` with an embedder that raises answers 502 JSON with the error's kind and no message text (FR-004); (f) `/ask` at levels 3 and 4 with a run that raises `WorstCaseExceeded` answers with `api.WORST_CASE_MESSAGE` (FR-005) - 0.3 h
- [x] T004 Run the tests on today's code: they fail. Commit the test file alone (red), and note how it failed - 0.05 h (red commit bb37fc3: 6 failed, 1 passed; its fake database was first too thin for the readiness check, corrected before any push)

## Phase 3: User Story 1 (P1)

- [x] T005 [US1] `src/procrisk/agent/wiring.py`: `make_level2_answer(..., quote_checker=None)` and `build_deps(..., quote_checker=None)`; `src/procrisk/agent/wiring4.py`: `build_deps4(..., quote_checker=None)` passes it on - 0.1 h
- [x] T006 [US1] `src/procrisk/api.py`: module-level `NORMALIZED` used by Levels 0 to 2, `bounded_quote_checker(cache)`, and `make_level3` and `make_level4` pass `bounded_quote_checker(NORMALIZED)` - 0.15 h
- [x] T007 [US1] `eval/level3_freeze.json`: steps for `wiring.py` and `wiring4.py` (research R1), with task "bug hunt" and the reason; the freeze tests pass - 0.15 h

## Phase 4: User Story 2 (P2)

- [x] T008 [US2] `src/procrisk/api.py`: `/search` answers other errors with HTTP 502 JSON; `_ask_level3` answers `WorstCaseExceeded` with `_worst_case_http` - 0.1 h

## Phase 5: Polish

- [x] T009 [P] `docs/LIMITS.md` and `docs/HOW_IT_WORKS.md`: the 10-quote limit and "not checked" also cover the Level 2 path of Levels 3 and 4; `git grep` other files that state the limit - 0.1 h
- [x] T010 Run `speckit-converge` and do what it appends - 0.05 h (first checked by hand, which found nothing; then run with the installed command after the second review, which appended T012)
- [x] T011 Local checks, a draft pull request, the review loop (a BUILD_LOG row for each review's mistakes in the commit that fixes them), then ready, every check read, and "PR #N is ready to merge." only if all pass - 0.25 h (done: 5 review rounds, every check passed, merged as PR #228 on 7 Dec 2026)

## Dependencies

T001 → T002 → T003 → T004 (red commit) → T005 → T006 → T007 → T008 → T009 → T010 → T011, with T012 and T013 done inside T011's review loop. Then T014 (red commit) → T015 → T016. Then T017 → T018.

## Phase 6: Convergence

- [x] T012 Update the plan's design item 2 (and research R3) to say that `bounded_quote_checker` cleans up only the filings of the retrieved chunks, as the code does since the second review, per plan: Design item 2 (contradicts)

## Phase 7: Third review fixes

- [x] T013 Run `speckit-analyze` with the installed command and fix what it finds; a test that Levels 0 to 2 fill the cache that Levels 3 and 4 share (FR-002); the spec's Edge Cases say "at most once" holds for questions one after another; the README's first line says that a quote is checked or marked "not checked" (FR-002, FR-003) - 0.2 h

## Phase 8: Continued review of main (8 Dec 2026)

- [x] T014 In `tests/test_quote_load.py`, red first: a check whose shared cache returns another text's entry on a second read still checks its text against its own cleaned copy (FR-008) - 0.1 h
- [x] T015 `src/procrisk/api.py`: `check_quotes_bounded` keeps the entry its loop made or kept, and `docs/LIMITS.md` names the extra cleaning when a filing's text changes while the server runs - 0.2 h
- [x] T016 `speckit-converge`, local checks, a draft pull request, and the review loop until two clean reviews in a row - 0.5 h (done: converge ran before the first review and found no gap; audits 6 and 7 were clean; merged as PR #236 on 8 Dec 2026)

## Phase 9: Second continued review of main (8 Dec 2026)

- [x] T017 In `tests/test_api_guards.py`, replace the test that matched source text with one that runs `make_level3` and `make_level4` with stand-in builders and checks that the `quote_checker` they pass checks 10 of 25 quotes and fills the shared cache (FR-001, FR-002) - 0.2 h
- [x] T018 `speckit-analyze` and `speckit-converge`, local checks, a draft pull request, and the review loop until two clean reviews in a row - 0.5 h (done: `speckit-analyze` ran before the commit and its 1 finding was fixed, `speckit-converge` found no gap, audits 11 and 12 were clean, merged as PR #237 on 8 Dec 2026)
