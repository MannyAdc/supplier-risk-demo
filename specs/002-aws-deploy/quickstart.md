# Quickstart: validating the AWS deploy (M3)

These are the checks that prove the feature works. Stage 1 runs none of them. Part A is local and free. Part B needs the owner's console steps in stage 2, each with its own yes.

## Part A: on the laptop (no AWS resource)

Prerequisites: Docker running, the local database loaded, `.env` set.

1. Run the tests: `.venv\Scripts\python.exe -m pytest -q`. Expected: all pass, including `tests/test_api_access.py`, `tests/test_spend.py` and `tests/test_template.py`.
2. Start the API container with a test access code set only in the shell for that run. Open `http://localhost:8000/`. Expected: the question page loads.
3. Ask a type A development question at Level 2 without a code. Expected: HTTP 401 and the plain message. No model call is logged.
4. Ask it with the code. Expected: an answer with quotes and quote checks, the same as `run_answers.py` gives for that question (FR-001).
5. Send 21 wrong codes within a minute, then one with the right code. Expected: the 21st wrong try is slowed by 2 seconds, and the right code still answers at once. Also call `POST /search` without a code. Expected: HTTP 401 and no embedding call.
5a. Restart the API container and check that the period and month totals are kept (from `spend_log`).
5b. While the database is still starting, call `/ask`. Expected: HTTP 503 "starting", shown in plain words on the page.
6. Call `GET /version`. Expected: the commit of the build.
7. Check the API container's memory with `docker stats` during a Level 3 question. Expected: the database and the API together stay well under 2 GiB (the t4g.small size).

## Part B: on AWS (owner's steps, stage 2 only)

0. One time: the owner buys the domain, creates the two SecureString parameters, deploys `deploy/template.yaml` with "Create stack" in the CloudFormation console (typing the alert email, domain and hosted zone ID, and ticking the IAM acknowledgement, from memory), and uploads the database dump (research R14). Expected: the stack reaches "CREATE_COMPLETE", and the domain resolves to the Elastic IP.
1. The owner starts the instance in the EC2 console (exact button names given at that time). Within 10 minutes, the link opens the page (SC-002).
2. From a phone or another computer, ask the 5 fixed test questions (Levels 0 to 3). Expected: the same answers and quote checks as Part A for the same commit (SC-001).
3. `GET /version` names the `main` commit that CI built.
4. Leave it running. Expected: it stops on its own about 4 hours after the start (FR-006).
5. Stop it by hand in the console. Expected: under 2 minutes of the owner's time, and the link stops answering.
6. The next day, read the cost of that period in the Billing console. Expected: within the cost table's estimate in `plan.md` (SC-004).
