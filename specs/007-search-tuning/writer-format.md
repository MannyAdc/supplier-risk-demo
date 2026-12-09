# Format of the new M8 questions (for the writer session)

This file and `writer-brief.md` are all the writer session reads from `specs/`. It holds no example question.

## The files

- **The hidden questions:** `eval/sealed_m8/questions_m8.jsonl`, 52 lines: `M8-C-01` to `M8-C-40` and `M8-N-01` to `M8-N-12`.
- **The open questions:** `eval/questions_m8_tune.jsonl`, 20 lines: `M8-T-01` to `M8-T-20`.

One JSON object per line.

| Group | Companies | `terms` | `number` | `explain` |
|---|---|---|---|---|
| C | AMD, CAT, COST, GOOGL, INTC, XOM (6 or 7 questions each) | 14 | 13 | 13 |
| N | DIS, BMY, AXP, LRCX (3 questions each) | 4 | 4 | 4 |
| T | the other 14 of the 20 companies (1 or 2 questions each) | 7 | 6 | 7 |

## Fields

| Field | Rule |
|---|---|
| `id` | as above |
| `question` | natural wording, names one company, and asks about one filing. It names the fiscal year (any other year it names is at most two years earlier), or it says the latest report and the key is the newest filing. It is not the same question as one of another group with the company changed |
| `ticker` | the company, as a ticker |
| `fiscal_year` | the year of the filing that holds the answer: the year of its `report_date` |
| `answer_kind` | `terms`, `number` or `explain` |
| `answer` | see below |
| `alternatives` | other numbers the filing also supports, in the same unit, for `number` only. Otherwise an empty list |
| `needs` | the passages, see below |
| `key_check` | how the key was settled: `writer and both teams agree`, or `settled by the judges` |

## Answers

- **`terms`, a single fact:** a list of every accepted wording of the answer, each short and distinctive, at least 3 characters, and never a word of the question. An answer that holds one of them is right.
- **`number`:** a plain number with no separators. **The unit rule:** when the question names its unit in one of these exact forms, the key is in that unit ("millions of dollars", "billions of dollars", "millions of US dollars", "billions of US dollars", "millions of U.S. dollars", "billions of U.S. dollars", "in millions", "in billions", "USD millions", "USD billions"). Otherwise the key is in full units. Use no other unit wording. About half of the number questions name their unit.
- **`explain`:** a question that needs understanding, such as why something changed, how something works, or what the main risks of something are. The key is a list of 2 to 4 facts a good answer must state, each one short sentence in your own words.

## Passages

`needs` is a list of facts, and each fact is a list of places: `[{"accession": ..., "phrase": ...}, ...]`. A `terms` or `number` question has exactly one fact. An `explain` question has one for each fact of its answer, in the same order.

- **Every place** that gives the fact, in both filings of the company. A newer report repeats many figures of the year before, and a search that finds one there is right. At least one place is in the question's own filing.
- **A `phrase` is one sentence or one table row**, copied exactly from the filing text: a sentence of 25 to 300 characters, or a table row with its label and figures, and the bars between them. A reader who saw only that sentence or row would have the fact.
- A phrase is in its filing at most 3 times. A heading or a company name is not a phrase.
