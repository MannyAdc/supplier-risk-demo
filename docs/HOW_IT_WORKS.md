# How it works

The pipeline, the quote check, the data and the models. Moved from the README on 30 Nov 2026 (M4 task 9). Decisions and sources: `docs/DECISIONS.md`.

## The question tool

1. **Download.** `scripts/list_filings.py` reads each company's filing list from the SEC's submissions API (`data.sec.gov`), and `scripts/download_filings.py` fetches the 10-K documents from the EDGAR archive, with a declared User-Agent, at no more than 5 requests per second (the SEC limit is 10). `scripts/download_xbrl.py` reads the XBRL figures from the `companyfacts` API on the same site. These scripts were run by hand on 24 and 25 Nov 2026, and nothing runs them again by itself.
2. **Parse.** `src/procrisk/htmltext.py` turns the inline XBRL HTML into text, one paragraph or table row per line. `src/procrisk/items.py` splits it into 10-K Items. Three layouts occur: normal Item headings, filings that print MD&A and the statements in a separate section (Chevron, Exxon, JPMorgan) or put the statements under Item 15 (Ford, Nvidia), and Intel's cross-reference index, where Items are found through printed page numbers.
3. **Chunk.** About 2,000 characters per chunk, never across an Item. Each chunk keeps its company, fiscal year, Item and character span in the filing.
4. **Store.** One Postgres with pgvector, in Docker Compose. Chunks, vectors, a full-text index and XBRL facts live in the same database, so one query can combine filters, keywords and vectors.
5. **Retrieve.**
   - Level 0 (no search): no retrieval (the model answers on its own, as a baseline).
   - Level 1 (search by meaning): vector search only.
   - Level 2 (hybrid search): company and year filters read from the question, then vector search and keyword search fused by reciprocal rank fusion. A question about exactly one company gets up to 24,000 characters of text, as the final test of the search chose. Any other question gets the best 8 passages.
   - Level 3 (an AI model picks a search path): an AI router (one DeepSeek V3.2 call, `src/procrisk/agent/ai_router.py`) reads the question and picks the many-companies path, the two-year path or the Level 2 path, with the companies and fiscal years it names. Code checks them against the filings and falls back to the Level 2 path when the choice does not fit. On the first two paths it searches each filing separately, a model call judges each filing with a quote, and code builds the answer (LangGraph). There is no path for many companies across two years. The old rules-only router stays as the measured baseline: set `LEVEL3_ROUTER=keyword` to use it (M5, D70, D71).
   - Level 4 (an AI model picks a search path and search words): like Level 3, but the AI router also names search words. Each filing gets the hybrid search and an exact search for those words, and there is a path for many companies across two years (D74). Since 7 Dec 2026, the model that judges each filing is told that it sees one filing only, and its quotes get M7's quote check (the M7 judge, D128), which reaches the live demo at the owner's next release.
6. **Answer.** The model gets the retrieved chunks and must reply in JSON with exact quotes and the chunk each quote came from.
7. **Check quotes.** `src/procrisk/quotecheck.py` looks for each quote in the filing text.

## Why the search has no re-ranking

With re-ranking, a second AI model reads the passages the search found and puts the most useful ones first. It is a common way to improve a search, so it was tested on 4 Dec 2026, and left out. The test used the multi-size search, which is not live. It cuts each report into passages of three sizes ([the search test](EVALUATION.md#search-test-4-dec-2026)).

**Re-ranking does sort the passages better.** With half of the text that the search with 8 passages sends, the needed text reached the answer model for 118 of 131 tuning questions, against 110 without re-ranking.

**But the same money, spent on more text, does about as well.** In the table, "the same text" is the amount that the search with 8 passages sends. One re-ranking call costs about USD 0.0015. The answer model can read about two thirds more text for that price [tested, with prices from the AWS price list]:

| Version | Needed text found, of 131 | Cost of text and re-ranking per question |
|---|---|---|
| Multi-size search, half the text | 110 | USD 0.0011 |
| Multi-size search, the same text | 120 | USD 0.0023 |
| Multi-size search, 16% more text | 124 | USD 0.0026 |
| Multi-size search with re-ranking, half the text | 118 | USD 0.0026 |
| Multi-size search, 66% more text | 126 | USD 0.0038 |
| Multi-size search with re-ranking, the same text | 125 | USD 0.0038 |

On the 88 questions not used for tuning, the same comparison gave 79 with more text against 78 with re-ranking, and with smaller budgets 77 against 78 and 75 against 73. So the two are about equal. More text also needs no second model, no change to the server's permissions, and no extra model call to wait for.

**What the test cannot show.**

- It counts whether the needed text was sent, not whether the answer was right. More text could also distract the answer model. A paid test showed no sign of that: with 66% more text, the AI answered 3 more of 122 tuning questions right and lost none (D104).
- The table uses the tuning questions, which the settings of the multi-size search were chosen on.
- With the same text as the search with 8 passages, re-ranking won 2 of the 88 other questions and lost 0. That test was weak: only 4 could be won.
- One model was tried, gpt-oss-120b, with two versions of one prompt. AWS lists no model made for re-ranking in Sydney (read 3 Dec 2026).

**Test it again** if the answers get worse with more text, if the answer model gets much more expensive, or if a cheap model made for re-ranking comes to Sydney.

The rules, the runs and the raw replies: `specs/007-search-tuning/rerank.md` and `eval/results/m8_rerank_2026-12-04/`.

## The company profiles

1. **Ratios.** `src/procrisk/standing.py` and `scripts/build_ratios.py` compute five supplier-standing ratios from the GOV.UK guidance (acid ratio, operating margin, net debt to EBITDA, interest cover, free cash flow to net debt) from each company's XBRL facts. No model. A missing input shows "not reported", never an estimate.
2. **Risk changes.** `src/procrisk/riskheadings.py` and `scripts/build_risk_changes.py` compare the Item 1A risk headings of the two filings. No model.
3. **Risk themes and named parties.** `src/procrisk/profiles.py` and `scripts/build_profiles.py` ask DeepSeek V3.2 once per filing, offline, for 3 to 8 themes with quotes, and for the suppliers and customers the filing names. One paid run, after a free dry run and the owner's yes (D51).
4. **Checks.** The quote check runs on every quote. Claude, a different AI model from the one that wrote the themes, read every theme and every supplier or customer role whose quote passed (65 of 69) against the filing (D50, D51, D52).
5. **Snapshot and pages.** `scripts/build_snapshot.py` writes `src/procrisk/static/profiles.json`. The pages read that file in the browser, so opening a page makes no model call (D53).

## What the quote check proves, and what it does not

It proves that the quoted words exist in the filing (exactly, or after typographic clean-up such as curly quotes and table spacing). A quote that cuts a number or a word in half does not pass. Two weaker matches also pass: a quote with "..." whose parts are found in order, and, only on Level 4's per-filing paths with its default judge, a sentence that a page header splits in two (D92). Level 4's Level 2 path, and an evaluation run of Level 4 with `LEVEL4_JUDGE=m6`, use the plain check. On the question page each quote shows one of seven results: "found exactly in the filing", "found in the filing after spacing, quote marks and hyphens are made uniform", "found in parts (the quote uses ...), a weaker match", "found with a page header in the middle of the quote, a weaker match", "not found in the filing", "too short to check", or "not checked" (only the first 10 quotes are checked, at Levels 0 to 2 and on the Level 2 path of Levels 3 and 4).

It does **not** prove that the quote supports the answer. A model can quote a real sentence and still draw the wrong conclusion. Judging support needs a person or a separate judge.

## Data

- 40 10-K filings from SEC EDGAR: AAPL, MSFT, NVDA, AMD, INTC, AMZN, GOOGL, TSLA, WMT, COST, PG, JNJ, PFE, JPM, XOM, CVX, BA, LMT, CAT, F. Fiscal years differ by company (see `docs/DECISIONS.md`, D7).
- XBRL facts from the SEC `companyfacts` API, used as the answer key for numeric questions and as the input of the ratios.
- Public data only. Nothing in this repository is personal data.

## Models (Amazon Bedrock)

Each model is a named setting in `.env` or `config/rerank_models.json`, never written into the code. All run in the Sydney region except Nova 2 Lite, which runs on a global profile (D1).

| Setting | Model | Use |
|---|---|---|
| `ANSWER_MODEL` | `deepseek.v3.2` | answers and the profile run |
| `SECOND_MODEL` | `global.amazon.nova-2-lite-v1:0` | second model for comparison |
| `EMBED_MODEL` | `amazon.titan-embed-text-v2:0` | embeddings |
| `config/rerank_models.json` | `openai.gpt-oss-120b-1:0`, `qwen.qwen3-235b-a22b-2507-v1:0` | the two AI graders of the explanations in the 4 Dec and 5 Dec tests, a mark counting only when both agree (D107), and gpt-oss-120b for the re-ranking test |

Prices read on the AWS Bedrock pricing page: DeepSeek V3.2 in Sydney USD 0.6386 per million input tokens and USD 1.9055 per million output tokens (25 Nov 2026). Titan Text Embeddings V2 in Sydney USD 0.026004 per million input tokens (24 Nov 2026).
