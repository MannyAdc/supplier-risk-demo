# Contract: HTTP API and question page changes (M3)

Existing behaviour of `POST /ask` (levels 0 to 3, typed response) stays the same. Changes (revised after the PR #35 review):

## Access code (FR-004)

- Every request to an endpoint that can cause a paid call, `POST /ask` and `POST /search`, must send the header `X-Access-Code`.
- Missing or wrong code: HTTP 401 with `{"detail": "A valid access code is needed. See the README for how to ask for one."}`. No retrieval, embedding or model call happens.
- Failed tries: after 20 failed tries within a minute across all clients, each further failed try waits 2 seconds before its 401. A valid code is never delayed or blocked. No forwarded-address header is trusted (research R6).
- The comparison is constant-time. The code is never logged or returned.
- When no access code is configured (local development), the API refuses `/ask` and `/search` with HTTP 503 and `{"detail": "No access code is set on this server, so questions are switched off."}`, unless the setting `ACCESS_CODE_REQUIRED=false` is given on purpose.
- Settings, read once at start (T004): `ACCESS_CODE` (at least 22 characters, about 132 bits when random, else the server does not start; the error names the setting, never the code), `ACCESS_CODE_REQUIRED` and `DEPLOYED` (each `true` or `false`, else the server does not start). `ACCESS_CODE_REQUIRED=false` with `DEPLOYED=true` also stops the start. `DEPLOYED=true` without a code starts, logs a warning, and answers 503.
- Every path needs the code except `/`, `/favicon.ico`, `/version`, `/health` and the documentation paths (`/docs`, `/docs/oauth2-redirect`, `/redoc`, `/openapi.json`), which cause no paid call. An unknown path without a code gets 401, not 404 (fails closed).
- The code is checked before the request body is read. So with a missing or wrong code, even a body that is not valid JSON gets 401. With a valid code, a body over 16,384 bytes gets HTTP 413 with `{"detail": "Content Too Large"}`, and a body that is not valid JSON gets HTTP 422.
- One exception: a request whose `Content-Length` header is over 16,384 gets 413 whatever its code, with the plain text `Content Too Large`. It comes from Starlette's body limit (set through FastAPI's `max_body_size`), and the body is still not read.
- In the deployed app (`DEPLOYED=true`), `/docs`, `/redoc` and `/openapi.json` are switched off.

## Spending limits (FR-007, research R8)

- Before each paid call, the API reserves its worst-case cost against three limits: the question's own cap (USD 0.25 at Level 3, the token-limit worst case at Levels 0 to 2), the period cap (setting `PERIOD_CAP_USD`, default 1) and the month cap (setting `MONTH_CAP_USD`, default 3). The smallest room decides.
- Period and month totals come from the `spend_log` table. The month total survives a restart. The period starts at `PERIOD_START`, which boot.sh will set to the instance boot time (T013), so the period total also survives an API restart during one switch-on. Without `PERIOD_START` (on the laptop, or when it is blank), the period starts when the process starts, so a restart starts a new period. With `DEPLOYED=true`, the server refuses to start unless `PERIOD_START` is set to a valid time that is not in the future (security review 1, finding 4).
- The reservation is taken under a lock, so two requests at the same time cannot both pass a limit.
- Embedding calls (`/search`, and the question embedding at Levels 1 to 3) are logged at their cost too.
- A request that would pass the period cap: HTTP 429 with `{"detail": "This demo session has reached its spending limit. It resets at the next start."}`. Past the month cap: HTTP 429 with `{"detail": "This month's spending limit for the demo is reached."}`. Both are sent before any model call. Past a budget's own cap (USD 0.25): HTTP 429 with `{"detail": "The spending cap for one call was reached. No answer was given."}` at Levels 0 to 2 and `/search`, where each budget covers one call, and the existing Level 3 message at Level 3, where one budget covers the whole question. A call that costs more than its worst case: HTTP 502 with `{"detail": "The call cost more than its worst-case estimate. The cost was logged. No answer was given."}`.

## Paid requests at once, and the time limit (security review 1, finding 7)

- At most 4 paid requests (`/ask` and `/search`) run at once. Any more get HTTP 503 with `{"detail": "The demo is busy with other questions. Try again in a minute."}` at once, before any call. The access code and the starting state are checked first.
- Each question has a time limit of 240 seconds (owner's choice, 26 Nov 2026). After it, no new paid call starts, and the reply is HTTP 504 with `{"detail": "This question took too long, so it was stopped. No answer was given."}` at every level. Level 3 gives no partial answer: the frozen agent logs the refused step and re-raises it (`agent/graph.py`).
- 240 seconds covers the slowest M2 Level 3 question (181 s, on an evening when Bedrock was slow). Level 3 "many" questions make up to 30 model calls one after another, which is why they take 2 to 3 minutes. Making those calls side by side would be the real speed fix. It changes frozen code, so it is left for a later milestone.
- A call that is already running can still take up to its 120-second read timeout plus botocore's default connect timeout of 60 seconds [inference], so one question can last about 420 seconds at the very worst. The page waits up to 430 seconds.

## Starting state

- Until the database answers, `GET /health` returns `{"status": "starting"}`, and `/ask` and `/search` return HTTP 503 with `{"detail": "The demo is starting. Try again in a minute."}`.
- Details (T005): "answers" means both tables the API reads, `chunks` and `filings`, exist and hold rows, so a restore that has not finished still counts as starting. This relies on each table's rows appearing at once when the restore commits it [inference: pg_restore loads each table with one COPY]. The check has a 2-second lock limit and a 3-second query limit. While starting, one check runs at a time, and a failed check is remembered for 2 seconds. `/health` sends `{"status": "starting"}` with HTTP 503. The access code is checked first, so a visitor without a code gets 401 and no database check runs. Once ready, the API stays ready: a later database failure is an ordinary error, not "starting". From then on, `/health` answers from memory with the chunk count taken by the first successful check. It opens no database connection, so it does not notice a later database failure (security review 1, finding 3).

## New endpoints

| Method and path | Access code | Returns |
|---|---|---|
| `GET /version` | not needed | `{"commit": "<40-character sha>", "started_at": "<ISO time>"}`. The commit comes from the image build argument `GIT_COMMIT`. It is `"unknown"` for a build without it, and a value that is not a full SHA stops the start. `started_at` is in UTC, fixed when the service starts. |
| `GET /` | not needed | the question page (static HTML). The page asks for the code and sends it with each question. |
| `GET /health` | not needed | `{"status": "ok", "chunks": <number>}`, or `{"status": "starting"}` with HTTP 503 |

## Question page (FR-003)

- Fields: access code, question, level (0 to 3, default 2).
- Shows: the answer or refusal, each quote with its quote-check result and cited filing, the route and filings searched (Level 3), the cost, and any error message from the API in plain words, including "starting".
- No outside scripts or fonts. Works in a current desktop browser.
- Details (T007): the page is `src/procrisk/static/ask.html`, with one inline style block and one inline script block. `GET /` sends a Content-Security-Policy that allows only those two blocks (by their SHA-256 hashes) and requests to the same server, plus `X-Content-Type-Options: nosniff` and `Referrer-Policy: no-referrer`. Every value from the API is shown as text, never as HTML. The code stays in the form field only (no browser storage).
- The cost (owner, 26 Nov 2026: "both money and tokens"): `/ask` returns `cost_usd` at every level, and the page shows it with the model token counts. At Levels 0 to 2 it is the question embedding plus the answer call. It is the real token counts times the prices in `config/prices.json`, the same figure `spend_log` holds. It is not the AWS bill.
- `GET /favicon.ico` answers 204 with no body and needs no code, so a browser's icon request never counts as a failed code try.
