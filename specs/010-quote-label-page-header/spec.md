# Feature Specification: A label for a quote found across a page header

**Feature Branch**: `fix/quote-label-page-header`

**Created**: 2026-12-07

**Status**: Draft

**Input**: The done audit of 7 Dec 2026 found that the question page has no label for one quote result that the server can send since 7 Dec 2026. The owner approved the fix ("Approve 4 hours", 7 Dec 2026).

## Background

Since 7 Dec 2026, Level 4 checks each report with the M7 judge by default (docs/DECISIONS.md D128). Its quote check can pass a quote that a page header splits in two, and reports that result as "across a page header". The result counts as found. It reaches the question page with the answer. The page has plain-words labels for six results (found exactly, found after clean-up, found in parts, not found, too short, not checked), and shows any other result as its raw code, with the class of a quote that was not found. Both classes look the same on the page today (one plain outline, `ask.html` line 49), so a visitor would not see a different style. After the owner's next release, a visitor would see "Quote check: across_page_header", a code word with no explanation of what the check found. The live demo does not show this yet.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A quote found across a page header gets a plain label (Priority: P1)

A visitor asks a question at Level 4. One quote in the answer was found in the report, but a page header stood in the middle of it. The visitor sees a plain-words label that says so, styled as found, and worded as a weaker match than an exact one, like a quote found in parts.

**Why this priority**: without it, the page does not say what the check found for this quote, and shows a code word instead. The quote check is the project's main promise, so its result should always be readable. The page would also give the quote the class of a failing one, which looks the same today but would not if the styles ever differ.

**Independent Test**: Show the page an answer whose quote has the result "across a page header". The quote's check line has a plain-words label, in the found style, and no code word.

**Acceptance Scenarios**:

1. **Given** an answer with a quote whose result is "across a page header", **When** the page shows it, **Then** the check line reads in plain words that the quote was found, with a page header in between, and it uses the found style.
2. **Given** the same answer, **When** the page shows it, **Then** the line does not show the code word `across_page_header`.

---

### User Story 2 - No quote result can reach the page without a label (Priority: P1)

The owner or a later change adds a new quote result to the server. A test fails until the page has a label for it, so the gap found here cannot come back unseen.

**Why this priority**: the gap came from a change on the server side that no check tied to the page. A test that ties them closes it for every later result too.

**Independent Test**: Compare the list of results the server can send with the page's labels. Every result has a label.

**Acceptance Scenarios**:

1. **Given** the results the quote check and the API can send, **When** the test reads the page's labels, **Then** every result has one.
2. **Given** a result that the page does not label, **When** the test runs, **Then** it fails and names that result.

---

### Edge Cases

- A result that the server sends but the page does not know still shows its raw code, as today. User Story 2's test keeps this from happening with any result the server can send today.
- The labels of the six existing results do not change.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The question page MUST show a plain-words label, in the found style, for a quote whose result is "across a page header". The label MUST say that the quote was found with a page header in the middle, and read as a weaker match than an exact one.
- **FR-002**: A test MUST check that every quote result the server can send has a label on the question page, and fail naming any result without one.
- **FR-003**: No behaviour other than the new label MUST change: not the quote check, the judge, any prompt, what the server sends with an answer, nor the labels of the other results. The two code comments that list the quote results gain the new one, and the frozen file among them gets its freeze steps. The first page's sentence on what the check passes is corrected too.
- **FR-004**: The page on how the tool works MUST say which quote results a visitor can see, including this one, and that it occurs only at Level 4. Every other file that describes what the quote check passes MUST agree with it.
- **FR-005**: The tests for FR-001 and FR-002 MUST fail first, in a commit with test files only.

### Key Entities

- **Quote result**: what the quote check says about one quote: found exactly, found after clean-up, found in parts, found across a page header (Level 4 only), not found, too short, or not checked.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All 7 quote results the server can send have a plain-words label on the question page (6 today).
- **SC-002**: A quote found across a page header is shown in the found style, with 0 code words on its check line.
- **SC-003**: The change makes no model call, costs nothing, and changes nothing on AWS.

## Assumptions

- The wording of the new label is Claude's, in the style of the existing labels. The owner can change it.
- The fix reaches the live demo only at the owner's next release, together with the M7 judge (D128).
- The project's tests can run the page's script with a stand-in for the browser, as `tests/js/render_route.js` already does for the route note, or read the page's label table as text.
