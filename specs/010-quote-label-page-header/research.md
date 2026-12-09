# Research: A label for a quote found across a page header

## R1. Which quote results the server can send

- **Decision**: seven results. `src/procrisk/quotecheck.py` returns `exact`, `normalized`, `fragments`, `not_found`, `too_short` and, from `check_quote_m7` only, `across_page_header`. `src/procrisk/api.py` adds `not_checked` for quotes past the first 10 at Levels 0 to 2.
- **Rationale**: `git grep` for `QuoteResult("` and `"status": "` in `src/` on 7 Dec 2026 [tested]. The other `"status"` values in `api.py` (`ok`, `starting`) belong to the health reply, not to a quote.
- **Alternatives considered**: list the results by hand in the test. Rejected: a new result in the code would not fail the test, which is the gap this change closes.

## R2. Which changed files are frozen

- **Decision**: the two pages (`ask.html`, `index.html`) and `api.py` need no freeze step. `quotecheck.py`, whose comment changes, gets one step in the `m7` chain and a first step in `m7_measure.changed`.
- **Rationale**: `git grep` finds no path under `src/procrisk/static/` and no `api.py` in `eval/level3_freeze.json` on 7 Dec 2026, but finds `quotecheck.py` in the Level 3 files, the `m7` chain and `m7_measure.files` [tested]. The first and second reviews of the pull request found the stale comments and the first page's sentence, so these were added after the plan's first version.
- **Alternatives considered**: leave the comment stale and name it in the limits. Rejected: the code would then disagree with itself.

## R3. How to test the page

- **Decision**: read the `CHECKS` table of `ask.html` as text in a Python test.
- **Rationale**: the rendering code already reads `CHECKS[q.status]`, and falls back to the raw code only when the table has no entry, so the table decides the label and the style. A text test needs no Node.js, which the other page tests need only for the route note (`tests/js/render_route.js`).
- **Alternatives considered**: run the page's quote rendering through a Node.js stand-in. More code for the same check.

## R4. The label's wording

- **Decision**: "found with a page header in the middle of the quote, a weaker match", in the found style.
- **Rationale**: the existing labels are short plain sentences, and `fragments` ends with "a weaker match". The check passes such a quote, so the found style is right, and the words say it is weaker than an exact match.
- **Alternatives considered**: "found across a page header". Shorter, but "across" is less plain.
