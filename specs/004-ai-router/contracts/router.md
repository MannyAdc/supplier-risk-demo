# Contract: the router

Both routers give a route decision (`data-model.md`). Only the AI router calls a model.

## Input

- `question_text`: the visitor's question, as typed, after the existing length checks.
- `companies`: from `config/companies.json`, as `ticker` and its names.
- `filings`: from the filings table, as `accession`, `ticker` and `fiscal_year`.

Nothing else. No answer key, evidence, expected path or other stored field reaches either router.

## The AI router's model reply

One JSON object and nothing else. The one leniency: a Markdown code fence around the object is removed first. Text before or after the object makes the reply not valid (PR #119 review):

```json
{"path": "many", "tickers": [], "fiscal_years": []}
```

- `path`: exactly one of `"many"`, `"two_years"`, `"level2"`.
- `tickers`: a list of tickers from the given company list. Empty when no company is named.
- `fiscal_years`: a list of four-digit years. Empty when no year is named.

Examples of the intended meaning (the prompt's own examples are chosen so they match no sealed test question, R9):
- "Which businesses talk about cyber attacks?" gives `{"path": "many", "tickers": [], "fiscal_years": []}`
- "Did Lockheed bring up Taiwan in both fiscal 2024 and fiscal 2025?" gives `{"path": "two_years", "tickers": ["LMT"], "fiscal_years": [2024, 2025]}`
- "What was Apple's revenue in fiscal 2025?" gives `{"path": "level2", "tickers": ["AAPL"], "fiscal_years": [2025]}`

## Checks by code (research R2 and R3)

| Reply | Result |
|---|---|
| Not one JSON object, or wrong field types | Level 2 path, `fallback` = "reply was not valid" |
| `path` not one of the three | Level 2 path, `fallback` = "unknown path" |
| Ticker not in the list | dropped |
| Year in the reply not held for the named companies | dropped |
| `two_years` with one company and no fiscal years in the reply | that company's two filings, if it holds exactly two. Otherwise Level 2 path, `fallback` = "two-year route did not fit". This applies only when the reply named no years: named years that are all dropped do not count as none |
| `two_years` without exactly one company, or with a number of years other than zero or two, after the checks | Level 2 path, `fallback` = "two-year route did not fit" |
| `many` with exactly one company after the checks | Level 2 path, `fallback` = "many-companies route did not fit" (a one-company question, as the keyword router treats it today) |
| `many` with two or more years | Level 2 path, `fallback` = "many-companies route did not fit" (research R6) |
| Path `many` or `two_years`, and the question text names a year that no filing holds for the companies | the existing "outside" refusal, as today. The years come from `extract_filters` on the question text, not from the reply. This check runs before the two "did not fit" checks |
| Call error or time-out | Level 2 path, `fallback` = "router call failed", no second attempt. In an evaluation run, the run stops |

Every fallback counts as a routing miss in the routing score (research R3).

## Cost and limits

The router call counts against the question's budget and the switch-on and month limits, like any other call. It has its own counter of one call per question, apart from the path's call cap (research R5). It is one extra call per Level 3 question, at about 1,000 input and 40 output tokens [inference, `price-check.md`].
