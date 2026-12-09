# Data model: Level 3 search and the many-companies two-year path (M6)

No database table changes. The new data lives in the run logs, the route note and the sealed question file. The writer session of the hidden set does not read this file. It reads `writer-format.md`, which holds the sealed question record, the path rules and the key shapes, and nothing about how M6 searches (PR #141 review).

## Route decision (additions to M5's)

One per Level 3 question. Written to the run log and shown in the route note. M5's fields stay (`specs/004-ai-router/data-model.md`).

| Field | Type | Rule |
|---|---|---|
| `path` | text | M5's values, plus `"many_two_years"` |
| `terms` | list of text | 0 to 4 short phrases named by the model, each 1 to 4 words and at most 40 characters |
| `relation` | text or empty | for `many_two_years` only: `both`, `older_only`, `newer_only` or `either` |
| `fiscal_years` | list of whole numbers | for `many_two_years`: the two named years, or empty when each company's two newest filings are used |

## Term hits (per filing, in the run log)

| Field | Type | Rule |
|---|---|---|
| `accession` | text | the filing searched |
| `term_hits` | map of text to whole number | for each term, the number of chunks of this filing that match it as a whole word |
| `shown` | list of text | the chunk IDs of the term hits passed to the judge, at most 4 in the first call and 4 more in the second search |

## The answer of the many-companies two-year path

| Field | Type | Rule |
|---|---|---|
| `answer` | text | the answer sentence: the companies that fit, those that do not, those not decided, those not compared, and the cautions |
| `companies` | list of text | the tickers that fit the relation, among the companies that hold both years |
| `not_compared` | list of objects `{"ticker", "holds"}` | each company that holds only one of the two years (`holds` has that year) or neither (`holds` is empty) (D78) |
| `not_decided` | list of text | the tickers whose fit depends on a filing that was unclear or not searched (D78) |
| `quotes` | list | the checked "yes" quotes, also of companies that did not fit (a scorer reading them must know this, D78) |

## Hidden test question (sealed)

One per line in `eval/sealed_m6/questions_m6.jsonl`. Written by a separate session before the new prompts exist. The fields, the path rules and the key shapes are in `writer-format.md` only, so there is one copy. The new fields against M5 are `expected_relation`, `needs_meaning`, `yes_rule`, `not_compared` and `key_check`. The answer fields keep M2's names, because the scorer and the leak check in `tests/test_answer.py` read `answer`, `alternatives` and `evidence`.

Counts: 12 per kind, 48 in all. About 16 have `needs_meaning` set to true, spread over the four kinds. The router never reads any field except `question`.

## Seal record

`eval/test_set_m6_seal.json`: the file name, its SHA-256, the total and the counts per kind, the count with `needs_meaning`, the wording check and the key check as reported by the writer session, `"unsealed": false` until M6 is frozen, and the date.
