# Data model: Company risk profiles (M4)

Two places hold the data (research R5):
- **Postgres on the laptop**: the tables below, written by the profile scripts. They keep each run, its cost and its quote-check counts, like the evaluation tables.
- **`src/procrisk/static/profiles.json`**: a read-only snapshot exported from those tables, committed, and shipped in the image. The pages read only this file.

New tables go into `db/schema.sql` with `CREATE TABLE IF NOT EXISTS`. On the server, `deploy/boot.sh` applies `db/schema.sql` at every boot, so the new tables also appear there, empty. The server never writes or reads them: the pages read only the snapshot file. No existing table changes, so the spending total and the chunks are not touched (PR #84 review, finding 7).

## Tables

### profile_runs
One row per run of the profile script (dry or paid).

| Column | Type | Rule |
|---|---|---|
| run_id | text, primary key | `YYYYMMDD_HHMMSS`, from the clock |
| started_at, finished_at | timestamptz | finished_at is null if the run stopped at an error |
| model_setting | text | the named setting, never a raw model id in code (rule 4) |
| dry_run | boolean | a dry run makes no model call and costs 0 |
| input_tokens, output_tokens | integer | from the API's usage fields, never estimated, 0 for a dry run |
| cost_usd | numeric | tokens times the prices in `config/prices.json`. It fails closed: a call that fails after it was sent counts its worst case |
| error | text | the first error, if the run stopped (one attempt per call, rule 6) |
| filings_done | integer | filings whose themes were stored |
| quotes_total, quotes_passed | integer, integer | the quote-check counts of all theme and party quotes |
| problems | integer | notes from the reply rules (`src/procrisk/profiles.py`): a theme or party dropped, quotes or themes cut, a summary over two sentences, a filing with fewer than 3 themes |

### standing_ratios
One row per company, fiscal year and ratio. Made by code from `xbrl_facts`, no model.

| Column | Type | Rule |
|---|---|---|
| ticker, fiscal_year, ratio | text, integer, text | primary key. ratio is one of `acid`, `operating_margin`, `net_debt_to_ebitda`, `interest_cover`, `fcf_to_net_debt` |
| accession, report_date | text, date | the 10-K the inputs come from, and its balance-sheet date |
| status | text | `ok`, `not_reported`, `not_meaningful` or `not_applicable` (for a bank, research R1, PR #84 review, finding 4) |
| value | numeric | null unless status is `ok` |
| reason | text | required when status is not `ok` |
| note | text | optional, shown next to an `ok` value: an operating loss shown as it is or counted as zero, or optional inputs (leases, short-term investments) not reported and counted as zero, or how inventories were read (research R1, `src/procrisk/standing.py`) |
| inputs | jsonb | each input's concept, value, unit, period end and accession. An input counted as zero after a check of the printed balance sheet has no concept (GOOGL's inventories) |
| formula | text | the formula from research R1, written out |

### risk_themes
One row per theme, per filing.

| Column | Type | Rule |
|---|---|---|
| theme_id | bigserial, primary key | |
| run_id | text, references profile_runs | |
| ticker, accession, fiscal_year | text, text, integer | the filing |
| position | integer | 1 to 8, in the model's order |
| title | text | at most 80 characters |
| summary | text | at most two sentences. A test checks it for judging words (FR-012) |

### profile_quotes
One row per quote, for a theme or a named party.

| Column | Type | Rule |
|---|---|---|
| quote_id | bigserial, primary key | |
| theme_id | bigint, references risk_themes, nullable | set for a theme quote |
| party_id | bigint, references named_parties, nullable | set for a party quote. Exactly one of theme_id and party_id is set |
| text | text | as the model returned it |
| check_passed | boolean | the result of the existing quote check, unchanged |
| item | text | `1A` for themes. The Item the quote was found in |

### named_parties
One row per supplier or customer a filing names.

| Column | Type | Rule |
|---|---|---|
| party_id | bigserial, primary key | |
| run_id, ticker, accession | text | |
| name | text | as written in the filing |
| role | text | `supplier` or `customer` |

### risk_headings and risk_changes
Made by code from the raw HTML (research R2), no model.

| Table | Columns | Rule |
|---|---|---|
| risk_headings | ticker, accession, fiscal_year, position, text | one row per Item 1A sub-heading found |
| risk_changes | ticker, kind (`added` or `removed`), heading_text, fiscal_year, accession, similarity, check_passed | a heading that was not paired with a heading of the other year. Pairing is one to one, so `similarity`, the best word overlap with any heading of the other year, can be above the threshold when that heading was already paired (PR #92 review, finding 5). `fiscal_year` and `accession` are the filing it appears in. The heading is the quote shown for the change (FR-008), and `check_passed` is the existing quote check's result on that filing (PR #84 review, finding 8) |
| risk_compare_status | ticker, status (`compared` or `not_compared`), reason, unchanged, total | one row per company. `not_compared` when fewer than 10 headings were found in a year, or when fewer than a third are unchanged (research R2). `unchanged` counts headings with the same text in both years, `total` the headings of the year with more |

## The snapshot file

`profiles.json` holds, per company: ticker, name, sector, the two fiscal years, the ratios with their inputs, the themes with their quotes (only quotes that passed the check are marked as checked), the named parties whose role was confirmed, the risk changes or the "not compared" reason, and the run_id it came from. The file has no field for a score or rating.

Made by `scripts/build_snapshot.py` with `src/procrisk/snapshot.py` (task 7). Also per company: `bank` (true for JPM), `legal_name`, the filings with their SEC links, and `parties_left_out`, the number of named parties not shown. Per ratio: its `accession` and `figure_notes`, the notes from research R1 for that ratio and year (`config/figure_notes.json`). An input keeps its own accession only when it differs from the ratio's. Per theme: `check`, which is empty unless the theme check flagged it, and then holds the checker's verdict and reason (D50, D51). Per quote: `item`, "1A" when the quote passed and is also inside the Item 1A text, else empty, so a page says "Item 1A" only when that is known (PR #97 review, finding 3). Per named party: `item` of its passed quote, and `note`, which is empty unless the owner added a note in `config/party_notes.json` (one today: LMT 2024 "Taiwan", D52). At the top: `checked_by`, the plain words a page shows about who made each check. The sector comes from `config/sectors.json`. The file is written without indent, to keep it small (PR #96 review, finding 6).

The export stops when (PR #96 review, findings 1, 2, 7 and 9):
- the run is a dry run, did not finish or stopped at an error, or its own `filings_done`, `quotes_total` or `quotes_passed` differ from the rows
- a theme has no row in `docs/checks/theme-check.jsonl`, or its row holds another run or another title
- a named party whose quote passed has no row in `docs/checks/party-check.jsonl`, or its row holds another run or another role. A party is shown only when its quote passed and that row says `right`
- a figure note matches no ratio
- a party note matches no shown party
- a theme or a party note holds a banned judging phrase (contracts/pages.md)

`tests/test_db_snapshot.py` runs `gather()` on tables in a throwaway schema and checks that it reads each quote's `check_passed` and the run's own counts, and only the run's own rows. `tests/test_snapshot.py` checks that `assemble()` marks a quote as checked only when `check_passed` is true, and compares the committed file with the D51 counts and with both check files.
