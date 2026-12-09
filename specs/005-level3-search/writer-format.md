# Format of the M6 hidden set (for the writer session)

This file and `writer-brief.md` are all the writer session reads from `specs/`. It gives the record of each question, the rules for its path, and the exact shape of each key. It holds no example question.

## The file

`eval/sealed_m6/questions_m6.jsonl`: 48 lines, one JSON object per line.

## Fiscal years

A filing's fiscal year is the year of its `report_date` in `data/filing_list.json`, the end of the period the 10-K covers. Each company holds exactly two filings. Use only the years the filings hold.

## Kinds and paths

`kind` equals `expected_path` for all 48. Each question belongs on exactly one path:
- **`many`:** no single company (all 20, or a named group of two or more), and at most one year. With no year named, each company's newest filing is meant. With one year, the filing of that year of each company that holds it.
- **`two_years`:** exactly one company and two fiscal years it holds, or exactly one company and no year named, which means its two filings.
- **`many_two_years`:** no single company, two fiscal years (named, or each company's two filings when none is named), and one relation: `both`, `older_only`, `newer_only` or `either`.
- **`level2`:** everything else. This covers one company in one named year, a figure, one passage, a ratio, a change in a number, and many-company questions over three or more years, about how many years, or about a change in an amount.
- A question that names a fiscal year that no filing of its companies holds is refused (path `outside`). Do not write one. For `many_two_years`, at least one company in scope holds each named year.

## Fields

| Field | Type | Rule |
|---|---|---|
| `id` | text | `M6-M-01` to `M6-M-12` (`many`), `M6-T-01` to `M6-T-12` (`two_years`), `M6-B-01` to `M6-B-12` (`many_two_years`), `M6-L-01` to `M6-L-12` (`level2`) |
| `question` | text | natural wording, 3 to 500 characters, in your own words |
| `kind` | text | `many`, `two_years`, `many_two_years` or `level2` |
| `expected_path` | text | the same as `kind` |
| `expected_tickers` | list of text | the companies the question names, as keys of `config/companies.json`. Empty when it means all 20 |
| `expected_fiscal_years` | list of whole numbers | the fiscal years the question names, oldest first. Empty when none is named |
| `expected_relation` | text or empty | for `many_two_years` only: `both`, `older_only`, `newer_only` or `either` |
| `needs_meaning` | true or false | true when no single word or short phrase finds the answer, so a reader must understand the passage |
| `yes_rule` | text or empty | for every question with `needs_meaning` true: one sentence that says when a filing counts as yes. Judges settle keys against it, and the owner reads it when checking keys |
| `answer_kind` | text | `number`, `change`, `text`, `choice`, `terms` or `set` (shapes below) |
| `answer` | see below | the key |
| `alternatives` | list of numbers | other values the filing also supports, for `number` and `change` only. Otherwise empty |
| `options` | list of text | for `choice` only (below). Otherwise empty |
| `tolerance_abs` | number or null | for a rounded ratio only: the largest accepted difference. Otherwise null |
| `mention_pattern` | text | for a `choice` key built from one pattern: the pattern, matched without case. Otherwise empty |
| `evidence` | list | the passages that hold the answer. Each item has `accession`, `ticker`, `phrase` (copied exactly from the chunk text), and `item` when known. For `set` keys built from one pattern, every item also has the same `pattern` and `nocase` (true or false) |
| `not_compared` | list | for `many_two_years` only: one item per company that holds only one of the two years, or neither, as `{"ticker": ..., "holds": [year]}` with an empty list for neither |
| `key_check` | text | how the key was settled: `writer and both teams agree`, or `settled by the judges` |
| `needs_review` | true | checked by AI agents |

## Answer shapes by `answer_kind`

- **`number`:** a plain number in the unit the question asks for, with no thousands separators. A count of people is a whole number. A ratio is a decimal, with `tolerance_abs` set.
- **`change`:** an object `{"change": <new minus old>, "from": <old>, "to": <new>}`. The scorer reads `change`, with its sign.
- **`text`:** the exact name as the filing prints it, for example a firm's full legal name.
- **`choice`:** one of `options`. For one company over two years, `options` is `both`, `only fiscal <older year>`, `only fiscal <newer year>` and `neither`, with the real years, and `answer` is one of them. For a yes-or-no question, `options` is `yes` and `no`.
- **`terms`:** a list of accepted word stems. An answer counts when it holds one of them and the stem does not come right after a negation.
- **`set`:** a list of tickers, the exact set of companies in scope that fit. For `many_two_years`, the companies that hold both years and fit the relation. The others go in `not_compared`.

For questions with `needs_meaning` true, leave `pattern`, `nocase` and `mention_pattern` out, and write the `yes_rule`.
