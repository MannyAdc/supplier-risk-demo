# Implementation Plan: The API's guards hold at every level

**Branch**: `fix/api-guards-every-level` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

## Summary

The frozen Level 2 path of Levels 3 and 4 gets an optional quote checker. With none, it checks every quote as before, so evaluation runs and recorded results do not change. The API passes the bounded check that Levels 0 to 2 already use, with one shared cache. `/search` answers a failure with JSON 502, and `_ask_level3` gives the worst-case reply. No paid call, no run, no AWS change.

## Technical Context

**Language/Version**: Python 3.13 (`.venv`)

**Primary Dependencies**: none new

**Storage**: none (the new tests use fakes)

**Testing**: pytest, `.venv\Scripts\python.exe -m pytest -q`

**Target Platform**: the API on the live demo, after the owner's next release

**Constraints**: evaluation runs unchanged (FR-003). Frozen files change only through recorded steps (FR-006).

**Scale/Scope**: about 10 lines in `wiring.py` and `wiring4.py`, about 20 in `api.py`, one new test file and small changes in three others (`tests/test_quote_load.py`, `tests/test_api_access.py`, `tests/test_api_level4.py`), freeze steps, two doc lines and the README's first line (third review).

## Constitution Check

- **I. Evidence-Backed Answers**: checked quotes keep their result, and unchecked ones are marked "not checked". Pass.
- **II. Measured Escalation**: no new level, no retrieval change. Pass.
- **III. Test-First, Reviewed Changes**: red commit first, then the review loop. Pass.
- **IV. Cost and Account Safety**: no paid call, no AWS change. Pass.
- **V. Sources and Honest Records**: the docs say the limit now covers this path. Pass.

## Design

1. **`wiring.make_level2_answer`** gets `quote_checker=None`. With `None` it calls `answer.check_quotes(reply, chunks_by_id, filing_texts, check_quote)` as now. Otherwise it calls `quote_checker(reply, chunks_by_id, filing_texts)`. `wiring.build_deps` and `wiring4.build_deps4` pass it through (default `None`).
2. **`api.py`**: the per-process cache of cleaned filing text becomes one module-level dict, `NORMALIZED`, used by Levels 0 to 2 as before. `bounded_quote_checker(cache)` returns a checker that calls `check_quotes_bounded(reply, list(chunks_by_id.values()), texts, cache)`, where `texts` holds only the filings of the retrieved chunks, so the first question cleans up those filings, not all 40 (changed after the second review of the pull request). `make_level3` and `make_level4` pass `bounded_quote_checker(NORMALIZED)`.
3. **`/search`**: after the two spending errors, `except Exception` logs the error and raises HTTP 502 "The search stopped: <kind>. Details are in the server log."
4. **`_ask_level3`**: `except WorstCaseExceeded` before the general handler, raising `_worst_case_http(e)`.
5. **Freeze**: `wiring.py` and `wiring4.py` get a step with task "bug hunt" in the chains that hold them (research R1), and the freeze tests pass.
6. **Docs**: `docs/LIMITS.md` (the 10-quote line) and `docs/HOW_IT_WORKS.md` (the "not checked" result) say the limit also covers the Level 2 path of Levels 3 and 4. `README.md`'s first line says each quote shown is checked or marked "not checked" (third review).
7. **After the continued review of main (8 Dec 2026)**: `check_quotes_bounded` builds its text-to-cleaned-copy map from the entry its own loop made or kept, not from a second read of the shared dict (FR-008). `docs/LIMITS.md` names the extra cleaning when a filing's text changes while the server runs.

## Project Structure

```text
src/procrisk/agent/wiring.py      # quote_checker option (frozen)
src/procrisk/agent/wiring4.py     # passes it through (frozen)
src/procrisk/api.py               # shared cache, bounded checker, /search and worst-case replies
eval/level3_freeze.json           # freeze steps
tests/test_api_guards.py          # new
docs/LIMITS.md, docs/HOW_IT_WORKS.md, README.md (its first line, third review)
```

## Hours

Part of the owner's 5 hours of 7 Dec 2026 for M7's close and the bug hunt. Claude's rough guess, not checked: about 1.5 hours with the review loop. Phase 7 (the third review fixes, 7 Dec 2026, inside those 5 hours) adds about 0.2 hours by its task lines, Phase 8 (the continued review of main, 8 Dec 2026) about 0.8 hours, and Phase 9 (the second continued review) about 0.7 hours (rough guesses, not checked). That the bug hunt's time covers Phases 8 and 9 is Claude's reading, left for the owner to confirm, as for PR #232.
