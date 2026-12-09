# Contracts: API and run log

Revised after the fresh review on 25 Nov 2026.

## POST /ask (existing endpoint, level 3 added)

Request: as today, with `level` allowing 0 to 3.

```json
{"question": "Which companies mention TSMC in their most recent 10-K?", "level": 3}
```

Response: every existing field (notice, level, filters, answer, value, companies, refused,
format_error, quotes, retrieved, tokens), plus:

```json
{
  "route": {"path": "many", "reason": "wording: which companies", "call_cap": 30},
  "filings_searched": [{"accession": "...", "ticker": "NVDA", "fiscal_year": 2026, "verdict": "yes"}],
  "step_count": 44,
  "cost_usd": 0.07
}
```

(Example: 1 route step, 20 searches, 20 judgements, 2 re-searches with their judgements, 1
assemble step gives 44 steps.)

Rules:
- Each company in `companies` has a `filings_searched` entry with verdict `yes` and at least one
  entry in `quotes` from that filing whose status passes the quote check.
- A `not_searched` verdict is reported, never shown as `no`.
- Typed response models (Pydantic) are added for this endpoint, which also closes the UI gap
  found on 25 Nov (no response schema in the OpenAPI file).

## Run log (eval/runs/<time>_level3_<model>.jsonl)

One line per question, as today (qid, qtype, level, model, reply, quotes, input_tokens,
output_tokens, seconds), plus `route`, `filings_searched`, `step_count` (a number, as in the API)
and `steps` (the list of step records from `data-model.md`; the API returns only the count). A
summary line at the end gives the total cost and whether a cap stopped the run.
