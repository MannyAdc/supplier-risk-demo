# Quickstart: validate Level 3

Revised after the fresh review on 25 Nov 2026.

Prerequisites: the database is up (`docker compose up -d db`), `.env` is filled in, the AWS
profile works, and `AWS_CA_BUNDLE` is set where antivirus re-signs HTTPS (README).

1. Free checks (no AWS calls):

   ```powershell
   .venv\Scripts\python.exe -m pytest -q
   .venv\Scripts\python.exe scripts\run_answers.py --level 3 --dry-run
   ```

   Expected: all tests pass, including the text-only guard (FR-011) and the seal test. The dry
   run prints a cost estimate per path for the 148 development questions, below the USD 3 cap.

2. Paid smoke runs on the development set, each after the owner's yes to its estimate:

   ```powershell
   .venv\Scripts\python.exe scripts\run_answers.py --level 3 --only "^R-mention" --max-calls 60 --confirm-cost
   .venv\Scripts\python.exe scripts\run_answers.py --level 3 --only "^D-" --max-calls 240 --confirm-cost
   ```

   The call limits cover the worst case: 15 questions at 4 calls and 8 questions at 30 calls.
   Expected: every listed company or year has a passing quote, unsearched filings are reported
   as `not_searched`, every step is logged, and the summary line shows the cost.

3. The development run, then the freeze, then the owner's unseal pull request, then the test
   runs (tasks T018 to T022). Score with the existing script (with the new metrics) and compare
   per type with Levels 0 to 2 on the same questions.

4. Check the guards in the run log: types A, B, C and P show route `level2`, and no step shows a
   field from the question record other than its text.
