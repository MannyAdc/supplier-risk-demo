# Feature Specification: Company risk profiles for supplier screening (M4)

**Feature Branch**: `docs/m4-stage1-spec`

**Created**: 2026-11-29

**Status**: Draft (M4 stage 1, approved by the owner on 29 Nov 2026: "Approve stage 1"). Stage 1 is this spec, the plan, a price check and a clickable mockup. It builds no code, makes no paid call and changes nothing on AWS. Stage 2 (building) was approved on 29 Nov 2026 ("yes to M4 stage 2 thing", docs/DECISIONS.md D49).

**Input**: User description: "M4 stage 1: company risk profiles for procurement screening. Source: docs/proposals/M4_company_risk_profiles.md. Users: a procurement or risk analyst screening 20 listed companies as suppliers from their own 10-Ks, and a visitor who must understand the real-world problem in one screen. Stories: P1 story page that explains the problem with a diagram, P1 overview of 20 companies with sort, filter and financial standing ratios from XBRL with a two-year trend, P2 company profile page with risk themes from Item 1A with checked quotes, named suppliers and customers, and changes since last year, P3 follow-up question box prefilled with the company, behind the access code. Constraints: profiles made once offline by one paid run (the owner's yes on a dry-run cost), stored in the database, viewing makes no model call, no new AWS resource, no score or rating, never a trade recommendation, Level 3 frozen files unchanged, charts drawn in the page, no outside chart service." (reworded 29 Nov 2026, owner's instruction) (reworded again for publishing, 9 Dec 2026)

## Why this milestone exists

On 29 Nov 2026 the owner opened the demo and found only a question page. One question at a time does not make a procurement risk assessment. The intended user was always a risk or procurement analyst (specs/001 spec.md), but M1 to M3 built only a question-and-answer tool, and no AI step pointed out the gap (BUILD_LOG.md, 29 Nov 2026).

The real-world problem: before a buyer signs a contract, someone must check whether the supplier can last and what could disrupt it. The UK Government Commercial Function's guidance note "Assessing and monitoring the Economic and Financial Standing of Suppliers" lists standard ratios for this, and says that credit scores alone are not enough for critical contracts and that past accounts lack a forward view [read 25 Nov 2026, docs/DECISIONS.md D17]. For a listed US supplier, the forward view is in its own 10-K, Item 1A Risk Factors. The 40 filings here have a median length of 409,348 characters, and their Item 1A sections range from 32,301 to 135,703 characters (median 78,826) [tested: data/processed/items_report.json, 29 Nov 2026]. Both medians are rounded down from a value ending in .5 (final audit, 30 Nov 2026). That is roughly 130 pages per filing [inference: about 3,000 characters a page].

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A visitor understands the problem in one screen (Priority: P1)

A visitor opens the demo link. Before any table or question box, the first screen says what problem the demo tackles (screening a supplier before a contract), who has it (a procurement or risk analyst), why it is hard (long filings, figures and risks in different places, last year's changes hidden), and what the demo does about it. A simple diagram shows the path: 10-K filings, then checked figures and quotes, then one page per company. One click leads to the overview.

**Why this priority**: the owner's rule for publishing is that it always comes with a clear story of the real-world problem. Without it, the rest of the demo looks like a technical exercise.

**Independent Test**: show the first screen to a person who has not seen the project, for 30 seconds, then ask them what problem it solves and for whom.

**Acceptance Scenarios**:

1. **Given** a visitor on a phone or a laptop, **When** the first page opens, **Then** the problem, the user, the reason it is hard and the diagram are visible without a sign-in and without an access code.
2. **Given** the first page, **When** the visitor reads the disclaimer and the limits line, **Then** it says that this is a demo, not a credit rating, not advice, never a trade recommendation, and that it has had no outside professional review.

---

### User Story 2 - An analyst compares the 20 companies on financial standing (Priority: P1)

The analyst opens the overview. Each of the 20 companies has one row with the financial standing ratios for its two most recent fiscal years, a small trend mark for each ratio, and the sector. The analyst sorts by any column and filters by sector. Each figure can be traced to the reported facts it was computed from.

**Why this priority**: comparing suppliers side by side is the first thing a screening analyst does. The ratios need no model, so this story can be built and checked exactly.

**Independent Test**: for every company and ratio shown, compute the ratio by hand from the reported facts and compare. Sort and filter in the browser and check the order.

**Acceptance Scenarios**:

1. **Given** the overview, **When** the analyst sorts by a ratio, **Then** the rows reorder by that ratio and companies without the ratio go last, marked "not reported".
2. **Given** a figure in the overview, **When** the analyst opens its detail, **Then** they see the inputs (concept, value, period) and the formula.
3. **Given** a company that does not report an input (for example inventories), **When** the ratio needs it, **Then** the ratio shows "not reported" and is never estimated.

---

### User Story 3 - An analyst reads one company's risk profile (Priority: P2)

From the overview, the analyst opens one company. The page shows the financial standing over two years with small charts, the main risk themes from Item 1A (each theme opens to show its quotes, each quote with the quote-check result and the filing it came from), the suppliers and customers the filing names, and the risks added or removed since the year before.

**Why this priority**: this is the "forward view" that the guidance says past accounts lack. It depends on a paid model run, so it comes after the stories that need none.

**Independent Test**: a Claude checker reads every theme and its quotes in all 40 filings against the filing text and flags any theme that is not fair. Every quote must pass the quote check. The owner reviews every flagged theme and all themes of one company the owner picks (SC-004, changed 29 Nov 2026, D50).

**Acceptance Scenarios**:

1. **Given** a company page, **When** the analyst opens a theme, **Then** each quote shows whether the quote check found it in the filing, the Item, and the fiscal year.
2. **Given** a filing that names no supplier or customer, **When** the page shows the dependence part, **Then** it says "the filing names none" and explains that large companies rarely name suppliers, instead of leaving it blank.
3. **Given** the two filings of one company, **When** the analyst reads "changed since last year", **Then** each added or removed risk shows its quote from the year it appears in.
4. **Given** any quote that fails the quote check, **When** the profile is made, **Then** the quote is not shown as checked, and the count of failed quotes is recorded.

---

### User Story 4 - An analyst asks a follow-up question about one company (Priority: P3)

On a company page, the analyst types a follow-up question. The existing question box opens with the company already chosen. As today, it needs the access code, and it shows the answer, the checked quotes and the cost.

**Why this priority**: the question tool already exists. This story only links it to the profile.

**Independent Test**: from a company page, ask one fixed question with the access code and compare the answer with the same question on the existing page.

**Acceptance Scenarios**:

1. **Given** a company page, **When** the analyst opens the follow-up box, **Then** the company is already set.
2. **Given** no access code, **When** the analyst asks, **Then** the question is refused as it is today, and no model is called.

---

### Edge Cases

- A company changes its fiscal year end, or one of its two filings lacks a fact: the two-year trend shows only the year that exists.
- A ratio's denominator is zero or negative (for example negative EBITDA): the ratio is shown as "not meaningful" with the reason, not as a number.
- Item 1A refers to another section instead of listing risks: the page says so, and no themes are made up.
- The paid run stops at its first error (one attempt per call): profiles already made are kept, the rest show "not made yet", and the run is reported, not restarted without the owner's yes.
- The live service is switched off: as today, the page cannot be reached. The README and the visitor section say so.
- A visitor has a narrow phone screen: the overview stays readable, for example by letting the table scroll sideways.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The first page MUST explain the problem, the user, why it is hard and what the demo does, with one diagram, before any data or question box.
- **FR-002**: The first page and the README MUST state the limits: a demo, not a credit rating, not advice, never a trade recommendation, no outside professional review, and that the quote check proves a quote exists in the filing but not that it supports the theme.
- **FR-003**: The overview MUST list all 20 companies with financial standing ratios for their two most recent fiscal years, and allow sorting by every column and filtering by sector.
- **FR-004**: Every ratio MUST be computed by code from reported XBRL facts, with no model. A missing input MUST show "not reported", an undefined result MUST show "not meaningful" with the reason, and a ratio that does not fit the company's kind of business (a bank) MUST show "not applicable" with the reason.
- **FR-005**: Every figure MUST let the visitor see its inputs and formula.
- **FR-006**: Each company page MUST show 3 to 8 risk themes from Item 1A of each filing, each with at least one quote, and every quote MUST show its quote-check result.
- **FR-007**: Each company page MUST show the suppliers and customers its filings name, with quotes, or say that none are shown. A named party is shown only when its quote passed the check and a checker confirmed its role, and the page says how many named parties were left out (PR #96 review, finding 1, docs/checks/party-check.md).
- **FR-008**: Each company page MUST show the risks added and removed between its two filings, each with a quote from the year it appears in.
- **FR-009**: Profiles MUST be made once, offline, and stored. Opening any page except the question box MUST make no model call.
- **FR-010**: Before the paid run, a free dry run MUST print the expected tokens and cost. The paid run MUST wait for the owner's yes in chat, make one attempt per call and stop at the first error.
- **FR-011**: The overview, the story and the company pages MUST work without the access code. The follow-up question box MUST keep the access code and the existing spending limits.
- **FR-012**: The pages MUST show no score, rating, ranking label or colour that judges a company as good or bad. They show values, trends and the guidance's own wording.
- **FR-013**: The pages MUST be interactive (sort, filter, open a company, open a theme, switch years) and readable on a phone and a laptop. Charts MUST be drawn in the page itself, with no outside chart or font service.
- **FR-014**: M4 MUST NOT change any of Level 3's frozen files (eval/level3_freeze.json). If one must change, a new hash is recorded with a reason, as in D29 and D31.
- **FR-015**: M4 MUST create no new AWS resource and change no account setting. Deploying it uses the existing stack and a new image only, with no new database dump, because the profiles ship in the image (research R5).
- **FR-016**: Before stage 2 starts, the owner MUST approve a clickable mockup of the story page, the overview and one company page.

### Key Entities *(include if feature involves data)*

- **Company**: one of the 20 companies. Ticker, name, sector, and its two filings.
- **Standing ratio**: one ratio for one company and fiscal year. Name, value or "not reported" or "not meaningful", the inputs used (concept, value, period), and the formula.
- **Risk theme**: one theme from one filing's Item 1A. Title, short plain summary, and one or more quotes.
- **Quote**: text from a filing, with the filing, the Item and the quote-check result.
- **Named party**: a supplier or customer that a filing names, with its quote.
- **Risk change**: a risk added or removed between a company's two filings, with the quote from the year it appears in.
- **Profile run**: one run that made profiles. Date, model setting, tokens, cost, and the counts of quotes checked and failed.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A person new to the project can say what problem the demo solves and for whom after 30 seconds on the first page. Checked with at least one person chosen by the owner.
- **SC-002**: Every input of 3 companies, CVX, BA and LMT, matches the printed statements, checked by a separate Claude checker, and a test checks every ratio against its inputs. The 3 companies were chosen by Claude because they hit the special debt and inventory rules. Changed on 29 Nov 2026 by the owner's yes (D50). Before, the owner was to compute the ratios of 3 companies by hand.
- **SC-003**: 100% of the quotes shown as checked pass the quote check. The share of quotes that failed is reported, not hidden.
- **SC-004**: A Claude checker judges every theme in all 40 filings against the filing text, and at least 80% of the themes are judged fair. The owner reviews every theme it flags and all themes of one company the owner picks. Where the owner disagrees with the checker, the owner's judgement counts. The result is reported whatever it is (rule 9: report negative results). Changed on 29 Nov 2026 by the owner's choice (docs/DECISIONS.md D50). Before, the owner alone judged the themes of 3 companies.
- **SC-005**: Opening the story page, the overview or a company page triggers no model call and adds nothing to the spending total, checked by the spending log before and after.
- **SC-006**: The overview and a company page open in under 3 seconds on a phone once the service is on.
- **SC-007**: The one paid run costs within 50% of its dry-run estimate and under a cap the owner sets before it starts.

## Assumptions

- The 20 companies and 40 filings stay as they are (docs/DECISIONS.md D3). Changing them would need new downloads and a new paid embedding run, outside this scope. The owner may decide otherwise (open point).
- The ratios are the ones from the GOV.UK guidance that need no contract value: acid ratio, operating margin, net debt to EBITDA, interest cover and free cash flow to net debt. The plan confirms which of them the XBRL facts support for each company.
- The profile pages are open to every visitor because they cost nothing to show. This is the owner's choice and can be reversed (open point).
- No red, amber or green flags are shown (FR-012). This is the owner's choice (open point).
- The paid run uses the main answer model setting (`deepseek.v3.2`, AGENTS.md rule 5). With Item 1A at 2,996,341 characters in total [tested], about 0.75 million tokens [inference: 4 characters a token], one pass over all 40 filings costs about USD 0.8, and two passes about USD 1.6 [inference: DeepSeek v3.2 Sydney prices, read 25 Nov 2026, D12, about 4,000 output tokens per filing assumed]. The dry run replaces this estimate with a measured one.
- The existing quote check is reused as it is.
- The deploy uses the M3 stack, its switch-on and its 4-hour stop. When the service is off, the demo cannot be reached, as today.
- Open points for the owner before stage 2: (1) the stage 2 budget, (2) open profile pages without the access code, (3) no score or flag, (4) keep the 20 companies.
