# Tasks: A label for a quote found across a page header

**Input**: `specs/010-quote-label-page-header/` (spec.md, plan.md, research.md, quickstart.md)

**Tests**: requested (spec FR-005, AGENTS.md "Red, then green"). They come first, in a commit with test files only.

**Estimate**: 1.85 hours in all, with the review fixes T010 and T011 (the sum of the 11 tasks below, computed by a script; the first version planned 1.5; each figure is Claude's rough guess, not checked). It is part of the owner's 4 hours of 7 Dec 2026 ("Approve 4 hours"). More review rounds add time.

## Phase 1: Setup

- [x] T001 Spec, plan, research and quickstart in `specs/010-quote-label-page-header/` (Spec Kit) - 0.3 h
- [x] T002 Run `speckit-analyze` on the spec, plan and tasks, and fix what it finds before the build - 0.1 h (1 small gap, fixed in T003: the label's wording is now checked)

## Phase 2: Foundational (the failing test, one commit with test files only)

- [x] T003 Write `tests/test_quote_labels.py`: read every `QuoteResult("<status>"` in `src/procrisk/quotecheck.py` and the quote result `"status": "not_checked"` in `src/procrisk/api.py` (research R1; not the health reply's `ok` and `starting`); read the keys and classes of the `CHECKS` table in `src/procrisk/static/ask.html` as text; assert that every server result has a key and name any that is missing (FR-002, SC-001); assert that `across_page_header` has the class `found` and a label that says "weaker match" and has no code word or underscore (FR-001, SC-002); assert that the six existing labels are unchanged (spec, Edge Cases) - 0.2 h
- [x] T004 Run the test on today's page: the `across_page_header` checks fail and the others pass. Commit the test file alone (red), and note how it failed - 0.05 h (red commit 2670a5b: 2 failed, 2 passed)

## Phase 3: User Story 1 - A quote found across a page header gets a plain label (P1)

**Goal**: the label exists, in the found style. **Independent test**: T003's `across_page_header` checks pass.

- [x] T005 [US1] Add `across_page_header: ["found with a page header in the middle of the quote, a weaker match", "found"]` after `fragments` in the `CHECKS` table of `src/procrisk/static/ask.html` (research R4). Change nothing else in `src/` in this task (FR-003; the review fixes T010 and T011 later change two comments and one sentence of the first page) - 0.05 h

## Phase 4: User Story 2 - No quote result can reach the page without a label (P1)

**Goal**: the test ties the page to the server's results. **Independent test**: T003 passes after T005, and fails when a `QuoteResult("x"` is added in a scratch copy (checked once by hand, not committed).

- [x] T006 [US2] Check that, at this point, `git diff origin/main -- src` changes only the `CHECKS` table of `src/procrisk/static/ask.html`, and that `tests/test_quote_labels.py` would fail for a new, unlabeled result (scratch check, nothing committed) - 0.05 h (a new result "brand_new" failed the test with "no label on the question page for: ['brand_new']")

## Phase 5: Polish

- [x] T007 [P] `docs/HOW_IT_WORKS.md`, "What the quote check proves": add that the check also passes a quote with "..." whose parts are found in order ("found in parts") and, at Level 4 only, a sentence that a page header splits ("found with a page header in the middle of the quote"), each shown on the question page as a weaker match (FR-004). `git grep` other files that list the page's quote results and fix any that disagree - 0.15 h
- [x] T008 Run `speckit-converge` and do what it appends - 0.1 h (converged, nothing appended)
- [x] T009 Full local tests and the checks of AGENTS.md ("The check"), a draft pull request with the template, the review loop (until two clean rounds, at most 5, with a BUILD_LOG row for each review's mistakes in the commit that fixes them), then mark it ready, wait for every run, read every check with `gh pr view N --json statusCheckRollup`, and write "PR #N is ready to merge." only if all pass - 0.5 h (done: merged as PR #225 on 7 Dec 2026)

## Phase 6: Review fixes

- [x] T010 From the first review of the pull request: the comments on `QuoteResult.status` (`src/procrisk/quotecheck.py`) and `QuoteOut.status` (`src/procrisk/api.py`) list `across_page_header`; `quotecheck.py` gets a freeze step with task "8" in the `m7` chain and a first step in `m7_measure.changed` of `eval/level3_freeze.json`, and the freeze tests pass; the README glossary's "Quote check" agrees with `docs/HOW_IT_WORKS.md` (FR-003, FR-004) - 0.2 h

- [x] T011 From the second review: `docs/EXPLAIN_ALOUD.md` and the first page (`src/procrisk/static/index.html`) say what the quote check passes, as `docs/HOW_IT_WORKS.md` does, and `docs/HOW_IT_WORKS.md` lists all seven results a visitor can see (FR-004) - 0.15 h

## Dependencies

T001 → T002 → T003 → T004 (red commit) → T005 → T006 → T007 → T008 → T009, with T010 and T011 inside T009's review loop.

## Parallel opportunities

T007 touches only `docs/HOW_IT_WORKS.md`, so it can run beside T005 and T006.

## Implementation strategy

One pull request with both stories: the code change is one line, and the stories share one test. The label reaches the live demo at the owner's next release, together with the M7 judge (D128).
