# Implementation Plan: Company risk profiles for supplier screening (M4)

**Branch**: `docs/m4-stage1-spec` | **Date**: 2026-11-29 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-company-risk-profiles/spec.md`

**Status**: M4 stage 1 (approved 29 Nov 2026). This plan builds nothing. Stage 2 needs the owner's approval of this plan, the mockup and a budget.

## Summary

Turn the question-only demo into a supplier screening demo. The first page tells the real-world problem. An overview compares the 20 companies on five supplier-standing ratios from the UK guidance, computed by code from XBRL. A page per company shows those ratios over two years, the main risk themes from Item 1A with checked quotes, the suppliers and customers the filings name, and the risks added or removed since the year before. The existing question box becomes a follow-up tool. Profiles are made once on the laptop (one paid run of about USD 1 to 2, research R4) and shipped as a JSON file in the image, so showing them makes no model call and needs no new AWS resource (R5, R7).

## Technical Context

**Language/Version**: Python 3.13 (`.venv`), plain HTML, CSS and JavaScript for the pages

**Primary Dependencies**: existing ones only: FastAPI app (`src/procrisk/api.py`), psycopg, boto3 for Bedrock, the standard library HTML parser for the headings. No new package, no chart library

**Storage**: Postgres with pgvector on the laptop (new tables, data-model.md). A JSON snapshot in the image for the server

**Testing**: pytest. Database tests run in a throwaway schema. Model calls are faked in tests. Page rules are checked on the static files

**Target Platform**: the M3 stack (t4g.small, Docker Compose, Caddy, Sydney). Phone and laptop browsers

**Project Type**: web app inside the existing library and scripts layout

**Performance Goals**: pages open in under 3 seconds on a phone once the service is on (SC-006)

**Constraints**: no model call when a page opens, no new AWS resource, no change to the 16 Level 3 frozen files, no score or rating, no outside script or font, one attempt per model call, the owner's yes before the paid run

**Scale/Scope**: 20 companies, 40 filings, 5 ratios, 3 to 8 themes per filing

## Constitution Check

| Principle | How M4 meets it |
|---|---|
| I. Evidence-backed answers | Every theme and named party shows quotes with the existing quote check. Ratios show their inputs. The limits line says the check proves a quote exists, not that it supports the theme. No trade advice, no score (FR-012) |
| II. Measured escalation | Profiles are not a retrieval level, so the principle applies by analogy (rule 9). Ratios and the year compare are scripts first. A model step for the compare is added only after a measured failure (R2). One call per filing before any map and reduce (R3) |
| III. Test-first, reviewed | Every stage 2 task starts with a red commit of tests. One fresh review per pull request. Prompt examples are checked against all evaluation keys |
| IV. Cost and account safety | One paid run, after a free dry run and the owner's yes. Named model setting. No new AWS resource (R7). Owner does every account step |
| V. Sources and honest records | Price re-read from the AWS price list (R4). Probes tagged [tested]. The missed gap that led to M4 is logged in BUILD_LOG.md |

Gate: passes. No violation needs a justification.

## Project Structure

### Documentation (this feature)

```text
specs/003-company-risk-profiles/
|-- spec.md
|-- plan.md              # this file
|-- research.md          # R1 to R7, probes of 29 Nov 2026
|-- data-model.md
|-- quickstart.md
|-- contracts/pages.md
|-- checklists/requirements.md
`-- mockup/index.html    # clickable mockup for the owner, sample data
```

### Source code (stage 2, planned)

```text
src/procrisk/
|-- standing.py          # the five ratios from xbrl_facts (new)
|-- riskheadings.py      # Item 1A sub-headings from raw HTML and the year compare (new)
|-- profiles.py          # profile prompt, JSON parsing, quote check, storage, snapshot export (new)
|-- api.py               # new read-only routes (changed, not frozen)
`-- static/
    |-- index.html       # story page (new)
    |-- companies.html   # overview (new)
    |-- company.html     # company page (new)
    |-- ask.html         # existing question page, served at /question, reads ?ticker= (changed)
    `-- profiles.json    # snapshot (new, generated, committed)
scripts/
|-- build_ratios.py      # free
|-- build_risk_changes.py  # free
`-- build_profiles.py    # --dry-run free, --confirm-cost paid
config/sectors.json      # sector per ticker (new, config/companies.json is frozen)
db/schema.sql            # new tables, CREATE TABLE IF NOT EXISTS
tests/                   # one test file per new module, plus page rule tests
```

**Structure decision**: keep the existing layout (`src/procrisk/` library, one script per pipeline step, `tests/`). No frozen file changes.

## Stage 2 task outline (estimates, to be turned into tasks.md after approval)

| # | Task | Hours |
|---|---|---|
| 1 | Record the M4 stage 2 approval and budget (AGENTS.md rule 12, DECISIONS) | 0.3 |
| 2 | `standing.py` and `build_ratios.py`: five ratios, "not reported" and "not meaningful", inputs and formula, tests against XBRL. Owner-checked sample of 3 companies | 3 to 4 |
| 3 | `riskheadings.py` and `build_risk_changes.py`: fix the Item 1A finder for the 4 misses, the style rule for CVX, XOM, PFE, similarity matching, threshold from the hand-checked sample (R2) | 3 to 4 |
| 4 | `profiles.py` and `build_profiles.py`: prompt, JSON parsing, quote check, storage, dry run, tests on fakes. Prompt-leak check against all keys | 3 to 4 |
| 5 | Paid run (owner's yes), a Claude check of the themes in all 40 filings, the owner's review of the flagged themes and of one company (SC-004, changed 29 Nov 2026), results written to DECISIONS and README | 1 to 1.5 |
| 6 | Story page, overview and company page with inline SVG, `/question?ticker=`, page rule tests. The company page shows the notes from research R1 next to the figures they concern (for example BA's gain on dispositions), and each theme flagged in the theme check with the checker's reason (docs/checks/theme-check.md), with page tests | 6 to 8 |
| 7 | Snapshot export and its tests, local check of all pages (quickstart Part A) | 1 |
| 8 | Deploy: owner steps 28 to 31 of OWNER_STEPS.md, then a stop and start (D49), phone check (quickstart Part C) | 1 |
| 9 | README (story, screenshots, limits, results), BUILD_LOG, reviews of each pull request and their fixes | 3 to 4 |
| 10 | "Done" audit and its fixes | 1 |
| 11 | Open paths and page security: add `/companies`, `/company`, `/question` and `/profiles.json` to `OPEN_PATHS`, change the pinned test in `tests/test_api_access.py` on purpose, keep `/ask` guarded, test that a POST to an open page gets 405 and costs nothing, and generalise `load_page` so each page gets its own hash-pinned Content-Security-Policy (contracts/pages.md, PR #84 review, findings 1 and 2). Its own pull request, before task 6 | 1 to 1.5 |
| | **Total** | **about 23.3 to 30.3** |

Stage 1 (this pull request): about 3 to 4 hours, approved 29 Nov 2026.

So M4 in all is about 26 to 34 hours [inference] (corrected in `docs/DECISIONS.md`, D49: about 24 to 31 hours, because stage 1 used 0.52 hours). Review fixes made M3 grow from about 12 to 47.5 hours, so the stage 2 budget is re-checked after each pull request, and any raise needs the owner's yes.

## Risks

- **Headings**: the year compare may stay "not compared" for several companies (R2). The page and README say so. This is a reported limit, not a failure to hide.
- **Theme quality**: themes have no script key. A Claude check of every theme in all 40 filings, and the owner's review of the themes it flags and of one company, are the checks (SC-004, changed 29 Nov 2026, D50). If fewer than 80% are fair, the result is reported and the prompt is changed only with a new paid run and the owner's yes.
- **Bank**: JPM has almost no supplier-standing ratios (R1). Its page explains why.
- **Access code**: opening the new pages must not open paid questions. Only exact GET page paths join `OPEN_PATHS`, and `/ask` stays guarded (task 11).
- **Changing `/`**: links shared before M4 point to the question page at `/`. After M4 they open the story page, which links to `/question`. The README visitor section is updated in the same pull request.
- **Estimate growth**: see the total above.

## Complexity Tracking

No constitution violation to justify.
