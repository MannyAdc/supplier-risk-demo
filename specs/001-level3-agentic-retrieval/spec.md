# Feature Specification: Level 3 agentic retrieval

**Feature Branch**: `docs/m2-spec` (planning only; the build gets its own branches)

**Created**: 2026-11-25

**Status**: Draft

**Input**: User description: "Plan M2 with Spec Kit." Milestone M2 in the project plan: Level 3 agentic retrieval, an XBRL tool (deferred after review, see User Story 3), and a comparison with Levels 0 to 2. Built only because Level 2 has measured failures (constitution, principle II).

## Why this level exists (measured, 25 Nov 2026)

Level 2 (hybrid search with filters, top 8 passages) answers single-filing questions well: on the 148-question set it got A 0.97, B 1.00, C 1.00 right. It fails where one answer needs passages from several filings:

- **Across companies (type D):** 0 of 8 answers listed the right companies. Retrieval found the evidence for under 40 percent of the companies, even at 20 passages.
- **Across two years (type R mention questions):** when a topic appears in both years' Risk Factors, Level 2 answered "only the newer year" in 4 of 5 cases, because the passages it retrieved came from one filing.

Source: `README.md` (rerun section), `docs/DECISIONS.md` D18, `eval/results/*_rerun.*`.

## User Scenarios & Testing *(mandatory)*

The user is a risk or procurement analyst screening companies from their own 10-K filings (project plan). The evaluator is the project owner, who compares levels on the same questions.

### User Story 1 - Compare two years of one company (Priority: P1)

The analyst asks whether a risk topic is in a company's latest 10-K, its previous one, both, or neither. The tool looks in each year's filing separately and answers with a checked quote from every filing it says mentions the topic.

**Why this priority**: The two-year failure is the clearest measured failure, it concerns one company at a time, and it is the basis of the planned new-filing alert (M5).

**Independent Test**: Run Level 3 on the 15 type R mention questions and compare with Level 2 on the same questions.

**Acceptance Scenarios**:

1. **Given** a topic in both years' Risk Factors, **When** the analyst asks which years mention it, **Then** the answer is "both" with one checked quote from each year.
2. **Given** a topic in only the newer filing, **When** asked, **Then** the answer is "only the newer year", with a checked quote from it, and the answer says the older filing was searched.
3. **Given** a topic in neither filing, **When** asked, **Then** the answer is "neither" and no quote is offered.

---

### User Story 2 - Find every company that mentions a term (Priority: P2)

The analyst asks which of the 20 companies mention a term (a supplier, a law, a region) in their latest 10-K. The tool searches each company's filing and lists the companies, each with a checked quote.

**Why this priority**: Type D is the second measured failure, and screening across companies is the analyst's core task. It costs more because it touches up to 20 filings.

**Independent Test**: Run Level 3 on the 8 type D questions and compare company lists with the keys.

**Acceptance Scenarios**:

1. **Given** a term mentioned by several companies, **When** the analyst asks which companies mention it, **Then** every listed company comes with a checked quote from its own filing.
2. **Given** a company whose filing does not mention the term, **When** asked, **Then** that company is not listed.

---

### User Story 3 - Numbers from structured data (DEFERRED, not in M2)

An XBRL lookup was in the original M2 plan. It is deferred after review (25 Nov 2026): every figure question in both question sets is keyed from XBRL, so the lookup would have to be off in every scored run, and no measured failure calls for it (constitution, principle II). It returns only with questions that can use it and a success criterion.

---

### User Story 4 - Refuse instead of guess (Priority: P1, applies to all stories)

When the evidence is not found after searching, the tool says so instead of guessing.

**Independent Test**: The share of refusals with no supporting quote, and the share of answers whose quotes fail the check, compared with Level 2.

**Acceptance Scenarios**:

1. **Given** a question whose answer is not in the filings searched, **When** asked, **Then** the tool refuses and names what it searched.

---

### Edge Cases

- A question names a company or year outside the corpus: the tool says it is outside the 40 filings.
- A topic is described in other words in one year (for example "certain minerals" against "rare earths"): the answer for a literal mention question follows the literal term, and the limit is stated.
- A filing cannot be searched (a database or search error, or the question's call cap is reached first): that filing is reported as "not searched", never as "not mentioned", and the answer covers only the filings that were searched.
- A paid model call fails: the question is marked failed in the log, and the run stops on that first error (no automatic retries, as today). This rule is about model calls. The rule above is about searches and caps.
- A type D term is mentioned by more than 12 companies: the answer can still list all of them.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST route each question to one of three paths: the unchanged Level 2 path (single-filing and numeric change questions, so types A, B, C and P keep today's behaviour), a two-year mention path (one company, two named fiscal years, a "which of ... mention" question), or a many-companies path. In the last two, each needed filing MUST be searched separately.
- **FR-002**: The system MUST judge, per filing, whether the evidence found answers the question, and MAY search that filing once more with a keyword query built by code (no model call). Each judgement is one model call, so a re-search costs one call. Model calls per question MUST be capped by path (Level 2 path 1, two years 4, many companies 30), and reaching the cap MUST follow the edge-case rule above.
- **FR-011**: The system under test MUST receive only the question text. Answer keys, evidence, options metadata, tickers and fiscal years stored with a question MUST NOT reach the router, the search or any prompt. Companies and years come from the question text and the filings table. A test MUST prove this.
- **FR-003**: Every company or year that an answer says mentions something MUST come with at least one quote from that filing that passes the existing quote check.
- **FR-004**: The system MUST refuse, and name the filings searched, when the evidence is not found.
- **FR-005**: No XBRL lookup in M2 (User Story 3 is deferred).
- **FR-006**: Every step (route, search, judgement, re-search, model call) MUST be logged per question with its inputs, outputs, tokens and time, so a wrong answer can be traced to the step that failed.
- **FR-007**: Level 3 MUST be evaluated on the same questions and with the same scoring as Levels 0 to 2, and the results MUST be reported per type next to Levels 1 and 2, including any type where Level 3 is worse. New metrics (company recall and wrong companies for type D, a passing quote per named company or year) MUST also be computed for the existing Level 2 logs, at no model cost, so the baselines use the same scoring.
- **FR-008**: A full Level 3 run MUST show a cost estimate before any paid call, and MUST stop when its spending reaches USD 3 (owner's decision, 25 Nov 2026). At most three full development runs and one test run are planned.
- **FR-009**: The current 148 questions become the development set. A fresh test set of about 50 new questions (new facts, terms and topics, same types) MUST be written before any Level 3 tuning starts, by a **separate Claude Code session** (not the session that builds Level 3), and reviewed by a fresh reviewer agent of that session against the filing text. That session saves the file and its build script only in a git-ignored folder, and reports back only the SHA-256 and counts per type. The set is then **sealed**: only the SHA-256 and counts are committed, and local blocks stop Claude Code from reading that folder during the build. No result on the test set, for any level, is produced or seen before Level 3's prompts and settings are frozen. The owner unseals it by merging a pull request, then Levels 0 to 3 run on it once, and the test-set result is the headline (owner's decision, 25 Nov 2026). The seal is best effort and is reported as such: local blocks match command text, and the separate session is the same kind of model as the builder, so it is a separate session, not an independent person. The owner's spot check of 5 to 10 test questions is optional. Without it, the questions are reported as agent-reviewed, not person-reviewed.
- **FR-010**: Level 3 MUST be callable through the existing API alongside Levels 0 to 2, so the later UI can show it.

### Key Entities

- **Question**: as today (type, key, evidence), stored for scoring only. The system under test sees only its text (FR-011).
- **Route**: which path and which filings to search, and why.
- **Step record**: one route, search, judgement, re-search or model call, with inputs, outputs, tokens, time and outcome.
- **Answer**: as today (answer, value, companies, quotes, refused), plus the filings searched.

## Success Criteria *(mandatory)*

Baselines are Level 2 on the 148-question development set (25 Nov 2026). The targets below are checked on the development set during the build, and the headline result is the frozen run on the fresh test set (FR-009), against Levels 0 to 2 on that same test set. Missing a target is reported as a negative result. It is not a reason to tune on the test questions.

### Measurable Outcomes

- **SC-001**: Two-year questions: at least 4 of the 5 "both" questions answered correctly (Level 2: 1 of 5), while at least 5 of the 6 "only newer year" questions stay correct (Level 2: 5 of 6).
- **SC-002**: Across companies: at least 80 percent of the key companies listed across the 8 type D questions, with no more than 1 wrongly listed company per question on average (Level 2: 0 of 8 fully correct).
- **SC-003**: No regression on single-filing questions: types A, B, C and P each within 1 question of Level 2.
- **SC-004**: Every company or year an answer names has a passing quote in at least 95 percent of answers.
- **SC-005**: Cost: the full 148-question run stays under the cap set in FR-008, and the report states the cost per question type next to Level 2 (Level 2: about USD 0.003 per question, measured on 25 Nov: 626,137 input and 24,191 output tokens for 148 questions).
- **SC-006**: Speed: median time per question under 60 seconds.

## Assumptions

- The corpus stays the 40 filings. The 148 questions are the development set, and the fresh test set (FR-009) is added once and then frozen.
- Each paid run (Levels 0 to 2 on the test set after unsealing, about USD 0.40 at the measured rates; each Level 3 run, capped at USD 3) is started only after the owner's yes to its estimate (constitution, principle IV).
- The answer model stays `deepseek.v3.2`. Routing is rule-based and makes no model call.
- Each extra search uses the existing hybrid search, so Level 3 adds orchestration, not a new store.
- The build happens on feature branches with pull requests, as in `AGENTS.md`. This spec plans the work and does not approve the build.
