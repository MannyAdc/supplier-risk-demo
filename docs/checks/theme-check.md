# Theme check of the paid profile run (29 Nov 2026)

The risk themes come from DeepSeek V3.2 on Amazon Bedrock (run 20261129_214524, D51). This page records how they were checked (SC-004, changed by the owner's choice, D50). Every verdict and reason is kept in `theme-check.jsonl`, one line per theme.

## How

- **Who:** 8 separate Claude checkers, started by the building agent at the same time. Claude is a different model family from DeepSeek, so this is not a model checking itself.
- **What each saw:** for 2 or 3 companies, one packet per filing. A packet held the filing's risk headings and, per theme, its title, summary and quotes, each with its quote-check result. For each quote that passed, it also held 800 characters of filing text on each side. A checker could also read the filing itself from the HTML on the laptop. The packets were made by the building agent from the database.
- **The question per theme:** fair (the title and summary say what the filing says, and the passed quotes support it), not fair (it misstates, adds facts, exaggerates or judges the company), or unsure (it cannot be told, or no quote of the theme passed the check). The checkers were told to flag when in doubt.
- **The owner's review:** every flagged theme, and all 16 themes of one company the owner picked (Boeing). The owner's judgement counts over the checker's.

## Result [tested: the 303 lines of `theme-check.jsonl`, counted by script, and grouped by each line's `checker` field for the table]

**295 of 303 themes fair (97.4%).** 6 not fair, 2 unsure. The SC-004 target is 80%, so it is met.

| Checker | Companies | Themes | Fair | Not fair | Unsure |
|---|---|---|---|---|---|
| 1 | AAPL, AMD, AMZN | 48 | 48 | 0 | 0 |
| 2 | BA, CAT, COST | 46 | 44 | 2 | 0 |
| 3 | CVX, F | 29 | 29 | 0 | 0 |
| 4 | GOOGL, INTC | 30 | 27 | 3 | 0 |
| 5 | JNJ, JPM | 28 | 27 | 1 | 0 |
| 6 | LMT, MSFT, NVDA | 46 | 46 | 0 | 0 |
| 7 | PFE, PG | 32 | 30 | 0 | 2 |
| 8 | TSLA, WMT, XOM | 44 | 44 | 0 | 0 |
| | **All** | **303** | **295** | **6** | **2** |

The owner agreed with the checker on all 8 flagged themes and judged all 16 Boeing themes fair ("All as checker says", 29 Nov 2026) [the owner's words in chat, 29 Nov 2026]. The results file holds the checkers' verdicts only.

## The 8 flagged themes

| Theme | Verdict | Reason (the checker's words, split into short sentences, punctuation adjusted. The exact text is in `theme-check.jsonl`) |
|---|---|---|
| COST-2025-3, "Membership and brand reliance" | not fair | Minor overstatement: summary says Kirkland Signature carries higher margins, filing hedges: "generally carry higher margins than national brand products". |
| COST-2026-5, "Supply chain and supplier dependencies" | not fair | Minor added claim: "Global sourcing adds complexity" is not stated. The filing only says it buys from "numerous domestic and foreign suppliers". |
| GOOGL-2025-1, "Advertising revenue concentration and market risks" | not fair | Summary says technologies that "block or personalize ads". The filing says technologies that block ads or affect "our ability to personalize ads". |
| INTC-2024-7, "Concentration of revenue among a few large customers" | not fair | Summary says the concentrated large customers include hyperscalers. The filing gives the top-three share but only says hyperscalers gained purchasing power in data center. |
| INTC-2025-4, "Geopolitical and supply chain vulnerabilities" | not fair | Summary says Intel relies on "suppliers in Taiwan and Israel". In Israel the filing describes Intel's own fab and development centers, not suppliers. |
| JNJ-2025-6, "International operational and geopolitical risks" | not fair | Summary states as fact that these conflicts "impact supply chains and demand". The filing says conflict "may result in" those and names no specific impact. |
| PFE-2024-6, "Manufacturing, Supply Chain, and Quality Risks" | unsure | None of the three quotes passed the check, so support is unconfirmed. On manual read, the quoted supply chain and cGMP text does appear in the filing. |
| PFE-2024-7, "Legal, Regulatory, and Intellectual Property Challenges" | unsure | None of the three quotes passed the check, so support is unconfirmed. On manual read, the legal proceedings and patent challenge text does appear in the filing. |

The pages show each flagged theme with this reason next to it, so a reader sees the check (plan task 6).

## What the checkers noticed about the quote check

848 of 948 quotes passed the existing quote check. Several checkers found that many failed quotes are filing text with a small change: a capital letter at the start of a quote that begins mid-sentence ("We" for "we"), a dropped lead-in such as "In addition,", a page break inside the sentence, or a changed final punctuation mark. Measured ignoring case, only about 9 of the 96 failed theme quotes are mostly the model's own wording. research R3 gives the counts. The pages show only passed quotes as checked.

## Limits

- An AI checker can be lenient, and its agreement is not proof that a theme is right. Four of the eight checkers flagged nothing.
- The building agent wrote the packets and the checkers' instructions, and copied the results here. The verdicts are kept word for word in `theme-check.jsonl`.
- The owner read the flagged themes and one company in full, not all 303.
