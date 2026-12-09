# Feature Specification: The API's guards hold at every level

**Feature Branch**: `fix/api-guards-every-level`

**Created**: 2026-12-07

**Status**: Draft

**Input**: The bug hunt before publishing (docs/DECISIONS.md D126), 7 Dec 2026. Three of its four fresh hunters found the first gap on their own. The owner's yes: "Yes, include the bug hunt" (7 Dec 2026), within the 5 hours of the same evening.

## Background

Security review 1 (finding 1) bounded the quote check at Levels 0 to 2: at most 10 quotes are checked, and each filing's cleaned-up text is made once per process. Levels 3 and 4 send some questions down a Level 2 path (one company, or a router fallback), and that path still checks every quote and cleans up a whole filing again for each quote that is not an exact match. A visitor with the access code can ask for many quotes and stall the one server process for seconds, which also stalls the free pages. Two smaller gaps sit beside it: `/search` answers a plain-text error page when the search fails, where `/ask` answers a short JSON reply, and at Levels 3 and 4 a call that costs more than its worst case gets the general error message instead of the one the API contract names.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A Level 3 or 4 question on the Level 2 path cannot stall the server (Priority: P1)

A visitor asks a question at Level 3 or 4 that takes the Level 2 path. The answer's quotes are checked with the same limits as at Levels 0 to 2: at most 10 quotes, each filing cleaned up at most once per server process when questions come one after another. Quotes past the 10th come back as "not checked".

**Why this priority**: it is the only gap that lets one visitor slow the demo for everyone.

**Independent Test**: build Level 3 the way the API does, with a fake model reply of 25 quotes on its Level 2 path. At most 10 are checked, the rest are "not checked", and no filing is cleaned up twice.

**Acceptance Scenarios**:

1. **Given** a Level 3 question on the Level 2 path whose reply holds 25 quotes, **When** the API answers it, **Then** 10 quotes are checked and 15 come back as "not checked".
2. **Given** the same at Level 4, **When** the API answers it, **Then** the same holds.
3. **Given** two such questions in one server process, **When** both are answered one after the other, **Then** each filing's text is cleaned up at most once.
4. **Given** an evaluation run of Level 3 or 4 (not the API), **When** it answers on the Level 2 path, **Then** it checks every quote as before, so recorded results stay repeatable.

---

### User Story 2 - Every failure gets a short, readable reply (Priority: P2)

A visitor or the owner calls `/search`, or asks at Level 3 or 4, and something fails. The reply is short JSON that names the kind of failure and leaks no detail, as `/ask` already does at Levels 0 to 2.

**Why this priority**: today the reply is a plain-text page or the wrong message, which is untidy, not unsafe.

**Independent Test**: make the search's embedding fail and call `/search`; make Level 3's run raise the worst-case error and call `/ask` at level 3.

**Acceptance Scenarios**:

1. **Given** the search fails with an error that is not a spending limit, **When** `/search` is called, **Then** it answers HTTP 502 with JSON that names the error's kind only and says the details are in the server log.
2. **Given** a Level 3 or 4 call costs more than its worst case, **When** `/ask` is called, **Then** it answers with the contract's worst-case message, as Levels 0 to 2 do.

---

### Edge Cases

- A reply with 10 quotes or fewer is checked in full, as today.
- An item in the quotes list that is not a quote does not use up the limit, as at Levels 0 to 2.
- The Level 3 and 4 per-filing paths check one quote per filing judge, within their call caps. They stay as they are.
- "At most once" holds for questions answered one after another. Up to 4 questions can run at once, and several first questions can each clean up the same filing before one of them stores it. The stored text is the same, and Levels 0 to 2 work the same way (third review).
- If a filing's text changes in the database while the server runs, Levels 0 to 2 read the new text on each request, while Level 3 and Level 4 each keep their own copy of the texts, read at that level's first question. Up to three versions can then be in use, and the shared cache holds one at a time, so that filing is cleaned up again whenever questions that hold different versions alternate. The demo's filings do not change while it runs, so this costs nothing in practice. `docs/LIMITS.md` says so (continued review of main).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: On the Level 2 path of Levels 3 and 4, the API MUST check at most 10 quotes of an answer and return the rest as "not checked".
- **FR-002**: The API MUST clean up each filing's text at most once per server process for those checks, for questions answered one after another (Edge Cases), sharing what Levels 0 to 2 already keep.
- **FR-003**: Evaluation runs MUST keep checking every quote on that path, so no recorded result changes.
- **FR-004**: `/search` MUST answer a failure that is not a spending limit with HTTP 502 and short JSON that names only the error's kind.
- **FR-005**: At Levels 3 and 4, a call that costs more than its worst case MUST get the contract's worst-case reply, as at Levels 0 to 2.
- **FR-006**: Every changed frozen file MUST get its recorded freeze steps, and the docs that describe the quote limit MUST say it now covers this path.
- **FR-007**: The tests for FR-001 to FR-005 and FR-008 MUST fail first, in a commit with test files only. A test added later for behaviour that already works, such as T017's, may come with other changes, as in spec 012's FR-005.
- **FR-008**: Each filing text MUST be checked against its own cleaned copy, also when another request stores a different text for the same filing at the same time (continued review of main, 8 Dec 2026).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A Level 3 or 4 answer on the Level 2 path with 25 quotes has 10 checked and 15 "not checked".
- **SC-002**: Across two such questions answered one after the other, each filing is cleaned up at most once.
- **SC-003**: A failed `/search` and a worst-case overrun at Levels 3 and 4 both get short JSON replies with no exception text.
- **SC-004**: No model call, no cost, no AWS change. The full test suite passes.
- **SC-005**: When another request stores a different text for the same filing between the cache fill and the check, a quote found only in that other text gives "not_found" for the checked text (FR-008).

## Assumptions

- The limit of 10 is the one security review 1 chose for Levels 0 to 2 (`MAX_QUOTES_CHECKED`).
- The change reaches the live demo at the owner's next release.
