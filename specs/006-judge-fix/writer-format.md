# Format of the M7 hidden set (for the writer session)

This file and `writer-brief.md` are all the writer session reads from `specs/`. It gives the record of each question, the rules for its path, and the exact shape of each key. It holds no example question.

## The file

`eval/sealed_m7/questions_m7.jsonl`: 24 lines, one JSON object per line.

## Fiscal years

A filing's fiscal year is the year of its `report_date` in `data/filing_list.json`, the end of the period the 10-K covers. Each company holds exactly two filings. Use only the years the filings hold.

## Kinds and paths

`kind` equals `expected_path` for all 24. Each question belongs on exactly one path:
- **`many_two_years`:** no single company (all 20, or a named group of two or more), two fiscal years (named, or each company's two filings when none is named), and one relation: `both`, `older_only`, `newer_only` or `either`.
- **`many`:** no single company, and at most one year. With no year named, each company's newest filing is meant. With one year, the filing of that year of each company that holds it.
- **`level2`:** one company in one named fiscal year and a figure: an amount, a count, or a change in an amount. A figure question names one fiscal year only. A change is the change in that year from the year before, so the question does not name two years, which would send it to another path [inference].
- A question that names a fiscal year that no filing of its companies holds is refused (path `outside`). Do not write one. For `many_two_years`, at least one company in scope holds each named year.

## Fields

| Field | Type | Rule |
|---|---|---|
| `id` | text | `M7-B-01` to `M7-B-12` (`many_two_years`), `M7-M-01` to `M7-M-08` (`many`), `M7-L-01` to `M7-L-04` (`level2`) |
| `question` | text | natural wording, 3 to 500 characters, in your own words |
| `kind` | text | `many_two_years`, `many` or `level2` |
| `expected_path` | text | the same as `kind` |
| `expected_tickers` | list of text | the companies the question names, as keys of `config/companies.json`. Empty when it means all 20 |
| `expected_fiscal_years` | list of whole numbers | the fiscal years the question names, oldest first. Empty when none is named |
| `expected_relation` | text or empty | for `many_two_years` only: `both`, `older_only`, `newer_only` or `either` |
| `needs_meaning` | true or false | true when no single word or short phrase finds the answer, so a reader must understand the passage |
| `yes_rule` | text | for every question with `needs_meaning` true: one sentence that says when a filing counts as yes. Otherwise empty |
| `answer_kind` | text | `set` for `many` and `many_two_years`, `number` or `change` for `level2` |
| `answer` | see below | the key |
| `alternatives` | list of numbers | other values the filing also supports, for `number` and `change` only, in the same unit as the key, and never together with `tolerance_abs`. Otherwise empty |
| `options` | list of text | empty (no choice questions in this set) |
| `tolerance_abs` | number or null | for a rounded ratio only: the largest accepted difference. Otherwise null |
| `evidence` | list | the passages that hold the answer. Each item has `accession`, `ticker`, `phrase` (copied exactly from the chunk text), and `item` when known. For `set` keys built from one pattern, every item also has the same `pattern` and `nocase` (true or false). A `set` key that is empty (no company fits) has no evidence |
| `not_compared` | list | for `many_two_years` only: one item per company that holds only one of the two years, or neither, as `{"ticker": ..., "holds": [year]}` with an empty list for neither |
| `key_check` | text | how the key was settled: `writer and both teams agree`, or `settled by the judges` |
| `needs_review` | true | checked by AI agents |

## Answer shapes by `answer_kind`

- **`set`:** a list of tickers, the exact set of companies in scope that fit. For `many_two_years`, the companies that hold both years and fit the relation. The others go in `not_compared`.
- **`number`:** a plain number (not text) with no thousands separators. **The unit rule:** when the question names its unit in one of these exact forms, the key is in the unit the question names, so 9226 for 9,226 million:
  - "millions of dollars", "billions of dollars"
  - "millions of US dollars", "billions of US dollars", "millions of U.S. dollars", "billions of U.S. dollars"
  - "in millions", "in billions"
  - "USD millions", "USD billions"

  Otherwise the key is in full units, so 9226000000. These are the forms the scorer reads (`score_answers.unit_scale`). Do not write a unit in any other form (for example "in million dollars", "thousands" or "trillions"), because the scorer would not read it. A count of people is a whole number.
- **`change`:** an object `{"change": <new minus old>, "from": <old>, "to": <new>}`, all numbers, in the unit the question names or in full units, by the same rule. The scorer reads `change`, with its sign.

`scripts/check_m7_set.py` applies the rule as the scorer reads it. It refuses a key of 1e7 or more under a question with one of these forms, a figure question that says thousand, million, billion or trillion in another form, and a set without exactly two figure questions in one of these forms. It also runs the scorer on a made-up right reply for every key, so a key the scorer cannot read fails before the seal.

For questions with `needs_meaning` true, leave `pattern` and `nocase` out, and write the `yes_rule`.
