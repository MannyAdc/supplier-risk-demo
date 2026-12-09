# Data model: Level 3 agentic retrieval

Phase 1, revised after the fresh review on 25 Nov 2026. Fields are what the code stores or passes
between steps. Existing entities keep their current fields.

## Question (existing, for scoring only)

As today: qid, qtype, question, tickers, fiscal_years, answer, answer_kind, evidence, options,
alternatives. These records are read by the run and scoring scripts. The system under test
receives only the `question` string (FR-011). The entry point is `run_level3(question_text, ...)`.
The run script reads `qid` and `qtype` for its log, then passes only the text. A test passes a
record whose answer, evidence, options, alternatives, tickers and fiscal-year fields raise an
error when read.

Development questions: `eval/questions_draft.jsonl` (148). Test questions: a sealed file in
`eval/sealed/` (git-ignored), written by a separate session, whose SHA-256 and counts per type
are in `eval/test_set_seal.json` with `"unsealed": false` until the owner unseals.

## Route

| Field | Meaning |
|---|---|
| path | `level2` (unchanged Level 2 answer), `two_years` (mention question, one company, two years), `many` (several companies), or `outside` (a mention question naming a fiscal year that no filing of the named companies has: a refusal with no call, task T016; other questions keep the Level 2 path) |
| accessions | filings to search, looked up in the filings table from companies and years parsed from the question text |
| reason | the rule that chose the path |
| call_cap | 1, 4 or 30 model calls for this question (R6) |
| years | on the `two_years` path, the two fiscal years parsed from the question text |

## Filing finding

One per filing on the `two_years` and `many` paths.

| Field | Meaning | Rule |
|---|---|---|
| accession, ticker, fiscal_year | the filing | |
| verdict | `yes`, `no`, `unclear` or `not_searched` | `not_searched` when the search failed or a cap was reached first. `unclear` when the reply was not in the asked form, or the model said yes but its quote failed the check (added in PR #15; the refusal rule below approved by the owner in the PR #19 review, 25 Nov 2026). Neither ever counts as `no`. |
| quote, chunk_id | the supporting quote | required when verdict is `yes`, and it must pass the quote check |
| searches | 1 or 2 | at most one re-search |

## Step record

One per route, search, judgement, re-search or model call (FR-006).

| Field | Meaning |
|---|---|
| qid, step_no, kind | which question, order, and `route`, `search`, `judge`, `research`, `answer` or `refuse` |
| inputs, outputs | short summaries (chunk ids, verdicts, query text), never secrets |
| input_tokens, output_tokens, cost_usd | from the model reply and `config/prices.json` |
| seconds, ok, error | timing and outcome |

## Answer (existing, extended)

Existing fields (answer, value, companies, quotes, refused, format_error), plus:

| Field | Meaning |
|---|---|
| route | the Route used |
| filings_searched | each filing with its verdict |
| step_count | number of steps for this question |
| cost_usd | total cost for this question |

On the `many` path, `companies` lists exactly the filings with verdict `yes` and a passing
quote. On the `two_years` path, the answer text is built by code from the two verdicts and the
years parsed from the question text ("both", "only fiscal <year>", "neither"), never from the
question's stored options (FR-011). A `not_searched` or `unclear` filing makes the answer a
refusal that names it instead (task T012, `procrisk/agent/assemble.py`).

## Run budget

| Field | Meaning | Rule |
|---|---|---|
| cap_usd | 3.00 | owner's decision (FR-008) |
| spent_usd | running total | a call is not started if its worst case could pass the cap. The run then stops and says so. |
