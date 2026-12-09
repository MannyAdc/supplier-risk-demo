# Quickstart: checking the AI router (M5)

How to see that the feature works, once stage 2 is built. Paid steps are marked and each needs the owner's yes on a dry-run cost first (AGENTS.md rule 6).

## Free checks (no model call)

1. Run the tests: `.venv\Scripts\python.exe -m pytest -q`. They include the fail-safe cases with fake replies (`contracts/router.md`) and the equivalence test of the keyword router before and after the split (research R4).
2. Score the keyword router's routing on the sealed set, after the unseal. Expected: its share of correct paths is recorded as the baseline.

## Small paid checks

3. **(paid, about USD 0.03)** Score the AI router's routing on the sealed set. Expected: path, companies and fiscal years all correct for at least 44 of 48, with no fallback, and more than the keyword router, as counts per kind (spec SC-001). A router call error stops the run.
4. **(paid, about USD 0.04)** Route the 50 old test questions with the AI router. Expected: no Level 2 question leaves the Level 2 path, and the 18 per-filing questions keep their path (spec SC-003, a regression check).

## Paid answer runs

5. **(paid, dry run first)** Level 3 on the sealed set with each router: `scripts/run_answers.py --level 3 --router keyword` and `--router ai`, each first with `--dry-run` (free, a range of costs, research R5), then `--confirm-cost` after the owner's yes. Expected: more correct "which companies" and two-year answers with the AI router, or a reported negative result (spec SC-002).

## On the question page (after the owner's release)

6. Ask "Which firms mention tariffs?" at Level 3. Expected: the route box says "Path chosen by: an AI model", the path is many companies, and the answer lists companies with checked quotes.
7. Ask "What was Apple's revenue in fiscal 2025?" at Level 3. Expected: the Level 2 path, with the same answer as at Level 2.
