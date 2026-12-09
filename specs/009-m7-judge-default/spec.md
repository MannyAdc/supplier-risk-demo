# Feature Specification: Make the M7 judge Level 4's default

**Feature Branch**: `feat/m7-judge-default`

**Created**: 2026-12-07

**Status**: Draft

**Input**: The owner's words on 7 Dec 2026 ("Start the M7 default switch with Spec Kit"), after M7 passed (docs/DECISIONS.md D125 and D127). M7's rules say: "Then the default becomes `m7`, and the README says so with the figures (task 8)" (`specs/006-judge-fix/measurement-rules.md`, section 3).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Level 4 uses the M7 judge when no judge is named (Priority: P1)

A visitor asks a question on the live demo, and Level 4 answers it. Today Level 4 checks each filing with the M6 judge, because nothing names a judge and the default is "m6". After this change, every place that does not name a judge uses the M7 judge: the demo's question page, the evaluation script for Level 4 run without its judge setting, and the code that builds Level 4's parts. The live demo changes only when the owner releases a new image.

**Why this priority**: M7 passed all three of its criteria (SC-A and SC-C in D125, SC-B and SC-C in D127), and the rules make the M7 judge the default when it passes.

**Independent Test**: Build Level 4 the way the question page does, with no judge named. Its judge is "m7". Run the Level 4 evaluation script's setup without the judge setting. It prints and uses "m7".

**Acceptance Scenarios**:

1. **Given** no judge setting, **When** the Level 4 evaluation script starts, **Then** it prints "Level 4 judge: m7" and its runs use the M7 judge.
2. **Given** an empty judge setting, **When** the setting is read, **Then** it reads as "m7".
3. **Given** the question page builds Level 4 without naming a judge, **When** a question is answered, **Then** the M7 judge checks each filing, and the route step and log record "m7".

---

### User Story 2 - The M6 judge stays available by name (Priority: P1)

The owner or the agent can still run Level 4 with the M6 judge by naming it, so M6's results can be run again and compared. Any other name is still refused before any database or model step.

**Why this priority**: M6's Level 4 is the baseline of M7's comparisons. Losing it would make the recorded results impossible to repeat.

**Independent Test**: Read the setting with "m6", "m7" and "m8". The first two are accepted, and "m8" stops with a clear error.

**Acceptance Scenarios**:

1. **Given** the judge setting "m6", **When** the setting is read, **Then** it reads as "m6", and Level 4 uses the M6 judge and quote check.
2. **Given** the judge setting "m8", **When** the setting is read, **Then** the run stops with an error that names the allowed values.

---

### User Story 3 - Recorded results stay repeatable (Priority: P1)

Every tool that produced a recorded result keeps producing it the same way. M8's level tool already names "m6", and a test now holds that. M7's run tool keeps naming each judge for each setup. A log line written before M7, which has no judge field, still reads as "m6".

**Why this priority**: The project's claims rest on results anyone can run again. A silent change of judge in an old tool would make its next run differ from its record without saying so.

**Independent Test**: Read the judge that M8's level tool and M7's run tool pass to Level 4: "m6" for M8, and the setup's own judge for M7. Read the judge of a log line with no judge field: "m6".

**Acceptance Scenarios**:

1. **Given** M8's level tool, **When** it builds Level 4, **Then** it names the judge "m6".
2. **Given** M7's run tool, **When** it builds Level 4 for the M6 setup and for the M7 setup, **Then** it names "m6" and "m7".
3. **Given** a log line with no judge field, **When** its judge is read, **Then** it reads as "m6".

---

### User Story 4 - The project's files say which judge runs, with the figures (Priority: P2)

The README says Level 4 uses the M7 judge, with M7's figures and their limits. The decision log records the switch. The status page says it in one sentence. Every comment and docstring that says the default is "m6" is corrected. The files say the live demo changes at the owner's next release.

**Why this priority**: The rules ask for the README with the figures, and the project's files must not disagree.

**Independent Test**: Search the tracked files for each statement of Level 4's default judge. Each says "m7", except records of the past, which keep their date.

**Acceptance Scenarios**:

1. **Given** the README, **When** a visitor reads about Level 4, **Then** it says the M7 judge is used, gives 13 against 9 right on the hidden set's 20 list questions, in plain words that this can still be luck (the evaluation page gives p = 0.125, no clear difference), and the harm check (won 7, lost 4 on 54 questions, "no harm seen", not "no harm"), and links to the evaluation page, which names D125 and D127. Where it sets the levels side by side, it follows M7's rule (`specs/006-judge-fix/measurement-rules.md`, section 3): no clear difference for each kind of list question unless p is below 0.025, and Level 3 has no path for the questions about many companies over two years, so Level 4's lead there is expected. The README itself names no decision codes, because its text is for visitors.
2. **Given** a tracked file that says the default is "m6", **When** it describes today's code, **Then** it is corrected.

### Edge Cases

- A judge setting with spaces only reads as empty, so as "m7".
- The question page reads no judge setting at all, so the server's environment cannot pick the M6 judge. This stays as it is (D93).
- The dry-run cost estimate sizes the judge prompt without the M7 note, about 1.4 percent of the judge's input tokens (D93). With "m7" as the default, every estimate now has this gap. It is stated, not fixed, because no paid run is planned.
- A run of the Level 4 evaluation script that resumes an older log written with the M6 judge: the judge field of each line already tells the two apart (D93). The comparison tools check that field.
- Frozen files: the M6 freeze and M7's measurement freeze hold hashes of the files this change edits. Each edit is recorded as a new step, and no earlier section is rewritten.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Reading the judge setting MUST give "m7" when the setting is missing, empty or only spaces.
- **FR-002**: Building Level 4's parts without naming a judge MUST give the M7 judge, at every level of that building (the parts' default and the builder's default).
- **FR-003**: The question page MUST use the M7 judge after this change, without reading any setting.
- **FR-004**: "m6" MUST stay accepted wherever a judge is named, and any value other than "m6" or "m7" MUST still be refused with an error that names both.
- **FR-005**: M8's level tool MUST keep naming the judge "m6" (it does today, with no test), so its recorded results stay repeatable. M7's run tool MUST keep naming each setup's judge.
- **FR-006**: A log line without a judge field MUST still read as "m6".
- **FR-007**: The M7 judge note, the quote checks, every prompt and every cost limit MUST NOT change.
- **FR-008**: Every edited file that is frozen MUST get a recorded step with its task and reason, and the freeze tests MUST pass. No earlier freeze section is rewritten.
- **FR-009**: Tests MUST fail before the change and pass after it, for FR-001 to FR-003, committed first in a commit with test files only. FR-004 to FR-006 already hold, and tests MUST pin them, so the switch cannot break them.
- **FR-010**: The README, the evaluation page, the page on how the tool works, a new decision entry, the status page, docstrings and comments MUST describe the M7 judge as the default, and MUST say the live demo changes at the owner's next release. The README, the evaluation page, the decision entry and the status page MUST also give the figures and limits of D125 and D127. The page on how the tool works gets one sentence that names the decision entry, because it explains how the tool works, not its results.
- **FR-011**: No paid model call, no new run and no AWS change is part of this feature.

### Key Entities

- **Judge**: the version of Level 4's per-filing check and its quote check, "m6" or "m7".
- **Judge setting**: the value an evaluation run reads to pick the judge. The question page reads none.
- **Log line**: one answered question in a run log, with the judge that answered it, or none if written before M7.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In all 3 ways Level 4 is started without naming a judge (the question page, the evaluation script with no setting, and building its parts directly), the judge used is "m7".
- **SC-002**: Naming "m6" gives the M6 judge in 100 percent of the ways a judge can be named, and 1 test value outside "m6" and "m7" is refused.
- **SC-003**: The 2 tools that produced recorded Level 4 results (M8's level tool and M7's run tool) name their judges, so a change of default changes neither.
- **SC-004**: A search of the tracked files finds no statement, describing today's code, that the default is "m6". Records of the past keep their date and wording.
- **SC-005**: The full test suite passes, with the new tests failing on the commit before the change.

## Assumptions

- The measured results already decide the switch. No new run is needed, and the rules ask for none.
- The live demo changes only when the owner releases a new image and restarts the server (OWNER_STEPS.md). This feature does not do that.
- M7's plan gives task 8 (README, docs, the release and the done audit) 2.0 hours. The tasks of this change add up to 3.0 hours with the first review round (`tasks.md`). The owner approved 1.0 more hour for task 8 ("Yes, approve and fix", 7 Dec 2026). More time needs the owner's yes.
