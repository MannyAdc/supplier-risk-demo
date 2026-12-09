# Security review 3: the public company pages (M4)

**Date:** 30 Nov 2026. **Commit reviewed:** `e54a52f` (main after PR #109).
**Asked for by:** the owner, 30 Nov 2026, after Claude pointed out that the first two reviews came before the company pages ("Yes, run the security review of the pages").

## Method

- A fresh reviewer agent whose only task was security read the M4 pages and what serves them:
  - `src/procrisk/api.py` (the page routes, the open paths, the access-code middleware, `load_page` and the Content-Security-Policy, `/profiles.json`)
  - `src/procrisk/static/index.html`, `companies.html`, `company.html`, `ask.html`
  - `src/procrisk/snapshot.py`, `config/party_notes.json`
  - `deploy/Caddyfile`, `deploy/compose.aws.yml`
  - `tests/test_pages.py` and the M4 page contract in `specs/003-company-risk-profiles/contracts/`
- It thought as an anonymous visitor: cross-site scripting through the snapshot or the URL, gaps in the security policy, unsafe links, any way to cause a model call, a database query or cost, cache and compression risks, leaks, and denial of service.
- It was read-only, with no request to the live site, no AWS call and no model call. It probed the app on the laptop with a test client and the fake dependencies of `tests/test_api_access.py`.
- Claude checked the two findings that rest on behaviour: finding 2 by running the reviewer's probe again, and finding 3 by reading `AccessGuard.check`. After the fixes, Claude opened the four pages in a browser on the laptop. They showed their data with no console error from the pages, a string assigned as HTML was refused, and the story page could not fetch.

Severity: high, medium, low or info. Confidence: probe (a run here, the same as [tested] in AGENTS.md), source (read in the files), or inference (the same as [inference]). "checked" means Claude checked it again.

## Result in short

Serving the public company pages does not make model calls or query the database. The USD 3 monthly cap covers model-call spending, including embedding calls. Outbound data and server time are outside that cap (finding 1). No cross-site scripting path was found. There is no high or medium finding. There are two low findings and three info findings.

## Findings

| # | Severity | Finding | Confidence |
|---|---|---|---|
| 1 | Low | The open 537 KB snapshot can be downloaded in a loop, outside the USD 3 cap | probe, inference |
| 2 | Low | A trailing slash redirected to `http://` and repeated the Host header | probe, checked |
| 3 | Info | Requests with no code counted as failed code tries | source, checked |
| 4 | Info | The security policy could be stricter | source |
| 5 | Info | No test stopped links or markup in the AI-written snapshot text | probe |

### 1. The open snapshot can be downloaded in a loop (low, probe, inference)

- **What:** `/profiles.json` is 536,986 bytes. Caddy sends it as 102,866 bytes with gzip or 100,464 with zstd, so about 103 KB with gzip (tested on 30 Nov 2026, `deploy/Caddyfile`). The reviewer first gave a lower figure, which the PR #110 review corrected. It needs no code, and nothing limits the rate. Caddy compresses it again for each request. A client that asks for no compression gets the full size.
- **Why it matters:** the USD 3 cap counts model calls only. Outbound data and server time are outside it. The USD 12 Budget works from billing data, which comes late. Before M4, the only open page was about 15 KB.
- **Fix:** a stated limit in `docs/LIMITS.md`. The 4-hour stop is the main limit. A network alarm that stops the server would need a template change, a stack update and its price read first (AGENTS.md rule 4), so it is not part of this fix.

### 2. A trailing slash redirected to plain http (low, probe, checked)

- **What:** `GET /companies/` answered `307` with `Location: http://.../companies`, and with `Host: evil.example` the location became `http://evil.example/companies`. The same held for `/company/`, `/question/` and `/profiles.json/`. Uvicorn runs behind Caddy without proxy headers, so it always sees http.
- **Why it matters:** a first-time visitor's browser would take one unencrypted step, which someone on their network could change, for example to a fake question page that asks for the access code.
- **Fix:** `FastAPI(..., redirect_slashes=False)`. A trailing slash is now "not found". It still never serves a second copy of a page (PR #88 review, finding 4).

### 3. Requests with no code counted as failed tries (info, source, checked)

- **What:** every refusal went into the shared window of failed tries, even with no `X-Access-Code` header. Since the pages are open, crawler and browser requests such as `/robots.txt` would fill it.
- **Why it matters:** a visitor who mistypes the code then waits 2 seconds. A valid code was never delayed.
- **Fix:** a request with no header is refused without counting. An empty or wrong code still counts.

### 4. The security policy could be stricter (info, source)

- **What:** the policy had no gap that matters: `default-src 'none'`, `base-uri`, `form-action` and `frame-ancestors` set, and no `unsafe-inline`. Two small steps remained.
- **Fix:** a page whose script never fetches (the story page) now gets `connect-src 'none'`. Every page now sends `require-trusted-types-for 'script'`, so the browser itself refuses a string passed where HTML is expected, and `trusted-types 'none'`, so no page can make a policy that would allow it (PR #110 review). A test fails if a page that may not connect loads data another way. A test also refuses `DOMParser`, `createContextualFragment`, `setHTMLUnsafe`, `parseHTMLUnsafe` and `srcdoc` in the page scripts. No Permissions-Policy or Cross-Origin-Opener-Policy header was added. They are of low value for these pages.

### 5. No test stopped links or markup in the snapshot text (info, probe)

- **What:** none of the strings in `profiles.json` holds `<`, `>`, a link or a control character today, and every value is shown as plain text. A future paid run could still add a plain-text link such as "see www.example.com".
- **Fix:** a test refuses `<`, `>`, `http:`, `https:`, `www.` and `javascript:` in every snapshot string except the filing links, which must start with `https://www.sec.gov/`.

## Checked and found sound

- All five page routes (`/`, `/companies`, `/company`, `/question`, `/profiles.json`), with GET, HEAD, OPTIONS, POST, PUT and DELETE, made no database, embedding or model call. Every method except GET gives 405 [probe].
- Each page sends its own hash-pinned policy, `nosniff` and `Referrer-Policy: no-referrer`. `/profiles.json` sends `nosniff` and ten minutes of public cache, which is fine for public data [probe].
- `?ticker=` is never put into a page by the server. The company page repeats it only if it matches `^[A-Z.]{1,6}$`, as text. The question page uses it only as a key into a fixed list [source].
- Snapshot values are written only as text. Chart attributes are numbers or fixed names [source].
- Filing links need the `https://www.sec.gov/` prefix and open with `rel="noopener noreferrer"`. Links between pages are relative and encoded [source].
- The access code sits in a password field and is sent only as a header to `/ask`. `form-action 'none'` keeps it out of any URL, and `frame-ancestors 'none'` blocks framing [source].
- BREACH does not apply: the compressed responses are fixed files that repeat no input, and the code never appears in a response [source].
- Errors are short and generic. The snapshot has no email address or local path [probe].
- The pages are served from memory on the event loop, so they never wait for the database or a worker thread [source].

## Owner's decision

The owner chose "Fix all" (30 Nov 2026). Findings 2 to 5 are fixed in code and tests (`tests/test_security_review_3.py`). Finding 1 is a stated limit. The code fixes reach the live demo only when the owner releases a new image (OWNER_STEPS.md steps 28 to 31, then a stop and start). Released on 1 Dec 2026 (D58): the live pages send the new policy, and three of the four page paths checked with a trailing slash (`/companies/`, `/question/`, `/profiles.json/`) answer 404 with no redirect. `/company/` was not checked live.
