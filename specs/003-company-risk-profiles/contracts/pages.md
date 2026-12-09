# Contract: pages and routes (M4)

All new routes are read-only GET routes and make no model call (FR-009). They need no access code (FR-011, an owner choice that can be reversed).

## How the access code decides (existing, M3)

`AccessMiddleware` in `src/procrisk/api.py` lets a request through without the code only if its path is in `OPEN_PATHS`, as an exact path (a trailing slash is ignored), for any method. `tests/test_api_access.py` pins the set, so a path joins it only by changing that test on purpose, and it asserts that `/ask` and `/search` are not open. A page load from a browser sends no access-code header, so a page at a path outside `OPEN_PATHS` cannot load at all (PR #84 review, finding 1).

So M4 keeps every page at its own exact path, with no path pattern, and adds exactly these to `OPEN_PATHS`: `/companies`, `/company`, `/question` and `/profiles.json`. `/` is open already. The middleware itself is not changed. A POST to one of these paths reaches the app and gets 404 until the page's route exists, then 405 (method not allowed), with no database or model call [tested: `tests/test_api_access.py`, M4 task 11]. HEAD and OPTIONS get 405 as well. A test also fails if any route on an open path accepts a method other than GET (PR #88 review, findings 1, 3 and 5).

## Routes

| Route | Returns | Notes |
|---|---|---|
| `GET /` | the story page (HTML) | the problem, the user, why it is hard, the diagram, the limits line, a link to the overview. Before M4, `/` served the question page |
| `GET /companies` | the overview (HTML) | reads `/profiles.json` in the browser, sorts and filters there |
| `GET /company` | the company page (HTML) | `?ticker=XXX` picks the company. The query string is not part of the path, so one exact open path serves all 20. An unknown ticker shows a "not one of the 20 companies" message |
| `GET /question` | the existing question page (HTML) | moved from `/`. `?ticker=XXX` fills in the company. It is a static page and costs nothing to load |
| `GET /profiles.json` | the snapshot (JSON) | read-only, cached by the browser |
| `POST /ask`, `POST /search` | unchanged | need the access code and keep the spending limits. These paths are never in `OPEN_PATHS` |
| `GET /health`, `GET /version` | unchanged | |

## Page rules that tests check

- No `<script src>`, `<link href>`, CSS `url()` or `@import` to another host, and no `fetch()` to another host (FR-013).
- Each page is served by `load_page` (generalised from one page to several) with its own `Content-Security-Policy`: `default-src 'none'`, one inline script and one inline style, each pinned by its hash, as `ask.html` is now (PR #84 review, finding 2). No `style=` attribute anywhere in a page, because a hash-only `style-src` blocks it.
- Judging words are matched as whole phrases, case-insensitive, in the static pages and in the snapshot's theme titles and summaries (FR-012). Banned phrases: "low risk", "medium risk", "high risk", "risk score", "risk rating", "credit score", "safe supplier", "risky supplier", "we recommend", "should buy", "should sell", "strong buy". Words in a phrase may be split by spaces or hyphens, so "high-risk" is banned too. The limits line's "not a credit rating" holds no banned phrase, so no allowed list is needed (PR #96 review, findings 4 and 5). Single words such as sell, safety or rating are not banned, because filings use them in plain description ("we sell products"). A flagged summary fails the test. It is then fixed by hand or by a new run, never by loosening the match (PR #84 review, finding 3).
- The limits line is on the story page (FR-002).
