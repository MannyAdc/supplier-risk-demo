# Price check: Level 3 search and the many-companies two-year path (M6)

**Read on 2 Dec 2026.** No new AWS resource: the term search runs in the existing Postgres, and the router and the judge use the answer model, which the server's role already allows. So there is no template change, no stack update and nothing new to price.

## The one price that matters

| Model | Region, tier | Input | Output | Source |
|---|---|---|---|---|
| DeepSeek V3.2 (`deepseek.v3.2`) | Asia Pacific (Sydney), Standard, on demand | USD 0.6386 per 1M tokens | USD 1.9055 per 1M tokens | https://aws.amazon.com/bedrock/pricing/, DeepSeek, "Region: Asia Pacific (Sydney)" [read, 2 Dec 2026, by a fetch agent: the row "DeepSeek v3.2 / $ 0.6386 / $ 1.9055"] |

This matches `config/prices.json` and the M5 price check (1 Dec 2026), so no price file change is needed. The page shows no effective date for DeepSeek.

## Basis: the M5 answer run with the AI router [tested]

From `eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl`:

| Path | Questions | Mean cost | Highest | Mean calls | Median time |
|---|---|---|---|---|---|
| many companies | 18 | USD 0.0407 | USD 0.0661 | 20.9 | 29.0 s |
| one company, two years | 16 | USD 0.0069 | USD 0.0096 | 4.2 | 6.0 s |
| Level 2 | 14 | USD 0.0034 | USD 0.0041 | 2.0 | 3.3 s |

## Estimates per question in M6 [inference]

- **Term chunks.** Up to 4 more chunks per judge call, about 2,000 input tokens, about USD 0.0013 a call.
- **Many companies:** about 20 judge calls, so about USD 0.04 + 0.026, or about USD 0.07 a question.
- **Many companies over two years:** 34 filings for fiscal 2024 and 2025 (14 companies hold both, and 6 hold only 2025, `data/filing_list.json`), 26 filings for fiscal 2025 and 2026, and 40 filings for "their last two" reports. About USD 0.10 to 0.15 a question, at most about USD 0.20. That is under the USD 0.25 cap.
- **One company, two years:** about USD 0.01.
- **Level 2:** unchanged, about USD 0.0034.
- **The router's terms:** about 30 more output tokens, under USD 0.0001.

## Estimates per paid step

| Step | Basis | Estimate |
|---|---|---|
| Development run (T9) | a few questions per kind | about USD 0.3 to 0.5 |
| M6 Level 3 on the new 48 (12 per kind) | 12 × 0.07 + 12 × 0.12 + 12 × 0.01 + 12 × 0.0034 | about USD 2.4 |
| M5 Level 3 on the new 48 | 12 × 0.041 (many) + the rest on the cheaper paths | about USD 0.7 |
| Level 2 on the new 48 | about USD 0.003 a question (M5, D70) | about USD 0.15 |
| M6 on the M5 set (harm check) | 18 × 0.07 + 16 × 0.01 + 14 × 0.0034 | about USD 1.5 |
| Paid answers on the 50 old questions (decision 5, the owner's choice) | M2's Level 3 run cost USD 0.50, plus the term chunks | about USD 0.7 |
| Grader | about 30 free-text answers, as in M5. The 50 old questions keep M2's scoring rules, with no model (D66), so they add no grader calls | about USD 0.01 |
| Reruns of disputed questions (optional) | as in M5 | about USD 0.2 to 0.4 |
| **All** | | **about USD 6 to 6.4** |

Each paid step runs only after a dry run and the owner's yes (AGENTS.md rule 6). A dry run counts the real tokens, so these figures are replaced before each run.

## For a visitor on the live demo

A question on the new path can cost up to about USD 0.20, so about 5 such questions fit in one USD 1 switch-on. The per-question cap of USD 0.25 and the monthly USD 3 limit are unchanged (decision 3 in `plan.md`).
