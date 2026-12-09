# Security review 1: the API on the laptop (M3 task T008)

**Date:** 26 Nov 2026. **Commit reviewed:** `b89ec5e` (main after PR #49).
**Asked for by:** the owner, 26 Nov 2026 ("also add the security reviews").

## Method

- A fresh reviewer agent whose only task was security read the whole API path:
  - `src/procrisk/api.py`, `spend.py`, `db.py`, `config.py`, `static/ask.html`
  - `db/schema.sql`, `Dockerfile`, `docker-compose.yml`, `.env.example`
  - the requirements files and the CI workflow
  - the contract, FR-004, FR-007, R6 and R8
  - the Level 3 agent and `answer.py`, as far as a question flows into paid calls
- It was read-only, with no network, no AWS and no paid call. It ran the test suite (582 passed, 1 skipped) and small probes with fake services. It read library source where a claim depends on a library.
- Claude checked the findings marked "checked" below against the files.
- A library check with pip-audit 2.10.1 (Apache 2.0, maintained by the Python Packaging Authority, read on PyPI and its README on 26 Nov 2026). It checked the packages installed in the project environment against the PyPI vulnerability data.

Severity: high, medium, low or info. Confidence: probe (a run here, the same as [tested] in AGENTS.md), source (read in the code or the installed library; not an official web page, so not [read]), or inference (the same as [inference]).

## Result in one line

Nothing lets someone without the access code cause a paid call or get past the spending limits. There are three medium findings. Finding 1 needs the code. Finding 2 needs a laptop-built image to leave the laptop. Finding 3 needs neither: anyone can call `/health`.

## Library check

pip-audit found **no known vulnerabilities** in 89 installed packages, and skipped none [tested, 26 Nov 2026]. The 89 include the development tools and pip-audit's own helpers. Limit: `requirements.txt` gives minimum versions only (`>=`), so a later image build can install newer versions than the ones checked here (see finding 8).

## Findings

| # | Severity | Finding | Confidence |
|---|---|---|---|
| 1 | Medium | CPU load from quote checks | probe |
| 2 | Medium | The local names list can be copied into the image | source, checked |
| 3 | Medium | `/health` opens a database connection on every call | probe |
| 4 | Low | A restart starts a new spending period when `PERIOD_START` is not set | source, checked |
| 5 | Low | "1 token per character" is not a hard upper bound | inference |
| 6 | Low | Missing token counts are recorded as cost 0 | source, checked |
| 7 | Low | Long requests can hold all worker threads | inference |
| 8 | Low | Supply chain: unpinned packages, base image and CI actions | source |
| 9 | Low | A laptop-built image may trust the antivirus certificate | source |
| 10 | Info | Prompt injection through the question | source |
| 11 | Info | Error replies and headers | source |
| 12 | Info | `DEPLOYED` defaults to false | source |

### 1. CPU load from quote checks (medium, probe)

- **Where:** `api.py` (Levels 0 to 2), `answer.py` `check_quotes`, `quotecheck.py` `check_quote`.
- **What:** at Level 0 (where nothing is cited), and when a quote cites an excerpt that was not retrieved, each quote is checked against every filing in scope. Otherwise it is checked against one filing. When the exact match fails, `normalize()` runs over the whole filing text, again for every quote. A Level 0 question that names all 20 companies puts 40 filings in scope.
- **Scenario:** someone with the code asks a Level 0 question naming every company and asking for many quotes. It costs about USD 0.002. In the reviewer's probe, 20 quotes against 40 synthetic filings took 20.8 s of CPU in one request. The probe report gave the filings as "636 KB" without saying whether that is each filing or the total. This report did not rerun the probe. The fix pull request measures it again. The work holds Python's global lock, so the whole server slows down, `/health` too. The period cap allows hundreds of such questions.
- **Fix:** normalize each filing once and keep the result. Cap the quotes per reply and the quote length. Limit how many companies a Level 0 question may name.
- **Fixed in PR #52:** each filing is normalized once per process, and at most 10 quotes are checked. The 800-token output limit already bounds the quote length, and the company count was left as it is. On the real filings, the slow case went from 59.8 s to about 3 s once and 0.2 s after.

### 2. The local names list can be copied into the image (medium, source, checked)

- **Where:** `Dockerfile` line `COPY config/ config/`, and `.dockerignore`.
- **What:** `config/names_denylist.txt` is git-ignored and holds names for the secret scan. `.dockerignore` does not exclude it, so every laptop build copies it into the image.
- **Scenario:** a laptop-built image is pushed or shared, and the names leave the laptop. That would break AGENTS.md rule 2. No image has been pushed. Local images built before now may already hold the file.
- **Fix:** exclude it in `.dockerignore`, or copy only `companies.json` and `prices.json`. Add a test. Optionally, the owner removes old local images.
- **Fixed in PR #51:** both. The Dockerfile copies only the two files, and `.dockerignore` is an allow-list for `config/`. The old local image held only `companies.json`.

### 3. `/health` opens a database connection on every call (medium, probe)

- **Where:** `api.py` `health()`.
- **What:** once the API is ready, every `/health` call from any caller (no code is needed) opens a database connection and counts the chunks, in a worker thread.
- **Scenario:** a flood of `/health` calls fills the 40 worker threads [source: AnyIO 4.16.0's default thread limit, `anyio/_backends/_asyncio.py`], and questions wait in line.
- **Fix:** keep the chunk count from the readiness check and return the kept value.
- **Fixed in PR #53:** `/health` answers from memory once ready, and the four free endpoints are async. After start-up, `/health` no longer notices a later database failure (stated in the contract).

### 4. A restart starts a new spending period when `PERIOD_START` is not set (low, source, checked)

- **Where:** `spend.py` `_period_start_setting()`.
- **What:** without `PERIOD_START`, the period starts when the process starts. The month total is kept across restarts, but the period total starts again.
- **Scenario:** the API crashes or runs out of memory during a switch-on (finding 1 could cause it) and restarts. A new USD 1 period begins. The month cap of USD 3 still holds.
- **Fix:** boot.sh sets `PERIOD_START` (T013, planned). Also refuse to start when `DEPLOYED=true` and `PERIOD_START` is missing. Correct the contract line that says a restart does not reset the totals.

### 5. "1 token per character" is not a hard upper bound (low, inference)

- **Where:** the worst-case reservations in `api.py` and the Level 3 nodes.
- **What:** unusual Unicode text can be more than one token per character [inference: tokenizers not read].
- **Scenario:** the real cost is still logged, and the reply is 502. But several such calls at once can pass a cap by a small amount.
- **Fix:** count the whole prompt (system prompt, excerpts and question) in UTF-8 bytes for the worst case.
- **Fixed in PR #55 for every embedding (Level 3's question embedding too) and the Level 0 to 2 answer call:** the worst case counts UTF-8 bytes. The Level 3 judge and answer nodes are frozen and still count characters. A call that costs more than its worst case is still logged at its real cost and answered with 502.

### 6. Missing token counts are recorded as cost 0 (low, source, checked)

- **Where:** `answer.py` `call_model`: `usage.get("inputTokens", 0)`.
- **What:** if a model reply has no usage numbers, the call counts as free. The embedding code raises an error in the same case.
- **Fix:** raise an error when the counts are missing, so the worst case stays recorded. `answer.py` is a frozen file, so the fix needs a new hash and a reason in `eval/level3_freeze.json`.
- **Fixed in PR #55 for the spending record, without changing a frozen file:** the spending budget treats 0 input tokens as a missing count. A real call always has input tokens [inference]. The worst case stays recorded as the cost, so the record keeps the higher cost rather than 0, and a warning is logged. This covers the spending record (`spend_log`) of every API call, Level 3 included, because they all go through that budget. **Not covered:** the frozen Level 3 node still works out its own cost from the missing counts, so a Level 3 reply's `cost_usd` can read 0 while `spend_log` holds the worst case. The evaluation scripts use the older frozen budget and are not covered either.

### 7. Long requests can hold all worker threads (low, inference)

- **What:** there is no overall time limit per question. Level 3 can make up to 30 calls, each with a 120-second read limit. The page stops waiting after 4 minutes, but the server keeps calling and paying.
- **Scenario:** 40 parallel questions from a code holder fill the worker threads (the AnyIO default above) and block `/`, `/version` and `/health`.
- **Fix:** a time limit per question, checked before each call. Allow only a few paid requests at once and answer 503 when full. Make the simple endpoints async.
- **Fixed in PRs #53 and #56:** the simple endpoints are async (PR #53). At most 4 paid requests run at once, and any more get 503 at once. Each question has a 240-second limit (owner's choice), checked before each paid call through the budget (PR #56). After it the reply is 504 with no answer, at Level 3 too. A call already running can still take about 120 to 180 seconds more.

### 8. Supply chain (low, source)

- `requirements.txt` uses `>=` with no hashes. Only `langgraph` is pinned.
- The base image `python:3.13-slim` is pinned by tag, not by digest.
- CI actions are pinned by tag (`@v7`), not by commit SHA.
- **Fix:** a lock file with hashes, a digest for the base image, commit SHAs for the actions (T009 already asks for pinned actions), and pip-audit in CI.

### 9. A laptop-built image may trust the antivirus certificate (low, source)

- **Where:** `Dockerfile` (the `extra_ca` build secret becomes the image's trust store).
- **Scenario:** an image built on this laptop is deployed. The instance then trusts the antivirus certificate authority.
- **Fix:** deploy only images built by CI (T009 and the owner steps).

### 10. Prompt injection through the question (info, source)

- A question can override the system prompt. It can turn Level 0 into a general chatbot, make text that reads like investment advice, invent quotes (they show as "not found"), and push Level 3 onto its most expensive route (30 judge calls, capped at USD 0.25 a question).
- It cannot get around the access code or the caps.
- With a leaked code, about 4 Level 3 questions use up a USD 1 period. Visitors are then refused until the next switch-on or a new code.
- **Fix:** state this in the README limits (T022).

### 11. Error replies and headers (info, source)

- The Level 3 502 reply names the error type, for example `OperationalError`.
- An unexpected error at Levels 0 to 2 gives a plain "Internal Server Error" (no traceback, debug is off). The page then shows "HTTP 500".
- Only `/` sends `nosniff` and the CSP. JSON replies send no security headers.
- HSTS belongs in the Caddyfile (T012).
- The local compose file mounts the whole `~/.aws` folder read-only (all profiles). This is laptop only and already stated in the README.

### 12. `DEPLOYED` defaults to false (info, source)

- If the AWS settings forget `DEPLOYED=true`, `/docs` is on and `ACCESS_CODE_REQUIRED=false` is allowed.
- **Fix:** a T012 test that the AWS compose file sets `DEPLOYED=true` and `PERIOD_START`.

## Checked and found sound

- **Access check:** without a code, `/ask`, `/ask/`, `/%61sk`, `/health/../ask`, `OPTIONS /ask` and unknown paths all gave 401, with no embedding, model or reservation call [probe]. A chunked 40 KB body without a code gave 401. With the code, a body over 16 KB gave 413.
- **The code:** compared with `hmac.compare_digest`. Not in reprs, errors, logs or replies. The uvicorn access log does not log headers. The page keeps it in a password field with no browser storage. The slow-down never delays a valid code and holds no worker thread.
- **`spend_log`:** the worst case is written under an advisory lock before each call. It stays if the cost is never recorded or the process dies. The month is in UTC. A future `PERIOD_START` is refused.
- **Paid calls:** every call site reserves first, including all Level 3 calls.
- **SQL:** every value is passed as a parameter.
- **Page:** text only (`textContent`), a hash-based CSP with `default-src 'none'`, `frame-ancestors 'none'` and `form-action 'none'`, and nothing loaded from outside.
- **Image and CI:** a non-root user, `.env` is excluded, the compose ports are bound to 127.0.0.1, and CI has `contents: read`. The build secret's mount is not kept in a layer, but its content becomes `/app/ca-bundle.pem` in the image (finding 9).

## Which task each finding belongs to

- **Now**, in small fix pull requests (owner, 26 Nov 2026: "fix, start with the name list/quote"): 1, 2, 3, 4 (the start guard), 5, 6, 7.
- **Added to a later task by this pull request** (the task text did not cover them before):
  - T009: a lock file with hashes, a digest for the base image, commit SHAs for the actions, and pip-audit in CI (finding 8). Deploy only CI-built images (finding 9).
  - T012: HSTS in the Caddyfile (finding 11), and a test that the AWS compose file sets `DEPLOYED=true` and `PERIOD_START` (finding 12).
- **Already in a later task:** boot.sh sets `PERIOD_START` (finding 4, T013). The README limits, including prompt injection (finding 10, T022).
- **No task:** the rest of finding 11 (the error type in the Level 3 502 reply, and no `nosniff` on JSON replies). Both are low value. They can join a fix pull request if the owner wants.
