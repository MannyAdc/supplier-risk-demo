# Run it

How to run the pipeline, the tests and the API on your own machine. Moved from the README on 30 Nov 2026 (M4 task 9).

Needs Docker, Python 3.13 and an AWS profile with Bedrock access.

```powershell
copy .env.example .env      # then fill in your own values (a person does this: Claude is blocked from .env)
git config core.hooksPath .githooks   # owner runs this once: turns on the three git hooks (secrets and tests before a commit, the commit's addresses and message, no push to main and a check of the commits a push sends)
docker compose up -d db
winget install --id Gitleaks.Gitleaks --exact   # the secret filter: without it, the commit check refuses every commit
python -m venv .venv
.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.lock   # exact, checksummed versions (the image uses the same file)
.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.lock   # test and lock tools only, not in the image
.venv\Scripts\python.exe scripts\download_filings.py
.venv\Scripts\python.exe scripts\build_chunks.py
.venv\Scripts\python.exe scripts\load_db.py
.venv\Scripts\python.exe scripts\download_xbrl.py
.venv\Scripts\python.exe scripts\embed_chunks.py 1024
.venv\Scripts\python.exe scripts\build_questions.py
.venv\Scripts\python.exe scripts\eval_retrieval.py
.venv\Scripts\python.exe scripts\build_ratios.py         # M4: the five ratios, no model
.venv\Scripts\python.exe scripts\build_risk_changes.py   # M4: the risk-heading compare, no model
.venv\Scripts\python.exe scripts\build_profiles.py --dry-run   # M4: the cost estimate; --confirm-cost runs the paid profile run
.venv\Scripts\python.exe scripts\build_snapshot.py       # M4: writes src/procrisk/static/profiles.json; needs the paid run first
.venv\Scripts\python.exe -m pytest -q
```

`scripts/embed_chunks.py`, `scripts/eval_retrieval.py` (question embeddings), `scripts/run_answers.py --confirm-cost` and `scripts/build_profiles.py --confirm-cost` call paid models. The first two pay at once. The other two have a free `--dry-run`, so run it first.

The list of filings (`data/filing_list.json`) is in the repository. Do not run `scripts/list_filings.py`: it replaces the list with the newest 10-Ks, and the answer keys fit only the 40 filings in it.

API: `uvicorn procrisk.api:app --app-dir src --port 8000`, or `docker compose --profile api up -d`. The container reads AWS credentials from your own AWS folder, mounted read-only. Limits of that setup: every profile in the folder is visible inside the container, an SSO profile will not work (it needs to write its token cache), and the app starts only if the profile named in `AWS_PROFILE` exists. Without `AWS_PROFILE`, the app uses the default AWS credential chain (on AWS, the instance role). `/ask` and `/search` need the header `X-Access-Code` with the code from `ACCESS_CODE` in `.env` (see `.env.example`). Without a code set they answer HTTP 503, unless `ACCESS_CODE_REQUIRED=false` is set on purpose. `/ask` refuses without calling the model when retrieval finds nothing, and at Level 0 when no company is named. It accepts levels 0 to 4. A Level 3 request stops before any model call that could take its spending past USD 0.25, and then returns HTTP 429. At Level 4 the same limit stops the judging instead: the filings not yet judged are marked "not searched", and the question still gets an answer (D78). The story page (`/`), the overview (`/companies`), the company pages (`/company?ticker=XXX`), the question page (`/question`) and `/profiles.json` need no code to open and make no model call. Only a question sent from the question page needs the code.

On a machine where antivirus re-signs HTTPS traffic, set `AWS_CA_BUNDLE` and `REQUESTS_CA_BUNDLE` to a certificate bundle that includes the antivirus root (see `docs/DECISIONS.md`, D5).
