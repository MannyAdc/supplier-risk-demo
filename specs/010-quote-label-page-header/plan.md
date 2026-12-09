# Implementation Plan: A label for a quote found across a page header

**Branch**: `fix/quote-label-page-header` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/010-quote-label-page-header/spec.md`

## Summary

The question page gets a label for the quote result `across_page_header`, which Level 4's default quote check can send since D128. A test ties the page's labels to the results the server code can return, so no result reaches the page unlabeled again. `docs/HOW_IT_WORKS.md` lists the results a visitor can see. No paid call, no run, no AWS change.

## Technical Context

**Language/Version**: Python 3.13 (`.venv`) for the tests; plain JavaScript in the page

**Primary Dependencies**: none new

**Storage**: none

**Testing**: pytest, `.venv\Scripts\python.exe -m pytest -q`

**Target Platform**: the question page on the live demo, after the owner's next release

**Project Type**: library with scripts and static pages (`src/procrisk/`, `src/procrisk/static/`)

**Performance Goals**: none

**Constraints**: in `src/`, only the page's label table, two comments and one sentence of the first page change. No change to the quote check, the judge, any prompt or the `/ask` reply (FR-003). `ask.html` and `api.py` are not frozen. `quotecheck.py` is, so its comment change gets a step in the `m7` chain and in `m7_measure.changed` of `eval/level3_freeze.json` (research R2).

**Scale/Scope**: 1 line in `ask.html`, 2 comments, 2 freeze steps, 1 test file, 1 paragraph in `docs/HOW_IT_WORKS.md`, 1 glossary line in `README.md`, 1 line in `docs/EXPLAIN_ALOUD.md`, 1 sentence in `src/procrisk/static/index.html`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **I. Evidence-Backed Answers**: the quote check is unchanged. The page explains the result in plain words, which today it would not for this result (it would show the code word). Pass.
- **II. Measured Escalation**: no new level, no retrieval change. Pass.
- **III. Test-First, Reviewed Changes**: the red commit holds only the new test. A fresh review loop runs before "ready". Pass.
- **IV. Cost and Account Safety**: no paid call and no AWS change. The release stays the owner's step. Pass.
- **V. Sources and Honest Records**: the page and `docs/HOW_IT_WORKS.md` describe what the check passes. Pass.

Re-check after Phase 1: unchanged, pass.

## Design

1. **The label.** In `src/procrisk/static/ask.html`, `CHECKS` gets `across_page_header: ["found with a page header in the middle of the quote, a weaker match", "found"]`, after `fragments`. The wording follows the `fragments` label ("a weaker match"). The rendering code already reads `CHECKS[q.status]`, so nothing else changes (FR-001).
2. **The test** (`tests/test_quote_labels.py`, FR-002, FR-005):
   - It reads every `QuoteResult("<status>"` in `src/procrisk/quotecheck.py` and every `"status": "<status>"` in `src/procrisk/api.py` that belongs to a quote (today only `not_checked`; the health reply's `ok` and `starting` are not quote results, research R1).
   - It reads the keys and classes of the `CHECKS` table in `ask.html` as text.
   - Every server result has a key, a missing one is named in the failure message, and `across_page_header` has the class `found` and no code word in its label.
   - On today's page it fails, because `across_page_header` has no key.
3. **The docs** (FR-004). `docs/HOW_IT_WORKS.md`, "What the quote check proves": it also passes a quote with "..." whose parts are found in order ("found in parts"), and at Level 4 a sentence that a page header splits ("found with a page header in the middle"), each shown as a weaker match. It lists all seven results. This also answers the done audit's finding on that paragraph (BUILD_LOG, the row of 16:19 in PR #226). The README glossary's "Quote check", `docs/EXPLAIN_ALOUD.md` ("The quote check, said precisely") and the first page's sentence on the profile quotes say the same in short.
4. **The comments.** The comments on `QuoteResult.status` in `src/procrisk/quotecheck.py` and `QuoteOut.status` in `src/procrisk/api.py` list `across_page_header` too. `quotecheck.py` gets a freeze step with task "8" in the `m7` chain and a first step in `m7_measure.changed`, as PR #221 did for its files.

## Project Structure

### Documentation (this feature)

```text
specs/010-quote-label-page-header/
├── plan.md              # this file
├── research.md          # Phase 0
├── quickstart.md        # Phase 1
├── checklists/requirements.md
└── tasks.md             # from speckit-tasks
```

No data model or contract file: the only interface is the existing `status` field of a quote in the `/ask` reply, which does not change.

### Source Code (repository root)

```text
src/procrisk/static/ask.html      # one CHECKS entry
src/procrisk/static/index.html    # one sentence on what the check passes (review fix)
src/procrisk/quotecheck.py        # one comment (review fix)
src/procrisk/api.py               # one comment (review fix)
eval/level3_freeze.json           # two steps for quotecheck.py (review fix)
tests/test_quote_labels.py        # new
docs/HOW_IT_WORKS.md              # the quote check paragraph
docs/EXPLAIN_ALOUD.md             # the quote check, said precisely (review fix)
README.md                         # the glossary's "Quote check" (review fix)
```

## Hours

Part of the owner's 4 hours of 7 Dec 2026 ("Approve 4 hours"), which cover this fix (about 1.5 hours planned, and 1.85 in `tasks.md` with the review fixes), the docs fix of the done audit (about 2) and M7's close (about 0.5). Each figure is Claude's rough guess, not checked. With 1.85 for this fix, the three parts add up to 4.35 hours [computed], 0.35 over the approved 4, so Claude asks the owner for more time (7 Dec 2026). M7's close records the owner's hours of 7 Dec 2026 in `docs/DECISIONS.md`.

## Complexity Tracking

No constitution violation.
