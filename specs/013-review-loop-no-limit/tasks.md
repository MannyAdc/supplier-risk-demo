# Tasks: The review loop has no round limit

**Input**: [spec.md](spec.md), [plan.md](plan.md)

## Phase 1: Red (User Story 1 and 2)

- [x] T001 [US1] Turn the 5-audit test round in tests/test_check_pr_body.py: 5 audits without two clean ones in a row plus a "Left for the owner" line fail, and two more clean audits of the final version pass, with the line kept (FR-001, FR-002). About 0.1 h.
- [x] T002 [US2] Change the wording needles in tests/test_check_pr_body.py and tests/test_m8_set_rules.py to the new phrases: "no limit on rounds" and the owner's words in the review loop item, "however many rounds" in "What a pull request must be" (FR-004). About 0.1 h.
- [x] T003 Commit T001 and T002 alone and record which tests fail on main (FR-005). About 0.1 h.

## Phase 2: Green

- [x] T004 [US1] Remove MAX_AUDITS and the 5-audit exit from scripts/check_pr_body.py, and update its docstring and AUDITS_HELP (FR-001, FR-002, FR-003). About 0.1 h.
- [x] T005 [US2] State the rule in AGENTS.md, .github/pull_request_template.md and a short D130 in docs/DECISIONS.md (FR-003). About 0.2 h.
- [x] T006 Run the full test suite (SC-002). About 0.1 h.

## Phase 3: Review

- [x] T007 Run speckit-converge, the local checks of AGENTS.md "The check", open a draft pull request whose text names the change to scripts/check_pr_body.py (AGENTS.md, "What the check cannot do"), and run the review loop until two fresh reviews in a row find no mistake. About 0.5 h. (Done: `speckit-converge` found no gap, audits 9 and 10 were clean, merged as PR #233 on 8 Dec 2026.)

## Dependencies

T001 to T003 before T004 and T005. T006 before T007.
