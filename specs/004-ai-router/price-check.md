# Price check: An AI router for Level 3 (M5)

**Read on 1 Dec 2026.** No new AWS resource: the router uses the answer model, which the server's role already allows, so there is no template change, no stack update and nothing new to price.

## The one price that matters

| Model | Region, tier | Input | Output | Source |
|---|---|---|---|---|
| DeepSeek V3.2 (`deepseek.v3.2`) | Asia Pacific (Sydney), Standard, on demand | USD 0.6386 per 1M tokens | USD 1.9055 per 1M tokens | https://aws.amazon.com/bedrock/pricing/, DeepSeek, "Region: Asia Pacific (Sydney)" [read, 1 Dec 2026, by a fetch agent: the row "DeepSeek v3.2 $ 0.6386 $ 1.9055"] |

This matches `config/prices.json` (read 25 Nov 2026), so no price file change is needed. The page shows no effective date. The agent matched the row "DeepSeek v3.2" to the model id, which the page does not print.

## Estimates per paid step [inference]

Token counts are guesses until the dry run counts them. Each paid step runs only after a dry run and the owner's yes (AGENTS.md rule 6).

| Step | Basis | Estimate |
|---|---|---|
| One router call | the prompt holds the task, three examples, the 20 companies with their other names (`config/companies.json` is 1,212 characters [tested: file length], about 300 tokens [inference]) and the years held. So about 1,000 input and 40 output tokens: 1,000 × 0.6386 + 40 × 1.9055 per million | about USD 0.0007 |
| AI router routing on the 48 sealed questions | 48 calls | about USD 0.03 |
| AI router routing on the 50 old test questions | 50 calls | about USD 0.04 |
| Development smoke run (a few questions per kind) | M2's per-question costs | about USD 0.1 |
| Level 3 answers with the AI router on the 48 | M2 test run: about USD 0.053 per "which companies" question (USD 0.32 for 6), about USD 0.004 for the others (USD 0.18 for 44). 16 × 0.053 + 32 × about 0.004 to 0.01, plus the router calls | about USD 1.1 |
| Level 3 answers with the keyword router on the 48 | at most the same. Less if fewer questions reach the per-filing path | about USD 0.2 to 1.1 |
| Level 2 answers on the 48 (added by the owner on 1 Dec 2026) | M2 test run: USD 0.1509 for 50 Level 2 questions (D32), about USD 0.003 each | about USD 0.15 |
| Question vectors for the 48 (S7b) | Titan embeddings: 4,764 tokens for 50 questions cost about USD 0.0001 in M2 (D32) | about USD 0.0001 |
| Reruns of disputed questions (S9, optional, with the owner's yes) | a few questions run again, as the audit suggested | about USD 0.2 to 0.4 |
| Choice grader: the check set and up to 54 free-text answers (D66) | about 110 calls at most, each about 400 input and 40 output tokens | about USD 0.04 |
| **All paid runs** | the sum of the rows above, without the first | **about USD 1.9 to 3.0**. The top of the range touches the USD 3 in spec SC-006. Spending so far is checked before each paid run, and the optional reruns are left out if the total would pass USD 3 without the owner's yes |

The dry run of an answer run makes no model call, so with the AI router it gives a range from every question on the Level 2 path to every question on the many-companies path (research R5). The routing score shows the real paths first.

## For a visitor

Each Level 3 question adds one router call, about USD 0.0007, inside the existing limits: USD 0.25 per question, USD 1 per switch-on and USD 3 per month.
