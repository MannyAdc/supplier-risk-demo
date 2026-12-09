# Quickstart: checking M4 works

## Part A: on the laptop (free, after stage 2 code is merged)

1. Start the database: `docker compose up -d db`.
2. Run the tests: `.venv\Scripts\python.exe -m pytest -q`. All pass.
3. Make the ratios (free, no model): the ratios script prints a table of 20 companies by 5 ratios, each cell a value, "not reported" or "not meaningful". A separate Claude checker compares every input of 3 companies (CVX, BA, LMT) with the printed statements (SC-002, changed 29 Nov 2026, D50).
4. Make the risk headings and changes (free, no model): the script prints, per company, the heading counts and "compared" or "not compared" with the reason.
5. Dry run of the profile script (free): it prints the prompt tokens per filing and the total cost estimate. Claude sends the owner the estimate. Stop here until the owner says yes (rule 6).

## Part B: the paid run (owner's yes needed)

6. Run the profile script with the cost confirmation flag. One attempt per call. If it stops at an error, report it and wait.
7. Read the run's line in `profile_runs`: tokens, cost, quotes checked and failed. Check the cost is within 50% of the dry run (SC-007).
8. A Claude checker reads every theme in all 40 filings against the filing text and flags any that are not fair. The owner reviews every flagged theme and all themes of one company of the owner's choice, and marks each fair or not fair (SC-004, changed 29 Nov 2026, D50).
9. Export the snapshot, run the tests again, and open the pages locally (`/`, `/companies`, `/company?ticker=BA`, `/question?ticker=BA`). Check that a question without the access code is still refused.

## Part C: on AWS (owner steps, as for an M3 release)

10. After the pull request is merged, the owner follows deploy/OWNER_STEPS.md steps 28 to 31: check the commit the push job built, check the image, and set the image tag. Then a stop and start, because the server reads the tag only when it starts (D49). Steps 26 and 27 only if the push job did not run.
11. From a phone: open `/`, read the story, open the overview, sort by a ratio, open a company, open a theme. Note how long each page takes (SC-006).
12. Check the spending total did not change while opening the pages (SC-005).
13. Stop the instance.
