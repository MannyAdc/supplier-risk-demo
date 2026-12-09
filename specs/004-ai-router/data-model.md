# Data model: An AI router for Level 3 (M5)

No database table changes. The new data lives in the run logs, the route note and the sealed question file.

## Route decision

One per Level 3 question. Written to the run log and shown in the route note.

| Field | Type | Rule |
|---|---|---|
| `router` | text | `"ai"` or `"keyword"` |
| `path` | text | `"many"`, `"two_years"`, `"level2"` or `"outside"` |
| `tickers` | list of text | only keys of `config/companies.json` |
| `fiscal_years` | list of whole numbers | only years held for those companies |
| `accessions` | list of text | from the filings table, never from the model |
| `reason` | text | why this path, in plain words |
| `fallback` | text or empty | set when the AI router's reply was not used, for example "reply was not valid". The strings are listed in `contracts/router.md`. Each one counts as a routing miss |
| `router_cost_usd` | number | the router call's cost, 0 for the keyword router |
| `router_seconds` | number | the router call's time, 0 for the keyword router |

States: the AI router's reply is first **checked**. It is then **used** (the route follows it) or **dropped** (the Level 2 path, with `fallback` set). The keyword router's result is always used.

## Natural-wording test question (sealed)

One per line in `eval/sealed_m5/questions_m5.jsonl`. Written by a separate session before the router prompt exists.

| Field | Type | Rule |
|---|---|---|
| `id` | text | unique, for example `N-M-01` (many), `N-T-01` (two years), `N-L-01` (Level 2 path) |
| `question` | text | natural wording, 3 to 500 characters |
| `kind` | text | `"many"`, `"two_years"` or `"level2"` |
| `expected_path` | text | the correct path under the rules in `research.md` (R2 and R6) |
| `expected_tickers` | list of text | the companies the question refers to |
| `expected_fiscal_years` | list of whole numbers | the years the question refers to |
| `answer` | as in M2 | the answer key, built from the filings as in M2 (mention keys recomputed from the filing text) |
| `alternatives` | list, as in M2 | other accepted answers, empty when there are none |
| `evidence` | list, as in M2 | the passages that hold the answer, each with its `phrase` |
| `needs_review` | true | as in M2: checked by AI agents |

The answer fields keep M2's names, because the scorer and the leak check in `tests/test_answer.py` read `answer`, `alternatives` and `evidence`.

Counts: 16 per kind, 48 in all. The router never reads `kind`, `expected_*`, `answer`, `alternatives`, `evidence` or `needs_review` (spec FR-004).

## Fields the scripts read

Written before the owner's field-name check (PR #124 review), from the code [read: `scripts/run_answers.py`, `scripts/score_answers.py`, `scripts/compare_runs.py`, `scripts/eval_retrieval.py`, `src/procrisk/agent/__init__.py`, `src/procrisk/evaluate.py`].

- The runner and Level 3 read `qid`, `qtype` and `question`. The loader for the M5 set maps `id` to `qid` and `kind` to `qtype` (task S7a). The file is not changed.
- The scorer reads `answer`, `answer_kind` (number, change, text, choice, terms or set), `alternatives`, `tolerance_abs`, `options`, `mention_pattern`, `tickers` and `fiscal_years`. The loader maps `expected_tickers` to `tickers` and `expected_fiscal_years` to `fiscal_years`.
- `evidence`, a list of items with `accession`, `item` (optional), `phrase`, and for set answers one `pattern` with `nocase`.

## Seal record

`eval/test_set_m5_seal.json`: the file's SHA-256, the counts per kind, `"unsealed": false` until the AI router is frozen, and the date.
