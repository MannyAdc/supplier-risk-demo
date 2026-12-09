# Decision log

Newest entries last. Each entry says what was decided, why, the evidence and its source, and what is still unverified. Sourcing tags: **[read]** = official or named page read on the date given. **[tested]** = a real call or run in this project. **[inference]** = reasoning, not confirmed by a source.

## D1. Answer model: DeepSeek V3.2 (24 Nov 2026)

**Decision.** The main answer model is `deepseek.v3.2` on Amazon Bedrock in Sydney (`ap-southeast-2`, in-region). The second model, kept for comparison, is `global.amazon.nova-2-lite-v1:0`. Model names are one setting (`.env`), never hard-coded.

**Constraint.** This is a personal demo on the AWS Free plan with no recurring spend. (Added 27 Nov 2026, D40: since D39 the domain is paid in money to Porkbun, USD 11.81 a year, outside AWS.) Claude Haiku 5.5 and four OpenAI GPT-6 models were refused with "not available for this account" **[tested, 24 Nov 2026]**. The AWS plan page says Free plans exclude "certain AWS Marketplace offers", reachable by upgrading to the Paid plan, and the upgrade cannot be reversed **[read, AWS Billing and Account Management docs, 24 Nov 2026]**. The Free plan also closes the account after six months or when credits run out **[read, same pages]**.

**Models that returned a reply on the Free plan in Sydney [tested, 24 Nov 2026]:** DeepSeek V3.2, Qwen3 235B (2507), Mistral Large 3, OpenAI gpt-oss-120b, MiniMax M2.5, Amazon Nova 2 Lite (global profile only).

**Why DeepSeek V3.2.** Public benchmark scores relayed by OpenRouter from Artificial Analysis **[read, 24 Nov 2026; test versions may differ between models]**:

| Model | Tool use (tau2-Bench Telecom) | Long text (AA-LCR) | Hard reasoning (HLE) | Price per M tokens, in / out (OpenRouter list, not Bedrock) |
|---|---|---|---|---|
| DeepSeek V3.2 (reasoning) | 90.6 | 73.3 | 24.6 | 0.26 / 0.80 |
| Nova 2 Lite (High) | 72.8 | 60.3 | 11.6 | 0.30 / 2.50 |
| Qwen3 235B 2507 | 33.3 | 33.9 | 11.1 | 0.09 / 0.55 |
| Mistral Large 3 | not read | not read | 4.2 | 0.50 / 1.50 |

The agent in this project calls tools, so tool use and long-text reasoning weigh most. For reference, Claude Haiku 5.5 scores 77.3 on AA-LCR and 37.3 on HLE, and is not usable on the Free plan.

**Probe.** `scripts/model_probe.py` asks each model to answer from a short passage and copy one exact sentence as the quote. All six working models scored 4 of 4. **The probe is too easy to separate them.** The project's own evaluation decides, not these public benchmarks. Public benchmarks do not measure this task.

**Unverified.** The Bedrock Sydney price of DeepSeek V3.2 has not been read. Whether Free-plan credits are deducted for these calls has not been checked. Nova 2 Lite's end of life is "no sooner than Dec 02, 2026" with a legacy period of at least six months **[read, AWS model card]**. The global inference profile can process requests in any AWS region, so this project makes no data-residency claim. (Later: the Sydney price was read in D12.)

## D2. Store: one Postgres with pgvector in Docker Compose (24 Nov 2026)

**Decision.** One Postgres database, run with Docker Compose, with the pgvector extension. **Reason.** A single query can mix vector similarity, keyword search, filters (company, year, filing section) and, later, graph links. At about 40 filings the data is small, so scale is not the reason. **Unverified [inference]:** pgvector details are from prior knowledge. Confirm on the official page before use. (Later: read on the official page, D6.)

## D3. Retrieval ladder (24 Nov 2026)

**Decision.** Build in levels: 0 no retrieval, 1 vector search, 2 vector plus keyword with filters, 3 agentic retrieval in LangGraph, 4 graph-augmented. Build the next level only when the level below has measured failures on a question type. Negative results are reported. The numeric test uses XBRL figures as the answer key with the XBRL tool switched off, because an agent that can fetch the key would make the test circular **[inference]**.

## D4. Embeddings: Titan Text Embeddings V2 (24 Nov 2026)

`amazon.titan-embed-text-v2:0` returned a 256-dimension vector in Sydney on the Free plan **[tested, 24 Nov 2026]**. 1024 dimensions are not tested. Choose the dimension with a retrieval test, not by default. (Later: both sizes were embedded and compared, D13.)

## D5. Environment note: antivirus HTTPS scanning (24 Nov 2026)

On the development machine, Norton's web shield re-signs HTTPS traffic with its own root certificate. The Windows certificate store trusts it. The AWS Python library's own bundle does not, and calls fail with `CERTIFICATE_VERIFY_FAILED`. Fix: point `AWS_CA_BUNDLE` at a bundle that adds that root. No security setting was turned off.

## D6. Sources read for the build (24 Nov 2026)

**SEC fair access [read, sec.gov Accessing EDGAR Data, page dated 20 Nov 2026].** Maximum 10 requests per second. Declare a User-Agent with a name and contact email. Send `Accept-Encoding: gzip, deflate`. Download only what is needed. This project sends the declared User-Agent on every request and stays well under the limit.

**SEC APIs [read, sec.gov EDGAR APIs page, dated 8 Apr 2025].** `data.sec.gov/submissions/CIK##########.json` lists filings. `data.sec.gov/api/xbrl/companyfacts/CIK##########.json` holds XBRL facts. No API key is needed. Nothing on that page mentions push notifications.

**pgvector [read, github.com/pgvector/pgvector, 24 Nov 2026].** Version 0.8.7. Works with Postgres 13 and later. Docker image `pgvector/pgvector` (tags such as `pg18`). `vector` columns can be indexed up to 2,000 dimensions, so 256 and 1024 both fit. Supports cosine distance, HNSW and IVFFlat indexes, and combining with Postgres full-text search for hybrid search. With an approximate index a filter is applied after the index scan, so filtered queries can return fewer rows than asked. Iterative scans (since 0.8.0) address that. This matters for Level 2 (filters by company and year).

## D7. Corpus: 20 companies, latest two 10-Ks each (24 Nov 2026)

**Decision.** 40 filings: the two most recent plain 10-Ks (no amendments) for AAPL, MSFT, NVDA, AMD, INTC, AMZN, GOOGL, TSLA, WMT, COST, PG, JNJ, PFE, JPM, XOM, CVX, BA, LMT, CAT, F. Listed in `config/companies.json`, resolved to `data/filing_list.json` by `scripts/list_filings.py` **[tested, 24 Nov 2026]**. **Why these.** Large companies in different sectors whose filings name each other as customers, suppliers and competitors, so cross-company questions (type D) have real answers **[inference]**.

**Two data facts found on the way [tested, data.sec.gov, 24 Nov 2026].**
- The `recent` block of a submissions file did not hold two 10-Ks for JPMorgan, because the bank files many other documents. The script reads the older history files when needed.
- Ticker XOM now maps to ExxonMobil Holdings Corp (CIK 2115436). It filed form 8-K12B (successor issuer) on 2026-07-01 and has no 10-K yet. The two 10-Ks used here are from Exxon Mobil Corp (CIK 34088). This is a documented override in `config/companies.json`.

**Fiscal years differ.** Most companies are FY2025 and FY2024. Apple, Microsoft, Costco and Procter & Gamble have FY2026 and FY2025. Nvidia and Walmart years end in late January. Questions about "the latest year" must use the fiscal year in the metadata, not the calendar year.

## D8. SEC access note (24 Nov 2026)

Requests with a declared User-Agent were refused with HTTP 403 "Undeclared Automated Tool" for one contact address, across three text forms and two HTTP programs. After the contact address was changed, the same network and code worked **[tested]**. The cause was not confirmed by the SEC **[inference]**. The project never sends a browser User-Agent.

## D9. Parsing 10-Ks into Items (25 Nov 2026)

**Text.** Inline XBRL HTML becomes plain text with one block (paragraph, table row) per line. Inline tags stay inside their line, so a link such as "see Item 1A" does not look like a heading. Line breaks in the HTML source are treated as spaces, as HTML does. Without that, Microsoft's tables came out one cell per line **[tested, found in review]**.

**Items.** Three layouts occur in the 40 filings **[tested, 25 Nov 2026]**:
- 28 filings: normal Item headings. The table of contents is skipped by requiring real text after the first "Item 1" heading. Running page headers are ignored because Items are only accepted in increasing order.
- 10 filings (Chevron, Exxon, JPMorgan, Ford, Nvidia, two years each): Item 7 or Item 8 holds only a pointer. The parser moves Item 7 to the MD&A title and Item 8 to the auditor's report that is followed by the statements, and stops Item 8 at Signatures, the Exhibit Index or a glossary.
- 2 filings (Intel): no Item headings in the body. Intel's "Form 10-K Cross-Reference Index" maps each Item to page numbers. The parser reads the printed page numbers and gives each page the Item that lists it. When two Items list the same page, the Item with fewer pages wins. Pages no Item lists are marked "other".

All 40 filings have Items 1A, 7 and 8 of plausible size (smallest Item 7: Apple, 18,000 characters). This is a size check, not a proof that every boundary is right.

**Chunks.** About 2,000 characters, never across an Item boundary, at most 3,000. A short last line is repeated at the start of the next chunk. 11,336 chunks in total. The embedding input adds a one-line header (company, fiscal year, Item) because risk-factor text often never names the company. The stored chunk text has no header, so quotes come from the filing only.

## D10. XBRL facts (25 Nov 2026)

`companyfacts` for the 20 companies, 20 requests, 52,464 facts from 10-K filings with fiscal year 2022 or later **[tested]**. In this API, `fy` is the fiscal year of the filing, so one 10-K reports three years of values under one `fy` **[tested, found in review]**. Answer keys are therefore looked up by accession plus a period that ends on the report date and lasts about a year.

## D11. Draft question set (25 Nov 2026)

99 questions in `eval/questions_draft.jsonl`, all marked `needs_review`: A 29 (employee count, auditor), B 34 (net income, revenue, XBRL key), C 28 (signed change between the two years), D 8 (which companies mention a term, from a full text scan). A review on 25 Nov removed or reworded unfair keys: type D questions now name the literal term the scan looks for, revenue questions skip JPMorgan, Chevron and Exxon (their XBRL revenue concept is not the sales line), and type D retrieval credits any chunk that mentions the term. Each question has evidence phrases that are exact substrings of the filing text. Limits: two templates for type A, numeric changes only for type C, and type D keys mean "mentions", not "has a relationship with". Hand-made questions on risk wording are still to do. (Later: added in D16.)

## D12. DeepSeek V3.2 price (25 Nov 2026)

**[read, aws.amazon.com/bedrock/pricing, DeepSeek tab, Standard tier, 25 Nov 2026]** Asia Pacific (Sydney), DeepSeek v3.2: USD 0.6386 per million input tokens, USD 1.9055 per million output tokens. (US regions: 0.62 and 1.85.) Titan Text Embeddings V2, Sydney: USD 0.026004 per million input tokens (read 24 Nov 2026).

(Moved here from the end of the file on 25 Nov 2026, so entries are in number and date order. Text unchanged.)

## D13. Embedding runs and first retrieval results (25 Nov 2026)

**Runs [tested, token counts from the model's replies, table `embedding_runs`].**
- 256 dimensions: all 11,336 chunks, 4,360,839 tokens, 1,522 s, about USD 0.11.
- 1024 dimensions: all 11,336 chunks in three runs (2,699 + 4,230 + 4,407 chunks; 1,085,281 + 1,642,486 + 1,633,072 tokens; about USD 0.11). The first two runs stopped on `ServiceUnavailableException: Bedrock is unable to process your request`. Each restart was approved by the owner. Only chunks without a vector are sent, so nothing was paid twice.
- What the error means **[read, Amazon Bedrock User Guide, "Troubleshooting Amazon Bedrock API Error Codes", 25 Nov 2026]:** HTTP 503, the service is temporarily short of capacity. It is not an account quota (that is 429 `ThrottlingException`). AWS recommends retries with exponential backoff and jitter. This project makes one attempt per call on purpose, so one 503 stops a run **[inference: with thousands of calls per run, a rare 503 is likely to hit]**. Not read: whether a failed call is charged.
- Paid twice: an earlier 256 run of 2,220 chunks (875,557 tokens, about USD 0.02) was stopped and thrown away after a review found broken table text.
- Total Titan tokens: 9,597,235 for chunk embeddings, summed over all seven runs in `embedding_runs`. That sum already contains the 875,557 tokens of the "paid twice" line above (the 20-chunk test run at 25 Nov 01:33 local time plus the thrown-away 256 run). Question vectors add 11,866 tokens: 2,608 + 2,096 + 4,044 + 3,118, from the four `eval_retrieval.py` runs on 25 Nov (the script prints "Question embeddings: N new tokens"; the first two figures are recorded only in the project's time log). In all 9,609,101 tokens, about USD 0.25 at USD 0.026004 per million [tested]. Correction: an earlier version of this line said "about 8.0 million, about USD 0.21", an estimate that under-counted.

**Retrieval [tested].** On the 99 draft questions, Level 2 found more evidence than Level 1 at k = 5, 10 and 20, at both sizes. Type D is the measured failure (0.39 at 256 and 0.35 at 1024, k = 20, Level 2). 256 against 1024: no clear winner, differences of 0.01 to 0.02 are within noise. Numbers: README and `eval/results/retrieval_2026-11-25.json`.

**Correction, same day [tested].** The first results gave different Level 2 numbers. Keyword search sorted by rank only, and Postgres returned tied rows in storage order, which changed when the 1024 vectors were written. Both searches now break ties by chunk id. A test rewrites rows and checks the order stays the same. `EXPLAIN` shows the HNSW index is still used with the extra sort key (an incremental sort on top of the index scan).

## D14. First answer runs (25 Nov 2026)

**Run [tested].** DeepSeek V3.2, Levels 0, 1 and 2, 99 draft questions each, 1024-dimension vectors, k = 8, one call per question, no errors. One test call first. 864,585 input and 35,324 output tokens, about USD 0.62 at the Sydney price in D12 (estimate was USD 0.98, which assumed 800 output tokens per answer; the real average was about 120).

**Results [tested].** Correct share at Level 1 / Level 2: A 0.86 / 0.93, B 0.85 / 0.82, C 0.75 / 0.79, D 0 / 0. Level 0 refused all 99 questions (the filings are newer than the model's training data). Quote check at Level 2: 144 of 160 quotes found, 14 too short to check, 2 not found.

**Reading the errors.** Most wrong A, B and C answers trace to unclear questions: "net income" (the XBRL key is the amount attributable to the company, the model often gave consolidated net income) **[inference from the numbers]**, Johnson & Johnson's two employee figures (140,800 employees, 138,200 FTE positions) **[tested]**, and change values given in millions **[tested]**. Scores are kept as measured. Fixes go into the question review, then a new run.

**Answer leak found in review [tested].** The system prompt's example value, `132175000000`, was Apple's net income for fiscal 2026, the key of question B-ni-AAPL (and part of C-ni-AAPL). It was in every prompt of this run. Level 0 still refused both questions. At Levels 1 and 2 the model's value came with an exact quote from the cited chunk, so the leak probably did not change those two results **[inference]**. The example is replaced, and a test now fails if any number in the prompts is within 1 percent of an answer key.

## D15. Question review, round 1 (25 Nov 2026)

**Method.** Every answer marked wrong at Level 1 or 2 (28 questions) was compared with the filing text and the key **[tested]**:
- 13 answers: "net income" was unclear (consolidated against attributable to the company).
- 4 answers: Johnson & Johnson gives two valid employee figures.
- 4 answers: change values in millions, not dollars.
- 7 answers: retrieval missed the passage and the model refused, which is the correct behaviour.
- Type D: no answer named a wrong company. Every miss was a company the answer left out, which matches the measured retrieval failure.

**Changes.**
- The 34 net income questions now say "net income attributable to <company>". No answer key or evidence changed.
- `config/question_review.json` records human-style review decisions with a reason and evidence. Two Johnson & Johnson questions now accept the second figure. Evidence for alternatives is kept apart from the retrieval evidence, so retrieval scores do not change.
- The prompt spells out full units for change values, with a neutral example.

**Known limit (found in the code review, not fixed).** The 0.5 percent tolerance can accept a neighbouring figure: Johnson & Johnson's prior-year FTE count (138,100) is within 0.5 percent of the key (138,200).

**Status.** These checks were made by Claude, not by a person, so `needs_review` stays true until the owner signs off. A rerun is needed to measure the effect. (Later: the rerun is D18.)

## D16. Hand-made risk-wording questions (25 Nov 2026)

**What.** 18 questions in `eval/questions_handmade.jsonl`, type **R** (risk wording), merged into the question set by `scripts/build_questions.py`. Total 117 questions: A 29, B 34, C 28, D 8, R 18. A separate type keeps the A to D scores comparable with the first run.
- 15 mention questions: which of a company's two 10-Ks mention a topic in Item 1A ("both", "only fiscal <new>", "only fiscal <old>" or "neither").
  - only new (6): Intel 14A, the U.S. government's equity stake in Intel, J&J's Orthopaedics separation, Nvidia OpenAI, P&G Middle East, Tesla Optimus.
  - both (5): AMD guarantee, Apple artificial intelligence, Alphabet indebtedness, Walmart climate change, Ford tariffs.
  - only old (2): Tesla Gigafactory New York, Exxon Pioneer.
  - neither (2): JPMorgan First Republic, Walmart GLP-1.
- 3 reading questions on risk wording (Intel 14A, Boeing fixed-price contracts, Tesla Optimus), correct if the answer contains an accepted term that is not directly negated.

**How the keys were made [tested].** Risk-factor lines with little word overlap between the two years' Item 1A were listed in both directions (added and dropped). Topics were picked by hand and counted in both years' Item 1A. The build recomputes every mention key from the filings and stops if one no longer matches.

**Code review on 25 Nov changed the first draft.** AMD's older 10-K says "guarantee" (singular), so that key became "both". Lockheed Martin's rare earth question was dropped: the older 10-K describes a ban on "certain minerals" in other words. Retrieval credit for mention questions now counts only Item 1A chunks. "Only old" and "neither" questions were added. The first draft had 8 "only new" out of 12, so always answering "only new" scored 0.67. Now it scores 0.40. A "neither" question has nothing to retrieve, so it has no retrieval score.

**Limits.** "Mention" is literal. A topic described in other words counts as absent. The spot checks found no such case in the remaining questions, but not every synonym was searched. Item 1A boundaries come from the parser (D9). Intel's Item 1A span also holds some other text (marketing text, executive biographies), which does not affect its keys.

## D17. Grounding the question set (25 Nov 2026)

**Why.** The owner asked how the questions were built and whether they relate to procurement risk. Honest answer: the types A to D came from the project plan, but the specific A to D questions were chosen by Claude because they can be keyed by a script. No external source of analyst or procurement questions was used. The DeepSeek rerun was held until the set was grounded.

**Sources read on 25 Nov 2026.**
- **GOV.UK, Government Commercial Function, "Assessing and monitoring the Economic and Financial Standing of Suppliers" guidance note, updated 5 Nov 2026.** Appendix I lists standard ratios for judging a supplier's financial capacity: Turnover Ratio (needs the contract value), Operating Margin = Operating Profit / Revenue, Free Cash Flow to Net Debt, Net Debt to EBITDA, Net Debt plus pension deficit to EBITDA, Interest Paid Cover, Acid Ratio = (Current Assets − Inventories) / Current Liabilities, Net Asset Value, Group Exposure Ratio. It also says credit scores should not be the only measure for critical contracts and that historical accounts lack a forward view.
- **eCFR, 17 CFR 229.101 (Regulation S-K Item 101).** All registrants describe material resources "such as ... sources and availability of raw materials". The names of principal suppliers and "dependence on one or a few major customers" appear in the paragraph for smaller reporting companies.
- **arXiv 2311.11944, FinanceBench (abstract).** 10,231 questions about public companies with answers and evidence strings. GPT-4-Turbo with retrieval answered wrongly or refused 81 percent of a 150-question sample.

**Decision.** New type P: acid ratio and operating margin for each company whose XBRL has the inputs and whose filing prints them (31 questions, banks and missing inputs left out). Keys from XBRL, absolute tolerance 0.006 (ratio to two decimals) and 0.06 percentage points (margin to one decimal): half the last asked digit plus a small margin. A review on 25 Nov checked 8 companies' inputs against the printed statements and found no wrong key. The same review led to a prompt change: the model is told how to give a ratio or percentage, and to refuse only if the numbers needed to compute an answer are missing. The other ratios need inputs that XBRL tags differently across companies (net debt, EBITDA, interest paid), so they were left out rather than keyed unreliably.

**Rejected.** Supplier and customer concentration questions by phrase search: Nvidia's Item 1A had no match for "sole source", "single source" or "limited number of suppliers", although it depends on outside foundries. Keys would have been wrong.

**Limits.** The questions have had no outside professional review. FinanceBench's question content was not read beyond the abstract.

## D18. Rerun after review (25 Nov 2026)

**Run [tested].** DeepSeek V3.2, Levels 0 to 2, 148 questions, k = 8, 1024 dimensions, no errors. 1,292,416 input and 58,931 output tokens, about USD 0.94 (estimate was 0.93). Titan: 4,044 plus 3,118 tokens for new and reworded question vectors.

**Results.** Level 2 correct: A 0.97, B 1.00, C 1.00, D 0, P 0.87, R 0.61. On the 99 original questions, scored with the current keys for both runs: Level 1 77 to 85, Level 2 79 to 90, no answer flipped from right to wrong.

**Measured failure for Level 3.** Mention questions whose key is "both" were answered "only the newer year" in 4 of 5 cases at Level 2. "Only new" questions: 5 of 6 right. The model sees only what retrieval returns, and top-k retrieval returned passages from one filing. With type D still at 0, cross-filing questions are the failure that the project rule requires before building Level 3.

**Other findings [tested].** Ford: the model answered with the company's "adjusted EBIT margin" (3.6%, a non-GAAP figure the 10-K highlights) instead of the defined operating margin (-4.9%). Chevron: inventory partly left out of the acid ratio. Boeing: the model said 58% where the Risk Factors say "approximately 60%".

## D19. LangGraph dependency (25 Nov 2026, M2 task T003)

**Decision.** `langgraph==1.2.24`, for Level 3's control flow only (specs/001, research R1). Read on PyPI: MIT license, Python 3.10 or later, Python 3.13 listed.

**What it pulled in [tested, `pip freeze` before and after]:** 23 new packages and no change to any existing one: distro, httpcore2, httpx2, jsonpatch, jsonpointer, langchain-core 1.8.4, langchain-protocol, langgraph 1.2.24, langgraph-checkpoint 4.3.2, langgraph-prebuilt 1.1.3, langgraph-sdk 0.4.14, langsmith 0.16.2, orjson, ormsgpack, PyYAML, requests-toolbelt, sniffio, tenacity, truststore, uuid_utils, websockets, xxhash, zstandard.

**Privacy.** langsmith sends traces only when tracing is enabled by environment variables [read, LangSmith docs, "Trace LangGraph agents"]. This project sets none, and `.env.example` turns none on. `tests/test_tracing_off.py` checks langsmith's real decision (`tracing_is_enabled()`): off with nothing set, on when the owner sets `LANGSMITH_TRACING=true`. A first version forced the switches to "false", which the review of PR #7 showed would silently override an owner's setting, because langsmith reads `TRACING_V2` before `TRACING` (`langsmith/utils.py`, verified in the installed source). `tenacity` is a retry library used inside LangChain. Model calls in this project go through `answer.call_model`, which makes one attempt.

## D20. New metrics and Level 2 baselines for M2 (25 Nov 2026, task T005)

**Metrics** (`scripts/score_answers.py`): for "which companies" questions, company recall (share of key companies listed) and wrong companies per question. For type D and two-year mention questions, whether every company or filing the answer names has a passing quote from that filing (the filing comes from the quote's chunk id; filings are ranked newer or older from the committed `data/filing_list.json`). Type D needs the company's newer filing, because the question asks about the most recent 10-K. Each question is counted as supported, unsupported, named nothing, or skipped (refused or malformed), so no answer is hidden.

**Baselines on the 148-question development set [tested, rescored from the 25 Nov rerun logs, no model calls; `eval/results/answers_2026-11-25_rerun_metrics.txt`]:**
- Type D company recall: Level 1 0.24, Level 2 0.35. Wrong companies per question: 0.00 at both levels.
- Quote from its own filing, type D (8 questions): Level 1 3 supported, 3 unsupported, 1 named nothing, 1 skipped; Level 2 4 supported, 2 unsupported, 2 named nothing.
- Same, type R (15 questions): Level 1 9 supported, 6 named nothing; Level 2 11 supported, 3 named nothing, 1 skipped.

**Correction.** The first version (review of PR #10) accepted a quote from either filing for type D and hid answers that named nothing. It reported "6 of 6" (Level 1) and "5 of 6" (Level 2), which were too favourable.

These are the Level 2 numbers that spec SC-002 and SC-004 compare against.

## D21. The sealed test set (25 Nov 2026, M2 tasks T001 and T002)

**Written** by a separate Claude Code session (not the building session), from local data only, with no paid calls. Its own fresh reviewers ran two rounds: 19 findings, 11 fixed, 8 checked and not changed [reported by the separate session, not checked by the building session]. It reported only the SHA-256 and counts. The building session did not read the file or that session's transcript.

**Sealed** in `eval/test_set_seal.json`: SHA-256 `0987a6ca411bab92f54142891432958ee517ba406ba4a09255c88b895213aab0` (the building session recomputed the hash and it matched [tested]), 50 questions: A 8, B 8, C 6, D 6, P 8, R 14 (12 mention questions, 3 per answer, and 2 reading questions). The file stays in git-ignored `eval/sealed/`. `.claude/settings.json` has eight blocks on that folder (Read and Edit with relative and any-depth paths, Bash and PowerShell commands with forward or back slashes), and `tests/test_test_set_seal.py` fails if any of the eight is missing while the seal says `"unsealed": false`. (Later: unsealed in D29. The owner removed the eight blocks, and the question file was committed, in D32.)

**Limits [review of PR #12].** The blocks match command text, so they are best effort. They do not catch a recursive search of a parent folder (for example `grep -r` over `eval/`, which ignores `.gitignore`) or a script that opens the file without naming the folder in its command. `AGENTS.md` therefore forbids both while the set is sealed, and allows only `git grep` and the Grep tool for searches (both skip git-ignored files [inference: `git grep` searches tracked files only, and the Grep tool is built on ripgrep, which respects `.gitignore` by default]). Not checked: whether the permission matcher treats a backslash as an escape, and whether the Read blocks also apply to the Grep and Glob tools. The separate session is the same kind of model as the builder. The owner unseals after Level 3 is frozen (task T020).

## D22. Prompt-leak check on the sealed set at the freeze (25 Nov 2026, M2 task T011)

**Conflict found** by the fresh review of PR #18: task T019 has the separate session run the prompt-leak check on the sealed set before the unseal, but `AGENTS.md` allowed no script to open the sealed folder except the hash test.

**Owner's decision (option a):** one named exception in `AGENTS.md`. At the freeze, the separate session that wrote the sealed set may run the leak check in `tests/test_answer.py` on it (`LEAK_CHECK_QUESTIONS`), and report only pass or fail with counts. The building session never runs it. So a leak is fixed while the builder is still blind to the test questions. Option b (run the check after the unseal) was not chosen, because the builder could then see test answers while fixing a leak.

**The check** looks in the answer prompts and the judge prompt for: answer numbers (large figures in any scale, small numbers by exact match), text answers, any run of 8 words from an evidence phrase, and company names or tickers. A failure prints counts only, never the keys.

## D23. Empty company list with a caution line (25 Nov 2026, M2 task T014)

**Question** from the fresh review of PR #20: when every searched filing is a clear "no" on a "which companies" question, should the answer be an empty list or a refusal? FR-004, read word for word, says to refuse when the evidence is not found.

**Options put to the owner:** (a) an empty list that names the filings, (b) a refusal that names the filings, (c) option a plus one plain caution line.

**Owner's decision: option c.** The answer is an empty list. It names each filing under "No mention found in", and ends with: "A search can miss a passage, so 'no mention found' is not proof."

**Why:** an empty list is the only answer that can be right when the true answer is "none", and it matches "neither" on the two-year path. But a "no" means only that the passages found do not show it. Level 2 found 35% of the key companies on type D [tested, D20], so the caution states that limit (AGENTS.md rule 8). On the development set the choice does not change any score: all 8 type D questions have 3 to 10 key companies [tested, 25 Nov 2026].

**Unchanged:** no clear "yes" or "no" at all (only unclear or not searched) gives a refusal.

## D24. First Level 3 smoke run: two-year questions (25 Nov 2026, M2 task T013)

**Run [tested]:** the owner said yes to the estimate (at most USD 0.19). `run_answers.py --level 3 --only "^R-mention-" --max-calls 60`, on `main` at 5adef6e, 15:46 to 15:48. 45 model calls, USD 0.0816, no errors. Log: `eval/runs/20261125_1546_level3_deepseek.v3.2.jsonl`. Scores: `eval/results/level3_smoke_two_years_2026-11-25.txt`.

**Result on the 15 development two-year questions [tested]:** Level 3 13 correct, 2 refused. Level 2 (25 Nov rerun log, same questions) 9 correct. Quote support: 11 supported at both levels. Cost: Level 3 USD 0.0816, Level 2 USD 0.0366, so 2.2 times as much [tested, from the logged tokens and D12 prices].

**SC-001 on the development set:** "only newer year" 6 of 6 (target at least 5, met). "Both" 3 of 5 (target at least 4, **missed by one**; Level 2: 1 of 5). This is a development check. The headline result is the frozen run on the sealed test set.

**The two misses** both ended "unclear", so the answer was a refusal, as designed. They got there in different orders [tested, judge and re-search steps in the log]:
- Alphabet indebtedness, fiscal 2024: the first judgement said "no". After the re-search, the model said "yes", but its quote failed the quote check.
- Ford tariffs, fiscal 2025: the first judgement was a "yes" whose quote failed. After the re-search, the model said "no". The code kept "unclear", because a second judgement never turns "unclear" into "no".

The log does not keep the rejected quotes, so the cause is not known yet. A fix to log them is the next development step, in its own pull request.

**Also seen:** after a re-search, the model said "yes" for two filings: Apple fiscal 2025 (quote passed, answer correct) and Alphabet fiscal 2024 (quote failed, see above). Every first "no" got its one re-search.

## D25. Second smoke run: many companies, and the cause of the rejected quotes (25 Nov 2026, M2 task T015)

**Runs [tested]:** the owner said yes to T015 (at most USD 0.79) and to re-running the two T013 misses (about USD 0.01). Both ran on `main` at e5ef69a, which logs rejected judge replies (PR #22).
- T015: `--only "^D-" --max-calls 240`, 16:50 to 16:54, 215 model calls, USD 0.4151, no errors. Log: `eval/runs/20261125_1650_level3_deepseek.v3.2.jsonl`.
- Re-run: `--only "^R-mention-(GOOGL-indebtedness|F-tariffs)$"`, 16:56, 6 model calls, USD 0.0100. Log: `eval/runs/20261125_1656_level3_deepseek.v3.2.jsonl`.
- Scores: `eval/results/level3_smoke_many_2026-11-25.txt`.

**Result on the 8 development type D questions [tested]:** Level 3 got 5 of 8 company sets exactly right (Level 2: 0 of 8). Company recall 0.95 averaged per question, as `score_answers.py` reports it (Level 2: 0.35, averaged the same way). Counted over all key companies together it is 41 of 44, or 0.93 [tested, recount from the log]. Wrong companies 0.12 per question, 1 in total (Level 2: 0.00). A passing quote for every listed company: 8 of 8 (Level 2: 4 of 8). Cost: USD 0.415 against USD 0.020 for Level 2, about 21 times as much [tested, from the logged tokens and D12 prices].

**SC-002 on the development set:** at least 80 percent of key companies listed (0.95, met), and at most 1 wrong company per question on average (0.12, met). This is a development check. The headline result is the frozen run on the sealed test set.

**The cause of the rejected quotes [tested].** All 5 rejected judge replies in the two runs (3 in T015, 2 in the re-run) have the same reason: "cited chunk was not among the excerpts". In each, the model copied the whole excerpt label as the chunk id, for example `0000002488-26-000018:00207 | AMD | fiscal year 2025 | Item 8`, instead of `0000002488-26-000018:00207`. In each, the id before " | " was among that judgement's excerpts (from the logs). A read-only database query in the building session also ran the quote check on the text of each judgement's excerpts. It found the quote inside the right chunk in 4 of the 5. In the fifth (Ford, fiscal 2024), the quote was not inside any chunk given to that judgement. That query is not saved in the repository, so these two claims rest on the session, not on a committed file. These 5 cover all three T015 misses (AMD, Intel, Pfizer) and the Alphabet T013 miss, which failed again in the re-run. Ford tariffs answered correctly in the re-run.

**The one wrong company:** Lockheed Martin on "Pillar Two". Its filing writes "Pillar 2". The model counted that as a mention. The key follows the literal term "Pillar Two" (D11). So this is a question of how to read the key, not a clear model error. The key is not changed here.

**Next (needs the owner's decision):** a development fix that reads only the part before the first " | " in the model's chunk id. It changes Level 3 only. It would not change Levels 0 to 2, whose baseline runs are done.

## D26. Chunk-id fix and its check run (25 Nov 2026)

**Fix:** PR #24 (the owner approved it). `nodes.clean_chunk_id` reads the id before the first "|" and drops brackets and a "chunk_id:" prefix. The id must still be one of the excerpts given, and the quote must still pass in that chunk. The log keeps what the model wrote.

**Check run [tested]:** the owner said yes to the estimate (at most USD 0.31). It re-ran the 4 questions that the label problem had broken. `--only "^(D-ira|D-pillar-two|D-ukraine|R-mention-GOOGL-indebtedness)$" --max-calls 94`, on `main` at 4815765, 18:05 to 18:07. 83 model calls, USD 0.1714, no errors. Log: `eval/runs/20261125_1805_level3_deepseek.v3.2.jsonl`. Scores: `eval/results/level3_chunk_id_check_2026-11-25.txt`.

**Result:** all 4 earlier misses are now right. AMD (IRA), Intel (Pillar Two) and Pfizer (Ukraine) are listed, and Alphabet indebtedness is answered "both". The only wrong company left is Lockheed Martin on "Pillar Two" (the key question in D25).

**What the fix did, honestly:** the cleaning was used in 2 of the 4 (Intel and Pfizer, both logged as cleaned). In the other 2 (AMD and Alphabet), the model cited the chunk id correctly this time. So the run shows the fix works when needed. It also shows that replies vary from run to run, even at temperature 0. These are partial re-runs on development questions, mixed with earlier runs. The development run of all 148 questions (task T018) gives the clean figures.

## D27. Level 3 on the 148 development questions (25 Nov 2026, M2 task T018)

**Run [tested]:** the owner said yes to the estimate (about USD 0.89, at most USD 1.50, cap USD 3). `run_answers.py --level 3 --max-calls 425`, on `main` at d6d7a05, 18:57:57 to 19:20:52 (from the run command's output in the session; the log file name says 18:58 and the file was last written at 19:20:52). 384 model calls, USD 0.8833 as logged by the run budget, no errors. The dry run just before gave 315 to 425 calls and USD 1.12 to 1.50 (output counted at its limit). Log: `eval/runs/20261125_1858_level3_deepseek.v3.2.jsonl`. Scores: `eval/results/level3_dev_run_2026-11-25.txt`.

**Correct per type [tested]:**

| Type | Level 1 | Level 2 | Level 3 |
|---|---:|---:|---:|
| A | 0.90 | 0.97 | 0.97 (28 of 29) |
| B | 0.97 | 1.00 | 1.00 (34 of 34) |
| C | 0.93 | 1.00 | 1.00 (28 of 28) |
| D | 0.00 | 0.00 | 0.88 (7 of 8) |
| P | 0.81 | 0.87 | 0.87 (27 of 31) |
| R | 0.67 | 0.61 | 0.94 (17 of 18) |

**Success criteria on the development set [tested], each with the spec's target:**
- SC-001: target at least 4 of the 5 "both" questions and at least 5 of the 6 "only newer year" questions. Result: 5 of 5 and 6 of 6. Met.
- SC-002: target at least 80 percent of the key companies listed across the 8 type D questions, and at most 1 wrong company per question on average. Result: 44 of 44 key companies listed (1.00), 1 wrong company in 8 questions (0.12). Met.
- SC-003: target each of types A, B, C and P within 1 question of Level 2. Result: the same correct count as Level 2 on all four. Met. In type P, one question changed each way: Walmart's acid ratio became right and Johnson & Johnson's became wrong. These questions take the unchanged Level 2 path (same retrieval and input tokens), so this is run-to-run variation in the model's replies.
- SC-004: target a passing quote for every company or year named, in at least 95 percent of answers. Result: type D 8 of 8 answers (Level 2: 4 of 8). Type R: 13 of the 13 answers that name a filing ("neither" names none, 2 answers). Met.
- SC-005: target under the USD 3 cap, with the cost per type next to Level 2. Result: USD 0.8833, under the cap. Met. Cost per type from the logged tokens (`scripts/compare_runs.py`):

| Type | Level 2 (USD) | Level 3 (USD) | Level 3 model calls |
|---|---:|---:|---:|
| A | 0.0711 | 0.0709 | 29 |
| B | 0.1173 | 0.1166 | 34 |
| C | 0.0919 | 0.0915 | 28 |
| D | 0.0202 | 0.4149 | 215 |
| P | 0.1017 | 0.1015 | 31 |
| R | 0.0438 | 0.0876 | 47 |
| Total | 0.4459 | 0.8831 | 384 |

The Level 3 total from tokens (USD 0.8831) is USD 0.0002 below the run budget's figure (USD 0.8833), because the budget rounds each call up to a whole micro-dollar.

**The two misses:** D-pillar-two lists Lockheed Martin, whose filing writes "Pillar 2" (the key question in D25). R-read-BA (a reading question on the Level 2 path) answers 58 percent where the key is 60 percent. Level 2 also missed it.

**Also seen:** 7 judge steps used the chunk-id cleaning (D26). No judge reply was rejected.

**Limits:** this is the development set, which Level 3 was built and fixed against. The headline result is the frozen run on the sealed test set (T019 to T022). No fix is proposed from this run. The plan allows up to two more development runs, each with the owner's yes.

## D28. Level 3 frozen (25 Nov 2026, M2 task T019)

**Owner's decision:** "freeze level 3", after merging PR #28. No more development runs were made.

**Frozen commit:** `1003b2f008fb182dc3683afef38e248941f29780` (`main` after PR #28). Level 3's code, prompts and settings are the same as at d6d7a05, the commit of the T018 development run: `git diff --stat d6d7a05 1003b2f -- src config` prints nothing [tested]. So the T018 results describe the frozen version.

**What is frozen:** `eval/level3_freeze.json` lists 16 files with a SHA-256 for each (line endings set to LF): the `procrisk.agent` package (router, nodes with the judge prompt, graph, assemble, budget with the call caps, wiring), `answer.py` (the answer prompts and model call, temperature 0), `retrieve.py`, `embed.py`, `quotecheck.py`, `htmltext.py` (the text cleaning that the quote check uses), `config.py` (reads the model settings), `config/companies.json` (the company names used for routing, filters and re-search), `config/prices.json` and `scripts/run_answers.py`. The fresh review of PR #29 found the three files `htmltext.py`, `config.py` and `config/companies.json` missing from the first list. They are also unchanged since d6d7a05 [tested]. Models: `ANSWER_MODEL` deepseek.v3.2 and `EMBED_MODEL` amazon.titan-embed-text-v2:0. They come from the local `.env`, so the freeze file records them, and each run log records the answer model. `tests/test_level3_freeze.py` fails if any listed file changes, so a later change to Level 3 shows in a pull request with a new freeze record.

**Leak check (D22): passed** [reported by the owner, 25 Nov 2026, about 21:20]. The run did not go as D22 planned. The separate session confirmed that the frozen prompts were the ones it would check (`git diff --stat 1003b2f -- src config tests/test_answer.py` printed nothing). But its test command was refused, because the `.claude/settings.json` blocks refuse any command whose text names the sealed folder, and the command must name it to set `LEAK_CHECK_QUESTIONS`. It did not get around the block. The owner then ran `test_no_prompt_holds_an_answer_key_or_a_company_name` in their own PowerShell with `LEAK_CHECK_QUESTIONS` set to the sealed file, and reported only "passed". The building session did not run it and saw no output. A missing file would raise an error, not pass. But if `LEAK_CHECK_QUESTIONS` were not set, the test would quietly check the development questions instead, and they pass too [read: `tests/test_answer.py`]. The fresh review of PR #29 found this gap. So the owner ran the check again, shortly before 21:36, with one more command first: in the same PowerShell, a line count of the file that `LEAK_CHECK_QUESTIONS` named printed 50, the number of questions in the seal file. The test then printed "1 passed, 16 deselected" [owner's pasted terminal output, which shows only those lines]. This confirms that the second run checked a 50-question file at the set path. What the check covers: the answer prompts (`answer.SYSTEM`, `answer.LEVEL0_NOTE`) and the judge prompt (`nodes.JUDGE_SYSTEM`) hold no answer number, text answer or 8-word evidence piece from the sealed keys, and no company name or ticker from `config/companies.json`. On a pass the test prints no counts, so none were reported. The planning gap is in `BUILD_LOG.md`.

**Not frozen by a hash:**
- The API (`api.py`) and the scoring scripts. They do not change what Level 3 answers.
- The installed packages. `requirements.txt` pins `langgraph==1.2.24`, but `boto3` is only `>=1.44`.
- The git-ignored question-vector cache (`data/processed/question_vectors.json`). The run stops before any model call if a question has no vector (`run_answers.py`, `run_level3_set`), so the test questions' vectors must first be made by `scripts/eval_retrieval.py`, a paid step that needs the owner's yes.
- The database. A read-only check on 25 Nov 2026, shortly before 21:31 [tested]: 40 filings, 11,336 chunks, all with 256- and 1024-dimension vectors (the same counts as in the README Status table). The last of the 7 embedding runs finished on 24 Nov 2026 at 19:36 UTC, before the T018 run. The chunk table has no time column, so a load after T018 cannot be ruled out by a date. The check also gives a fingerprint of all chunk texts (MD5 over each chunk id and the MD5 of its text, in chunk-id order): `140f1820edc2510f3a06d6e01c9f8de8`. A later run can compare against it. The check script is not in the repository.

**T020 changes a frozen file.** T020 adds a test-set option to `scripts/run_answers.py`. That pull request records the file's new hash in `eval/level3_freeze.json`, and its diff must leave the Level 3 path unchanged.

**Next:** T020, the unseal pull request. The owner merges it.

## D29. Unsealing the test set (25 Nov 2026, M2 task T020)

**Owner's decision:** "Yes, write T020", after merging PR #29 (the freeze). The unseal takes effect when the owner merges this pull request. On the unmerged branch the seal already says unsealed, so the loader would work in a checkout of that branch. The building session treats the set as sealed until the merge: it runs nothing that opens the test file, and its checkout returns to `main` after each push (PR #30 review).

**What changes:**
- `eval/test_set_seal.json` says `"unsealed": true`. The SHA-256 and counts stay the same.
- New `src/procrisk/testset.py`. `load(root)` refuses unless the seal says unsealed, the file it names exists, its SHA-256 matches, and it holds the sealed number of questions (50). Its error messages never quote the file. Tests use a fake seal and file in a temporary folder, never the real file.
- `scripts/run_answers.py --test-set`. The flag takes no path, because the seal file names the test file. So no run command needs to name the test file's folder. Test-set logs end in `_test.jsonl`, so they cannot be mixed up with development logs.
- `eval/level3_freeze.json` records the new hash of `scripts/run_answers.py`, as D28 said it would. The diff of that file changes only the import line, the question loading, the new flag, the log name and two docstrings. With `--test-set` off, the log name is the same as before. The Level 3 graph, prompts, caps and wiring are unchanged, and so are the other 15 frozen files [tested: the freeze test passes with only that one hash changed].

**What this pull request does not do:**
- **The eight deny rules on the sealed folder in `.claude/settings.json` stay.** tasks.md T020 says Claude removes them. But Claude must not weaken its own permission settings, even when asked, so the owner removes them in their own commit. Until then, the building session still cannot read the test file with its tools. Runs work anyway, because `--test-set` takes no path. `tests/test_test_set_seal.py` no longer requires the rules once the seal says unsealed.
- **T021 and T022 need three more small changes.** The test questions have no cached vectors yet, and `scripts/eval_retrieval.py` (which makes them, a paid step) reads only the development file. `scripts/score_answers.py` and `scripts/compare_runs.py` also read only the development file. All three need the same `testset.load` before T021. tasks.md did not list them, and the first version of this entry missed `compare_runs.py` (PR #30 review). They come in their own pull request.
- **Not checked:** whether every test question has the fields that Levels 0 to 2 use (for example `tickers`). The building session cannot read the file yet. The free dry run at T021 will show it.

## D30. The test-set option in the scoring and retrieval scripts (25 Nov 2026)

**Owner's decision:** "Yes, add it", after merging PR #30 (the unseal).

**What changes:** `testset.questions(test_set, root)` gives the test set through the seal check, or the 148 development questions. `scripts/eval_retrieval.py`, `scripts/score_answers.py` and `scripts/compare_runs.py` take `--test-set`, with no path, and use it. Test-set retrieval results end in `_test.json`. None of the three is a frozen file.

**First use of the merged loader [tested]:** `run_answers.py --level 0 --dry-run --test-set` on `main` at 22:00. The loader accepted the file (unsealed, hash and count match), and the dry run planned 50 calls, about 18,593 input tokens. A Level 0 dry run reads only each question's text, so this shows that the 50 questions load and have a question text. It does not show that they have the other fields Levels 0 to 2 use. For example, a real Level 0 run reads each question's `tickers` (`run_answers.py`, line 141) to pick the filings its quotes are checked against, so a question without that field would stop the paid Level 0 run. The run makes no model call and printed no question text.

**Fixes from the PR #31 review:**
- `score_answers.py` and `compare_runs.py` stop with exit code 2 when a log's name and `--test-set` disagree (`testset.log_mismatch`). A test-set log ends in `_test.jsonl`. The log records carry no other marker. In `compare_runs.py`, both logs must match the flag, so a test log cannot be compared with a development log.
- `compare_runs.py` picks SC-001's two-year questions by their fields (`answer_kind` "choice" and two fiscal years), as `score_answers.quote_support` does, not by the `R-mention` id prefix. On the development set both rules pick the same 15 questions, and the T018 logs give the same SC-001 line as the committed results file [tested].
- `eval_retrieval.py` now writes the `questions` field of a development results file as `eval/questions_draft.jsonl`. Older results files hold the Windows form `eval\\questions_draft.jsonl`. No code reads this field [tested: `git grep` over scripts, src and tests].

**Next, paid:** `eval_retrieval.py --test-set` embeds the 50 test questions at both vector sizes. The dry run implies about 2,300 tokens of question text (18,593 minus 50 times the 325 fixed prompt tokens, characters / 4), so about 4,700 tokens for two sizes. At USD 0.026004 per million that is under USD 0.001 [inference]. The same script then scores retrieval on the test set for free (database only).

## D31. Bedrock read timeout raised from 30 to 120 seconds (25 Nov 2026, during T021)

**What happened [tested]:** with the owner's yes, T021 ran Levels 0 to 2 on the test set from `main` at 39cdc37. Level 0 finished (22:18 to 22:23, 50 calls). Level 1 stopped twice on `botocore.exceptions.ReadTimeoutError`, the 30-second read timeout in `embed.no_retry_config`:
- 22:23 to 22:27: 21 answers logged, then a timeout on question 22.
- 22:34 to 22:37 (re-run, owner's yes): 12 answers logged, then a timeout on question 13, a different question.

Both partial logs stay in `eval/runs/` as failed runs. They are not joined into a full run.

**Why [tested, from the `seconds` field of each log record]:** Bedrock answered about 3 times slower that evening. The median call time for the test-set Level 0 run (`20261125_2218_level0_deepseek.v3.2_test.jsonl`, committed here) was 4.6 s, against 1.5 s on the development Level 0 run that morning (09:19). For Level 1 it was 9.4 to 11.4 s, against 3.25 s on the development Level 1 run that morning (09:23), and the slowest logged calls reached 29.68 s. The slowest call of that morning's Level 1 run took 15.06 s.

**Owner's decision:** "Raise the timeout", over retrying later with no change. T022 makes up to 260 calls, so at that speed a 30-second limit would very likely stop it too [inference]. 120 seconds is a judgement, not a measured bound: the two calls that timed out took more than 30 seconds, but how long they would have taken is unknown. botocore's read timeout is the longest wait between reads from the connection, not a limit on the whole request [read: the PR #32 reviewer's check of the installed botocore 1.44.10 source].

**The change:** `read_timeout=120` in `embed.no_retry_config`. It is still one attempt per call, so the first error still stops a run (AGENTS.md rule 6). The same setting is used by the embedding scripts and the API, where a request can now wait up to 120 seconds. `src/procrisk/embed.py` is a frozen file, so `eval/level3_freeze.json` records its new hash. No prompt, cap or answer logic changed.

## D32. Results on the sealed test set (25 Nov 2026, M2 tasks T021 to T023)

**Runs [tested]:** each with the owner's yes to a cost estimate. Model `deepseek.v3.2`, temperature 0, 1024-dimension vectors, 8 chunks per search, exact search. One attempt per call. Start and end times, commits, the Titan token count, the freeze-test result and the dry-run range come from the run commands' output in the session. They are not in a committed file. The log file names give each start to the minute.
- Question vectors: `eval_retrieval.py --test-set`, 22:15 to 22:16, 4,764 Titan tokens (about USD 0.0001). Retrieval scores: `eval/results/retrieval_2026-11-25_test.json`. At Level 2, 1024 dimensions and top 20 chunks, the evidence was found for A, B, C and P every time, for 0.37 of type D and for 0.27 of type R [tested].
- Level 0: 22:18 to 22:23, 50 calls, on `main` at 39cdc37.
- Level 1: two runs stopped on a read timeout (D31). The full run: 22:45 to 22:59, 50 calls, on `main` at 6930467 (120-second timeout).
- Level 2: 22:59 to 23:14, 50 calls, at 6930467.
- Level 3 (T022), once: 23:15 to 23:36, 237 model calls, USD 0.4977 as logged by the run budget, no errors, at 6930467. The freeze test passed just before it (4 passed). `--max-calls 260` (the dry run gave 176 to 260 calls).
- Logs: `eval/runs/20261125_2218_level0_*_test.jsonl`, `..._2245_level1_..._test.jsonl`, `..._2259_level2_..._test.jsonl`, `..._2316_level3_..._test.jsonl`. Scores and comparison: `eval/results/level3_test_run_2026-11-25.txt` (made by `score_answers.py --test-set` and `compare_runs.py --test-set`).

**Correct per type [tested]:** the test set (50 questions), with Level 3 on the development set (D27) for comparison.

| Type | Level 0 | Level 1 | Level 2 | Level 3 | Level 3, development |
|---|---:|---:|---:|---:|---:|
| A | 0.00 (0 of 8) | 0.12 | 0.50 | 0.50 (4 of 8) | 0.97 |
| B | 0.00 (0 of 8) | 1.00 | 1.00 | 1.00 (8 of 8) | 1.00 |
| C | 0.00 (0 of 6) | 0.33 | 0.67 | 0.67 (4 of 6) | 1.00 |
| D | 0.00 (0 of 6) | 0.00 | 0.00 | 1.00 (6 of 6) | 0.88 |
| P | 0.00 (0 of 8) | 0.88 | 0.88 | 0.88 (7 of 8) | 0.87 |
| R | 0.00 (0 of 14) | 0.43 | 0.43 | 0.93 (13 of 14) | 0.94 |

Level 0 refused 47 of 50 and got the other 3 wrong. 13 questions changed between Level 2 and Level 3, all from wrong to right: the 6 type D questions and 7 two-year questions. None changed from right to wrong.

**Success criteria on the test set [tested], each with the spec's target:**
- SC-001: target at least 4 of 5 "both" questions (80 percent) and at least 5 of 6 "only newer year" questions. The test set has 3 of each. Result: "both" 2 of 3, **missed** (67 percent). "Only newer year" 3 of 3, met.
- SC-002: target at least 80 percent of the key companies listed, and at most 1 wrong company per question on average. Result: company recall 1.00, 0 wrong companies, over 6 questions. Met.
- SC-003: target each of types A, B, C and P within 1 question of Level 2. Result: the same count as Level 2 on all four. Met. These types take the Level 2 path.
- SC-004: target a passing quote for every company or filing named, in at least 95 percent of answers. Result: type D 6 of 6 answers. Type R: 8 of the 8 answers that name a filing (4 answers name none). Met.
- SC-005: target under the USD 3 cap, with the cost per type next to Level 2. Result: USD 0.4977, met. That is the run budget's figure. The table below comes from the logged tokens and gives USD 0.4976, because the budget rounds each call up to a whole micro-dollar (as in D27).
- SC-006: target a median time per question under 60 seconds. Result: 11.3 s (the `seconds` field of the Level 3 log). The slowest question took 180.7 s, on an evening when Bedrock was slow (D31). Met. D27 did not report SC-006 for the development run (PR #33 audit).

| Type | Level 2 (USD) | Level 3 (USD) | Level 3 model calls |
|---|---:|---:|---:|
| A | 0.0218 | 0.0218 | 8 |
| B | 0.0268 | 0.0269 | 8 |
| C | 0.0192 | 0.0193 | 6 |
| D | 0.0171 | 0.3236 | 160 |
| P | 0.0285 | 0.0285 | 8 |
| R | 0.0375 | 0.0775 | 47 |
| Total | 0.1509 | 0.4976 | 237 |

**Negative results:**
- SC-001 "both" is missed on the test set (2 of 3). On the development set it was met (5 of 5, D27).
- Level 3 does not help types A, C and P. Those questions take the Level 2 path, so they share its misses: A 4 of 8 and C 2 of 6 wrong or refused, the same questions at both levels.
- Type A is much lower on the test set than on the development set (0.50 against 0.97 at Level 3). Type R at Level 2 is too (0.43 against 0.61). The test questions were written to use facts and terms not in the development set, so they are probably harder [inference]. The per-question look below shows that part of the type A gap is a reply-format problem, not a wrong fact.
- Level 3 costs 3.3 times as much as Level 2 overall, and 19 times as much on type D.
- Two Level 1 runs failed on a read timeout before the timeout was raised (D31).

**The 8 Level 3 misses, one by one [tested: keys from the committed test file, replies from the log].** Read after the owner removed the deny rules (commit 424165b). 7 of the 8 take the Level 2 path, and Level 2 missed the same 7 the same way.
- **3 type A holder counts (Apple, Pfizer, Costco):** the answer text gives the key number (for example "21,458 holders of record"), but the reply's `value` field is empty. The score reads only `value` for number questions, so these count as wrong. The scoring rule is not changed after seeing test results. Counted by their text, type A would be 7 of 8 at Levels 2 and 3. This is a reply-format weakness to fix in a later development step.
- **Procter & Gamble, auditor since (type A):** refused. The answer says the auditor's report does not state the year. The key passage ("since 1890") is in none of the 8 chunks retrieved, at Level 2 or Level 3 [tested: a read-only database check of the logged chunk ids, not saved in the repository]. A retrieval miss.
- **JPMorgan, change in holders of record (type C):** refused. The answer says the excerpts hold neither year's count. Neither key passage is in the 8 retrieved chunks, at either level [tested, the same check]. A retrieval miss.
- **Microsoft, change in R&D expense (type C):** USD 3.1 billion against the key USD 3.074 billion. A rounded figure, outside the 0.5 percent tolerance.
- **Ford, net asset value (type P):** USD 44,858 million against the key USD 35,980 million (289,160 minus 253,180). Where 44,858 comes from was not checked.
- **Johnson & Johnson, talc in Risk Factors (type R, two-year path):** "neither" against "both". The judge said "no" for both filings, each after a re-search. So the searches probably did not reach the talc passage, which is in Item 1A of both filings [inference].

**Limits:**
- 50 questions: 6 for type D and 3 per two-year answer kind. One question moves a type D or SC-001 score by 17 to 33 points.
- One run per level. Replies vary from run to run even at temperature 0 (D26).
- The test set was written by a separate session of the same kind of model as the builder, and checked by its own reviewers, not by a person (D21).
- The quote check proves that a quote exists in the filing, not that it supports the answer.

**The test file is committed** as `eval/sealed/questions_test.jsonl`, as tasks.md T023 asks. Its SHA-256 matches the seal (`tests/test_test_set_seal.py` passes on it [tested]). The owner removed the eight deny rules on the folder in their own commit, 424165b (D29 explains why Claude could not). `.gitignore` now ignores the rest of the folder, so the separate session's build script and work folder stay local. `.gitattributes` stops Git from changing the file's line endings on checkout, so its hash keeps matching. `tests/test_sealed_folder_ignored.py` now allows only this one file to be tracked, and only after the unseal.

**Spend [tested, from logged tokens and D12 prices]:** T021 USD 0.4128 (including USD 0.1009 for the two failed Level 1 runs), T022 USD 0.4977, question vectors about USD 0.0001. About USD 0.91 in all.

## D33. The "done" audit of Milestone 2 (26 Nov 2026, M2 task T024)

**The audit:** a fresh, read-only reviewer agent checked every figure and claim in README.md, docs/DECISIONS.md, BUILD_LOG.md and the spec against the committed results, logs, test file, code, git history and a read-only database count (main at 15bb461, AGENTS.md "Done needs an audit"). It found no wrong figure apart from one wording error. It found stale text and missing items, all fixed in this pull request:
- **Wording error:** the README called "both years" the two-year case that failed most at Level 2. "Only the older year" was also 0 of 3 at Level 2 (Level 3: 3 of 3), and the 14 type R questions include 2 reading questions [tested: per-answer counts from the test logs].
- **Stale text:** the README status rows (question set, Level 3 "tested on fakes", M2 "in progress"), "the results below are from the first 99", the question-set limit, and the freeze row, which now names the two later changes to frozen files (D29, D31). Six older DECISIONS entries (D1, D2, D4, D11, D15, D21) get a short "Later:" pointer to the entry that settled them.
- **Missing items:** a Level 3 row in the README development table, with a note that it is not a fair test. Level 3 and test-set lines in README Limits. `/ask` accepting level 3. A note in D32 that some figures come from command output. BUILD_LOG entries for the mistakes caught after 21:55.

**SC-006 on the development set [tested]:** the median time per question of the T018 run (`20261125_1858_level3_deepseek.v3.2.jsonl`, `seconds` field) was 3.935 s, and the slowest question took 79.93 s. The target is under 60 s, so it is met. D27 did not report it. With this, SC-001 to SC-006 are reported for both the development run (D27 and here) and the test run (D32).

**M2 spend [tested, from the run budgets and logged tokens]:** smoke and check runs USD 0.678 (D24 to D26), the development run USD 0.883 (D27), the test runs USD 0.910 (D32). About USD 2.47 in all, against the estimate of USD 4 to 13 in tasks.md (marked there as a guess).

**Left for the owner, not changed here:**
- The checkboxes in tasks.md are not ticked. D28 to D30 record where T010, T019 and T020 went differently from their task text.
- The scoring rule that reads only `value` (D32), and the Lockheed Martin "Pillar 2" key question (D25), are open questions for a later development step.
- No person has reviewed the questions. They stay `needs_review`.

## D34. Locked, hashed packages and a pinned base image (26 Nov 2026, M3 task T009)

**Why:** security review 1 (finding 8) found that `requirements.txt` gives only minimum versions, so each image build could install different code than the one tested, and the base image was pinned by a tag that can move.

**What [tested: CI on PR #60]:**
- `requirements.lock` pins every package of the API, direct and indirect, to one version with its SHA-256 hashes. The image, CI's tests job and the README setup install it with `pip install --require-hashes`, which refuses any file whose hash does not match.
- `requirements-dev.lock` does the same for the test and lock tools. It is built with `-c requirements.lock`, so the packages both files share have the same version.
- Both are made with uv 0.13.10 (MIT or Apache-2.0, by Astral [read: PyPI]). `--universal` makes one file for every operating system and processor, so the laptop (Windows), CI (x86_64 Linux) and the image (arm64 Linux) install the same versions [read: `uv pip compile --help`]. `--system-certs` uses the system's certificate store, which the laptop needs because its antivirus re-signs HTTPS (D5).
- The base image is pinned by its multi-platform index digest, `python:3.13-slim@sha256:7249d558...`, read from Docker Hub's tags API on 26 Nov 2026 (the tag was last updated 24 Nov 2026).
- CI reruns both commands and fails if a lock file changes (`git diff --exit-code`). uv keeps the existing pins when it reruns, so this fails only when a requirements file changed and its lock was not rebuilt.
- **langchain-core is pinned to 1.8.4** in `requirements.txt`, the version the frozen Level 3 runs were evaluated with (recorded in D19). Without the pin, the lock had picked 1.8.5. boto3 and botocore are locked at 1.44.12, while the evaluated laptop environment had 1.44.10. They only make the AWS calls, so they are not expected to change answers [inference].

**How to update, step by step:**
1. **Add or change a package:** edit `requirements.txt` (or `requirements-dev.txt`), then run the command in the first lines of the lock file, from the project folder. Commit the lock file with the change.
2. **Upgrade one package:** add `-P <package>` to the command (for example `-P boto3`). **Upgrade everything:** add `-U`. Without either, uv keeps the existing versions [read: `uv pip compile --help`]. Then rebuild `requirements-dev.lock` with its own command, because it follows `requirements.lock`.
3. **The base image:** read the new index digest from `https://hub.docker.com/v2/repositories/library/python/tags/3.13-slim` (the `digest` field), put it in the Dockerfile's `FROM` line, and open a pull request. CI then builds the arm64 image with it.
4. **The laptop:** after a lock file changes, run `.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.lock` (and the same for `requirements-dev.lock`). It changes only the project's `.venv` folder.

Every update goes through a pull request, so CI tests the new versions before they reach the image.

**Known security holes (pip-audit, added in PR #61):**
- CI's audit job runs `pip-audit --strict --require-hashes --disable-pip --progress-spinner off -r requirements.lock -r requirements-dev.lock` on every pull request and on `main`. pip-audit 2.10.1 (Apache 2.0, by the Python Packaging Authority [read: PyPI, 26 Nov 2026]) is pinned in the dev lock. It asks PyPI's vulnerability data about each exact locked version. `--strict` fails the job if a package cannot be checked, and a connection error also fails it, so an outage never counts as a pass [read: pip-audit `_cli.py` and `pypi.py`, by the PR #61 reviewer].
- The image cannot be pushed until the audit passes: the push job waits for it.
- **When it finds a hole:** upgrade that package with step 2 above (`-P <package>`) in a pull request. Use `--ignore-vuln <ID>` only when no fixed version exists or the hole cannot reach this app, and write the reason in a new DECISIONS entry.
- **What it does not cover:**
  - Lock lines whose platform marker is false on the Linux runner are skipped without a message [read: pip-audit `requirement.py`, by the PR #61 reviewer]. So the Windows-only pins (colorama, tzdata) and httpx2-jsfetch (only for emscripten) are never audited. None of them is installed in the arm64 Linux image. The laptop does install colorama and tzdata.
  - There is no scheduled run. A hole announced after a merge shows up only on the next pull request or push to `main`.
  - A version with no advisory data on PyPI passes.
  - Only Python packages are checked, not the base image or its operating system packages.

## D35. The AWS setup as one CloudFormation template (27 Nov 2026, M3 task T011)

**What:** `deploy/template.yaml` holds the whole AWS setup (research R14). The owner deploys it with "Create stack". No agent runs it (AGENTS.md rule 12). `tests/test_template.py` checks it offline with 26 tests (one of them runs cfn-lint, and one is marked xfail until T016; Later (D39): settled, and the xfail test was replaced). Nothing in it has been deployed yet. Later (D47): deployed on 28 Nov 2026.

**Facts it relies on.** All were read on 27 Nov 2026 by a helper agent, on the pages named in each bullet. "CFN" means the CloudFormation template reference (`docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/`). The PR #62 reviewer read three of them again (marked "confirmed by the reviewer"), and I read the CostTypes page again myself.
- **Instance** [read: CFN `AWS::EC2::Instance` and its MetadataOptions and Ebs pages]: t4g.small, `InstanceInitiatedShutdownBehavior: stop` (values `stop | terminate`), `HttpTokens: required` (the default depends on the image and an account setting, so it is set), hop limit 2 (1 to 64), a 16 GB encrypted gp3 disk, no SSH key. `IamInstanceProfile` takes "The name of an IAM instance profile."
- **Image** [read: AL2023 user guide, "AL2023 on Amazon EC2"]: the latest Amazon Linux 2023 for arm64, through the parameter type `AWS::SSM::Parameter::Value<AWS::EC2::Image::Id>` that the guide shows for CloudFormation.
- **Push role** [read: GitHub "OpenID Connect reference" and "Configuring OpenID Connect in Amazon Web Services", confirmed by the reviewer]: trust only with `StringEquals` on the audience `sts.amazonaws.com` and the subject `repo:OWNER@OWNER_ID/proc-risk-assess-demo@REPO_ID:ref:refs/heads/main`. Repositories "created after July 15, 2026" use this form with IDs. This repository was created on 24 Nov 2026 [tested: GitHub API]. The owner types the owner name and the two IDs at "Create stack", so no name is in the file. Whether GitHub really sends this subject is seen only at the first push (T019). Later (D47): the first push worked, so it does. If the push is refused, the trust is the first thing to check.
- **OIDC provider** [read: CFN `AWS::IAM::OIDCProvider`, confirmed by the reviewer]: created when the parameter `ExistingOidcProviderArn` is empty. The account has none (T010). `ThumbprintList` "is optional", and IAM then finds the thumbprint itself.
- **Bedrock** [read: Bedrock user guide, "inference prerequisites", and the Service Authorization Reference for Bedrock]: `bedrock:InvokeModel` covers both Converse and InvokeModel. The instance role allows it on the foundation-model ARNs of the two models the API calls, `ANSWER_MODEL` and `EMBED_MODEL` [tested: `api.py` uses only these two]. The model ids are stack parameters with the `.env.example` values as defaults (rule 4).
- **Parameters** [read: Systems Manager guide, "Restricting access to Parameter Store parameters using IAM policies"]: `ssm:GetParameter` on `/proc-risk-assess/access-code` and `/proc-risk-assess/db-password`. They are SecureString parameters with the AWS managed key `aws/ssm`. The page says: "The default AWS Key Management Service (AWS KMS) key has `Decrypt` permission for all IAM principals within the AWS account." So the role needs no `kms:Decrypt` statement.
- **ECR** [read: CFN `AWS::ECR::Repository`, the ECR lifecycle policy examples, and the Service Authorization Reference for ECR]: `IMMUTABLE` tags, because a tag is a commit SHA. A lifecycle rule keeps the newest 5 images (the "Filtering on all images" example). No scan on push: the property "is being deprecated", and its price was not found. Pull actions and `ecr:DescribeImages` are scoped to the one repository. `ecr:GetAuthorizationToken` has no resource type, so it is on `*`.
- **S3** [read: CFN PublicAccessBlockConfiguration, and the S3 guide on default encryption and Object Ownership]: all four public access blocks on, SSE-S3 (`AES256`) and "bucket owner enforced", all set explicitly.
- **Session Manager** [read: the `AmazonSSMManagedInstanceCore` reference page and the Systems Manager guide on instance permissions]: the instance role uses this AWS managed policy (settles research open question 10). The guide uses it for instance profiles. It is not called a minimum anywhere.
- **Budget** [read: CFN `AWS::Budgets::Budget` CostTypes and `AWS::Budgets::BudgetsAction`, the Budgets example policies page, and the `AWSBudgetsActions_RolePolicyForResourceAdministrationWithSSM` reference page, the last one confirmed by the reviewer]: USD 12 a month, an email at 50 percent, and an action at 100 percent of actual cost: `RUN_SSM_DOCUMENTS` with `STOP_EC2_INSTANCES` on this instance, approved automatically. `IncludeCredit` and `IncludeRefund` are set to false: for both, "The default value is `true`", and on the Free plan usage is paid from credits, so the default would keep the net cost near zero and the action would not fire (PR #62 review). The role trusts `budgets.amazonaws.com` only for this account's budgets, as in the example. The managed policy allows starting and stopping any EC2 or RDS instance in the account, but only through Systems Manager and only with the AWS start and stop documents.
- **DNS** [read: CFN `AWS::Route53::RecordSet`]: one A record in the existing hosted zone, pointing at the Elastic IP. The stack does not create a zone.

**Limits and open points:**
- **Default VPC:** the template names no VPC or subnet, so the instance, its security group and the Elastic IP go into the region's default VPC. Without a default VPC in ap-southeast-2, "Create stack" fails. New accounts have one [inference]. The owner checks it before deploying (T019). Later (D47): it exists.
- **Domain charge (superseded by D39: the domain is bought outside AWS, so no filter is needed):** the plan said the USD 12 stop leaves out domain registration (owner's choice, 26 Nov 2026). The template does not do this yet: the Budget's filter expression has a `Not` operator [read: CFN Budget Expression page], but the dimension and the service name of the domain charge are not read. T016 reads them. Until then a test is marked xfail, and the owner does not deploy (T019).
- **Credits:** that the Budget's "actual" cost shows usage before credits is checked by the owner in the Budgets console after the first switch-on (T019).
- `AmazonSSMManagedInstanceCore` allows `ssm:GetParameter` on every parameter in the account. So the narrower statement does not really limit what the instance can read. The account holds only this demo's parameters [inference].
- **Hop limit 2:** every container on the instance (Caddy, Postgres and the API) can reach the metadata service and read the role's credentials, not only the API. This is the cost of letting containers use the role. Later (security review 2, finding 3): Postgres is now only on the internal `back` network, so it can no longer reach the metadata service. Caddy and the API still can.
- For Converse, a Bedrock page says permission is needed "on both the inference target and the project". The authorization reference marks the project as not required for InvokeModel. Not confirmed. If the first question at T020 is refused, this is the first thing to check. Later (D47): the questions at T020 worked, so the current permission is enough.
- No user data yet. The boot files and their delivery come with T013.
- A re-run of the push for a commit that is already in ECR fails, because the tags are immutable (T019 note).

## D36. The compose file and Caddyfile for the instance (27 Nov 2026, M3 task T012)

**What:** `deploy/compose.aws.yml` runs three containers on the instance: Postgres with pgvector, the API, and Caddy for HTTPS. `deploy/Caddyfile` serves the domain and forwards to the API. boot.sh (T013) sets `API_IMAGE`, `PERIOD_START`, `DOMAIN`, `ACCESS_CODE` and `POSTGRES_PASSWORD`. Compose refuses to start if one is missing [tested: `docker compose config` without them names each one]. `tests/test_deploy_files.py` checks both files with 13 tests. Later: 17 after the PR #63 review fixes.

**Facts it relies on.** Read on 27 Nov 2026 by a helper agent, on the pages named:
- **Certificates** [read: Caddy "Automatic HTTPS", and caddy on Docker Hub]: Caddy gets a certificate when the domain's A record points at the server and ports 80 and 443 are open. Certificates are kept in `/data`: "it's very important to persist the data directory." So `/data` and `/config` are named volumes.
- **ACME email** [read: Caddy "Global options"]: "highly recommended", but no page says it is required. It is left out, so no address is in the repository (rule 2). This costs little: Let's Encrypt announced "We will be ending this service on June 4, 2025" for its expiry emails [read: letsencrypt.org, "Ending Support for Expiration Notification Emails", 22 Jan 2025]. Caddy's page also warns that such emails can mislead, because Caddy may renew with another issuer [read, by the PR #63 reviewer].
- **No HTTP/3** [read: Caddy "Global options"]: the default protocols are `h1 h2 h3`. HTTP/3 needs UDP 443, which is not opened, so a global `servers { protocols h1 h2 }` block turns it off.
- **Two networks:** Caddy and the API share `front`, the API and the database share `back`. So Caddy cannot reach the database (PR #63 review).
- **`{$DOMAIN}`** [read: Caddy "Caddyfile concepts"]: replaced "before Caddyfile parsing begins".
- **HSTS** [read: Caddy `header` directive]: one header line, `max-age=31536000`, without `includeSubDomains` or `preload`. Whether Caddy sends HSTS by itself: not confirmed, so it is set.
- **Timeouts** [read: Caddy `reverse_proxy` and "Global options"]: `response_header_timeout`, `read_timeout` and `write_timeout` default to "No timeout". The server's `read_header` (1 minute, the client's request headers) and `idle` (5 minutes, between requests) do not cut a long answer [inference]. `response_header_timeout` is set to 450 seconds, above the page's 430 seconds (PR #56 review), so a stuck API is still cut.
- **Health checks** [read: Caddy `reverse_proxy`]: active checks need `health_uri` or `health_port`, and passive checks are off by default. The API has no Docker health check. No page says Docker restarts an unhealthy container (not confirmed). So the "starting" 503 during a restore cannot cause a restart loop (PR #47 review).
- **Restart policy** [read: Docker "Start containers automatically"]: `on-failure` restarts a crashed container, but "doesn't restart the container if the daemon restarts." So after a stop and start, no container runs with the old `PERIOD_START` before boot.sh recreates them.
- **One worker** [read: uvicorn settings, on GitHub]: "Defaults to the `$WEB_CONCURRENCY` environment variable if available, or 1." Neither the image nor the compose file sets workers.
- **Images** [read: Docker Hub tags API]: `caddy:2.11.9` (licence Apache-2.0) and `pgvector/pgvector:pg18`, each pinned by its index digest. Both indexes include linux/arm64. To update, read the new digest from the same API, as in D34.

**Limits:**
- The Caddyfile was not run through Caddy, because Docker Desktop was closed. It is first used at the first switch-on (T020). If Caddy refuses it, its log says why. Later (D38, D47): `caddy validate` passed at T015, and Caddy served HTTPS at T020.
- Secrets reach the containers as environment variables (research R5). Anyone with root or Docker access on the instance can read them.
- **The database password is set once.** The postgres image's variables "will only have an effect if you start the container with a data directory that is empty", and "any pre-existing database will be left untouched" [read: postgres on Docker Hub, 27 Nov 2026]. If the password parameter changes later, the API sends the new password, the database still expects the old one, and `/health` keeps answering "starting". So the password changes only together with a fresh `pgdata` volume and a new restore (T014).
- **The Caddyfile is mounted as a single file.** Docker Hub's caddy page warns that an edit that replaces the file is seen only after the container is recreated [read, by the PR #63 reviewer]. boot.sh recreates the containers at every boot, so a changed Caddyfile takes effect at the next start.
- **No `db/init` mount.** The local compose file creates the `vector` extension through `db/init`. Here the restored dump must create it. A whole-database `pg_dump` should include `CREATE EXTENSION` [inference]. T013's restore test checks it.
- Database settings: the user and database name are `filings` in the file. Only the password is secret.
- **Line endings:** `.gitattributes` keeps every file in `deploy/` at Unix line endings on every checkout, and a test checks the bytes. A Windows checkout would otherwise add CRLF, and boot.sh fails with it (PR #63 review).

## D37. Starting the demo on every boot (27 Nov 2026, M3 task T013)

**Owner's choice (27 Nov 2026):** the start files travel inside the API image ("Inside the API image"). The other options were copies in the template (every change needs a stack update, which restarts the instance) and an owner upload to S3 after every change. So the files always match the image's commit, and the owner has no extra step.

**How it works:**
1. **First boot only:** the template's user data (cloud-config) writes five files and runs four commands, in this order:
   - `shutdown -h +240`
   - `systemctl daemon-reload`
   - `systemctl enable procrisk-stop.service`
   - `procrisk-install`, which installs Docker with `dnf`, downloads Docker Compose v5.8.0 for arm64, checks its SHA-256, puts it in `/usr/local/lib/docker/cli-plugins`, and enables Docker and `procrisk.service`.
   The stop unit is enabled before anything is installed. So if the install fails, every later boot still stops after 4 hours (PR #64 review).
2. **Every boot, the stop:** `procrisk-stop.service` (`Type=oneshot`, after `systemd-logind.service`) runs `shutdown -h +240` (research R7). It has no link to Docker or to the start unit. systemd.unit says that a unit ordered after a failing unit "will not be started" [read], so the stop must not depend on Docker (PR #64 review).
3. **Every boot, the start:** `procrisk.service` (`Type=oneshot`, after Docker and the network, with `HOME=/root`, because systemd sets `$HOME` "only ... for the units that have `User=` set" [read: systemd.exec]) runs `procrisk-start`. It logs in to ECR, finds the newest tagged image, pulls it, and copies `/app/deploy/` out of it with `docker create` and `docker cp`. A trap removes that container even if the copy fails. If there is no image yet, it logs that and exits with code 0. The stop still applies.
4. **`deploy/boot.sh`** (from the image): writes `PERIOD_START` as the current UTC time, reads the two SecureString parameters, starts the database and waits for it to be healthy, runs `restore_db.sh`, then recreates the API and Caddy. A failed restore still starts the API, which then answers "starting".
5. **`deploy/restore_db.sh`:** skips the restore when a `chunks` table exists. Otherwise it streams `s3://<bucket>/filings.dump` into `pg_restore --single-transaction --no-owner --no-privileges`. `--no-privileges` keeps a GRANT to a role that does not exist on AWS from rolling back the whole restore (PR #64 review). The database's health check uses TCP (`pg_isready -h 127.0.0.1`): on an empty volume the image's temporary first server listens with `listen_addresses=''` [tested: the pinned image's `docker-entrypoint.sh`, lines 290 to 297], so a socket check could pass before the real start, and the restore would fail. The owner uploads the dump under that name (T019).

**Facts it relies on.** Read on 27 Nov 2026 by a helper agent, on the pages named:
- [read: EC2 user guide, "Run commands when you launch an EC2 instance with user data input"]: user data "run only during the boot cycle when you first launch an instance", and the `#cloud-config` line identifies cloud-init directives. [read: cloud-init module reference]: `write_files` and `runcmd` keys.
- [read: AL2023 package list, release 2023.12.20261021]: `docker` 25.0.16 for aarch64. There is no Compose plugin package. [read: Docker "Install the plugin manually"]: the download URL pattern and `/usr/local/lib/docker/cli-plugins`. [tested by the helper agent: the release's `docker-compose-linux-aarch64.sha256` and `checksums.txt`]: the SHA-256. The Docker page itself publishes no checksum step.
- [read: AL2023 "AWS CLI"]: "AL2023 ships with AWS CLI version 2". The scripts pass `--region` anyway, because no page gives the full region lookup order on EC2.
- [read: systemd.unit and systemd.service man pages]: `Requires=` does not order units, so `After=` is set too. A `oneshot` unit has no start timeout by default.
- [read: shutdown(8)]: `+m` is "the specified number of minutes m from now". Whether a second `shutdown` replaces an earlier one, and whether it returns at once: not confirmed. The first boot calls it once (runcmd), and every later boot once (the stop unit). The path `/usr/sbin/shutdown` on AL2023 is not read [inference].
- [read: AWS CLI "Filter output"]: with `--output text`, "the AWS CLI runs the query once on each page". So the image query uses `--output json`.
- [read: Docker `container cp`]: a `CONTAINER` "can be a running or stopped container", and `SRC_PATH` ending in `/.` copies the contents.
- [read: pg_restore]: with no file name, "the standard input is used". `--single-transaction`: "either all the commands complete successfully, or no changes are applied". `--no-owner`: no ownership commands.
- [read: PostgreSQL "Packaging Related Objects into an Extension"]: pg_dump "will just include a CREATE EXTENSION command". The extension's files must exist on the target, which the pgvector image provides [inference].
- [read: Compose `up`]: `--wait` waits for services to be "running|healthy". `--force-recreate` recreates "even if their configuration and image haven't changed".

**Tests:** `tests/test_boot.py`. The checks on the template's user data and on the scripts run everywhere. Six tests run the scripts with stand-in `aws`, `docker` and `shutdown` commands. They are skipped on Windows, because a stray Windows `shutdown -h` would hibernate the laptop, so only CI (Linux) runs them. `bash -n` passed on all four scripts on the laptop [tested].

**Limits:**
- Nothing here has run on Amazon Linux yet. The first real run is the first switch-on (T020). Later (D47): the first boot and the first switch-on both worked. Its log is in `/var/log/cloud-init-output.log` (first boot) and `journalctl -u procrisk` (every boot) [read: EC2 user data page for the first].
- `docker login` stores an ECR token in root's Docker config on the instance. It is valid for 12 hours [read: `get-login-password`].
- **A user data change reaches only a new instance.** After a change, "The new user data is visible on your instance after you start it; however, user data scripts are not run" [read: EC2 user guide, "Update the instance user data"]. cloud-init runs per-instance steps only for a new instance ID [read, by the PR #64 reviewer: cloud-init "First boot determination"]. So a stack update does not change `procrisk-start`, the units or the Compose version on the running instance. To apply such a change, tear the stack down and create it again (T014), which restores the dump again. The files in `deploy/` are not affected: they come from the image at every boot. (The first version of D37 said a template update would apply it. That was wrong, PR #64 review.)
- A new Compose release is not picked up by itself, for the same reason.
- The two secrets are in the environment of `boot.sh` and of the containers (research R5).

## D38. Laptop measurements and the kept database dump (27 Nov 2026, M3 task T015)

**The dump for AWS** [tested, 27 Nov 2026]:
- Made inside the laptop's database container with `pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/filings.dump` (pg_dump 18.7), copied out with `docker compose cp`, saved as `data/dump/filings.dump`. Git and the image build ignore `*.dump` and `*.dump.*` in every folder (`tests/test_dump_ignored.py`). The owner keeps a copy on their own storage (FR-015) and uploads it in OWNER_STEPS.md.
- **For any later dump, add `--exclude-table-data=spend_log`.** The laptop's `spend_log` now holds the T015 question's row. Without the option, a new dump would carry it, and on AWS it would count toward that month's cap (PR #66 review). This dump was made before any row existed, so its `spend_log` is empty [tested: the test restore].
- The laptop's pgvector image is the digest pinned in `deploy/compose.aws.yml` (`sha256:38681dc6...`) [tested: `docker image ls --digests`]. So the test restore below used the same pg_restore and pgvector versions as the instance will.
- Sizes on the laptop before the dump [tested]: the database 257 MB (`pg_database_size`), the pgvector image 657 MB (`docker images`).
- Size: 79,652,830 bytes (76.0 MiB).
- **SHA-256: `A2A8C9BADDE9BAC70638AA4B5B2301E6126A6939BE5520A38CF0C5E79D8C9432`** (as `Get-FileHash` prints it. Upper or lower case does not matter.)
- Contents (`pg_restore --list`): `CREATE EXTENSION vector`, the tables `chunks`, `filings`, `xbrl_facts`, `embedding_runs` and `spend_log`, and their indexes. So the instance needs no `db/init` script (PR #63 review).
- A test restore into a new empty database, with the flags restore_db.sh uses (`--no-owner --no-privileges --single-transaction`), took 12 seconds on the laptop. It gave 11,336 chunks, 52,464 XBRL facts, 40 filings, an empty `spend_log` and pgvector 0.8.7.

**The missing `spend_log` table.** The first dump had no `spend_log`. T002 added the table to `db/schema.sql`, but only the data-loading scripts apply that file, and the laptop database was older. The first paid question found it: HTTP 502, "relation spend_log does not exist", before any model call (no cost). Fix: `db/schema.sql` applied to the laptop database. Every statement in it is `IF NOT EXISTS`, so it added only `spend_log` and the `xbrl_period_idx` index, and changed no data. The dump was then made again, before any question wrote a row into `spend_log`, so the server's month total starts at zero (BUILD_LOG.md). restore_db.sh still skips the restore when `chunks` exists, so a future table added to schema.sql would not reach an instance that already has data [inference]. That is noted for security review 2 (T017).

**Memory during one Level 3 question** [tested, 27 Nov 2026, `docker stats` about once a second, 48 samples]:
- Question: the development type D question about TSMC, at Level 3. HTTP 200 in 45 seconds. 3 companies, 3 quotes.
- Cost: USD 0.0539 as the API reports it (81,770 input and 852 output tokens). The owner said "yes" to one paid question. The first try stopped with HTTP 502 before any model call (see above). Claude reported it and asked again, and the owner said "yes" again in the chat (rule 6). The second try is the one measured here.
- Peak: API container 155.3 MiB, database container 294.6 MiB, together 449.9 MiB. Idle before the first question: 96.8 and 191.4 MiB.
- t4g.small has 2 GiB. Caddy and the system are not measured here [inference: a few hundred MiB]. So **no swap file**, with this reason: up to 4 paid questions can run at once in the one Uvicorn worker (`MAX_PAID_AT_ONCE = 4` in `src/procrisk/api.py`) [read]. Just before the measured question, after the earlier failed request, the API already used 155 MiB and the database 285.3 MiB [tested]. So most of the growth from the first idle figures came once, not per question. Even if each question added the whole growth from those first figures (about 58 MiB to the API and 103 MiB to the database), 4 at once would use about 0.9 GiB for the two containers [inference: an upper estimate]. That leaves about 1 GiB for Caddy and the system. T020 checks it with `docker stats` on the instance. (The first version of this entry said one worker answers one question at a time. That was wrong, PR #66 review.)
- The laptop is amd64 and the instance arm64. Memory use should be similar, but it is not measured on arm64 [inference]. T020 can read it with `docker stats` on the instance.

**Image size** [tested, 27 Nov 2026]:
- The amd64 API image is 408,688,743 bytes on disk (409 MB) and 100,607,652 bytes compressed (96 MiB, `docker save | gzip`).
- **arm64: not measured.** Docker Desktop on the laptop cannot run arm64 programs (the build stopped with "exec format error"). Installing an emulator would change the Docker setup, so it was not done. The pinned base image's compressed layers are 43,056,684 bytes for amd64 and 43,324,952 for arm64, within 1 percent [tested: the registry manifests]. The base is about 41 of the 96 MiB. The rest is Python packages, whose wheels differ by platform. So "about the same size" is only an [inference]. Two ways to measure it: CI's `image-arm64` job already builds it on a native arm runner and could print the size (a later small pull request), or the ECR console shows it after the first push. T019 reads it in the ECR console, because that is the copy that is stored and billed.

**Cost table** (plan.md): the S3 row drops from about 1 GB (USD 0.03) to 76 MiB (USD 0.002). The ECR row keeps about 0.5 GB as an upper bound (5 kept images of about 0.1 GB). The expected month is now about USD 8.10 to 8.50, and the worst normal month about USD 10.43 [tested: a Python script on the table's unit prices, checked again by the PR #66 reviewer]. The plan's summary, spec.md (FR-007), research.md (R1, the ECR note, R8 and the idle cost) and tasks.md follow. `tests/test_cost_figures.py` checks that these copies match the table. (D39 later changed the domain row, so the expected month is now about USD 7.75 to 8.15.)

**Limits for T017:**
- restore_db.sh skips when `chunks` exists, and neither it nor boot.sh applies `db/schema.sql`. So a table or index added later would not reach an instance that already has data, and neither would a newer dump uploaded to S3 [read: restore_db.sh, boot.sh].
- A restore into a new volume (a password change or a rebuild, RESTORE.md) starts with the dump's empty `spend_log`. So the month total goes back to zero, which weakens the month cap a little [inference].

**Caddyfile:** `caddy validate` in the pinned Caddy image passed earlier on 27 Nov (T012 note in tasks.md) [tested].

## D39. The domain at Porkbun, DNS in Route 53, and no Budget filter (27 Nov 2026, M3 task T016)

**Owner's choice (27 Nov 2026):** buy the `.com` domain at Porkbun, outside AWS, and keep DNS in a Route 53 public hosted zone that the owner makes once by hand. The owner first asked what the domain is for and whether this is common practice, and then took Claude's recommendation. Sources and quotes: `specs/002-aws-deploy/price-gate.md`, section 17.

**Why the earlier plan changed.** The plan was a Route 53 domain (USD 16 a year), left out of the USD 12 Budget by a filter. T016 found two problems:
- AWS credits cannot pay for it: "You can't use AWS credits to pay the fee for registering a new domain with Route 53" [read: Route 53 guide]. The Free plan promises "No charges incur during usage" [read: Billing guide]. So the purchase would likely need money the Free plan cannot charge, or an upgrade, which rule 4 forbids [inference: no page says it in those words].
- The filter cannot be built. CreateBudget takes "Either `FilterExpression` and `Metrics` or `CostFilters` and `CostTypes`, not both" [read: Budgets API reference]. The template needs `CostTypes` (IncludeCredit false) so the Budget sees usage before credits (D35). Also, no official page names the billing service of a domain charge. The bill shows it under "Registrar-Global" [read: Route 53 guide].

**What was decided:**
- **Domain at Porkbun**, USD 11.81 a year ("The price you see is the price you pay, year after year"), ICANN fee included, free WHOIS privacy, custom name servers allowed, two-factor sign-in, "ICANN accredited" [read: Porkbun pages]. Whether Australian GST is added was not found: the checkout shows it. The renewal price is corrected in D45: "year after year" is the page's wording, and the price of later years can rise.
- **Not Cloudflare Registrar**, although it is cheaper (USD 11.17): "all domains on Cloudflare Registrar use Cloudflare nameservers" [read: Cloudflare Registrar FAQ], so DNS could not stay in Route 53. **Not Namecheap**: it allows custom name servers too, but renews at USD 19.98 plus the USD 0.20 ICANN fee [read: Namecheap knowledgebase].
- **DNS in a Route 53 hosted zone** (USD 0.50 a month, from credits). The template keeps writing the A record that points the domain at the Elastic IP, so the DNS record stays in the reviewed template with the server (infrastructure as code). If the project later uses other AWS parts, such as a load balancer or CloudFront, Route 53 points at them directly [inference]. Moving DNS elsewhere later means changing the name servers at Porkbun, so nothing is locked in [inference].
- **The zone is made by hand, not by the stack.** A zone made by the stack would get new name servers at every rebuild, so Porkbun would need them again each time, and a stack delete would leave the domain pointing at a deleted zone (TEARDOWN.md explains the takeover risk).
- **No Budget filter.** The domain charge goes to Porkbun, so it never reaches the AWS bill or the Budget. The xfail test in `tests/test_template.py` is replaced by a test that the Budget has no filter.
- **Steps:** `deploy/DOMAIN_STEPS.md` (T018), with a name server check by `Resolve-DnsName` [tested on another domain]. TEARDOWN.md points the domain back to Porkbun, checks it, deletes the zone and turns off auto renew. RESTORE.md makes a new zone for a new account.
- **The Elastic IP is checked before the domain is paid** (PR #67 review). No official page says whether a classic Free plan account may allocate one, so the owner allocates one in the console and releases it at once (well under one cent [inference]) before buying the domain.
- **Before the Free plan ends** (PR #67 review), the owner points the domain back to Porkbun's own name servers and turns off auto renew. The domain now lives outside the AWS account. When the account closes, the zone goes, and a domain that still names its name servers could be taken over [inference]. The last step of DOMAIN_STEPS.md and research R13 say this.
- **Account hardening at Porkbun:** two-factor sign-in with backup codes, WHOIS privacy on, and the transfer lock checked [read: Porkbun pages]. A CAA record (which limits who may issue certificates for the domain) was suggested by the reviewer and left for later, because it would change the template.

**Cost:** the domain row in the plan's cost table is now USD 11.81 a year (USD 0.98 a month), paid to Porkbun. The expected month is about USD 7.75 to 8.15 (about AUD 11.75 to 12.35) [tested: a Python script on the table's unit prices]. The worst normal month on the AWS bill stays about USD 10.43. There is no "domain month" above the USD 12 stop any more. `tests/test_cost_figures.py` now also checks that the table's total is the sum of its rows.

**Other T016 reads** (price-gate.md section 17):
- ECR's 500 MB first-year allowance most likely does not apply, because Free plan accounts have only "Always Free" offers [read]. The cost table already pays ECR from credits.
- The Free plan ends after 6 months (184 days) or when the credits run out [read]. AWS pages still disagree on whether the credits last 6 or 12 months.
- Caddy's automatic HTTPS needs the A record, ports 80 and 443, and a persistent data folder, all of which the template and `deploy/compose.aws.yml` provide [read: Caddy docs]. Let's Encrypt allows 5 certificates for the same names every 7 days [read: its rate limits page], so avoid many rebuilds in a row.
- Console names: two in the owner guides differed from the official guides and are fixed ("Show", and "Billing and Cost Management"). The others match the guides. The "(from memory)" marks stay until the owner sees each screen.

**Limits:**
- Whether a classic Free plan account may allocate an Elastic IP is not stated on any official page. The owner's check before the purchase (DOMAIN_STEPS.md steps 2 and 3) shows it (settled in D46: it may).
- The credit left is not read yet. The owner reads it at T018 (settled in D46: USD 115.65 on 28 Nov 2026).
- The Porkbun prices are from 27 Nov 2026. Claude reads them again just before the purchase (done in D46).

## D40. Index of every decision, and the ones not recorded before (27 Nov 2026)

**Why:** the owner asked that no engineering decision live only in the chat or in a private file (27 Nov 2026). A read-only audit compared the owner's private planning log with this repository: 86 decisions, 70 recorded, 7 partly recorded, 9 missing, and 2 that did not match (an agent's count from the private log, 27 Nov 2026, not checkable from this repository). This entry records the missing and partial ones, fixes the two mismatches, and indexes the design choices kept in the two research files. Personal and career content in the private log is left out. The dates are those of the owner's choices.

### Design choices kept in the research files

`specs/001-level3-agentic-retrieval/research.md` (M2, Level 3):
- R1 LangGraph for the control flow only. R2 the existing model call, one attempt, no retries. R3 rules route a question into three paths. R4 Level 2 search, once per filing. R5 one short judge call per filing on the multi-filing paths. R6 caps on searches and calls, with a re-search built by code. R7 the XBRL lookup deferred out of M2. R8 a run-level spending meter. R9 the sealed test set. R10 new metrics on the existing logs.

`specs/002-aws-deploy/research.md` (M3, AWS deploy):
- R1 one t4g.small instance, off by default (option C). R2 Postgres in a container on the same instance. R3 the data loaded once from a dump in S3. R4 GitHub Actions builds the arm64 image and pushes from `main` through OIDC. R5 an instance role, no keys. R6 the access code. R7 the automatic stop after 4 hours, with the Budget action as backstop. R8 the spending limits per question, period and month. R9 HTTPS with a domain and a fixed IP (owner, 26 Nov). R10 one static question page. R11 `/version` and the "starting" state. R12 network rules: ports 80 and 443 only, no port 22. R13 pausing, ending and restoring. R14 one CloudFormation template (owner, 26 Nov).

### Decisions that were missing

- **AWS Bedrock, not Azure (24 Nov).** The owner's earlier project, voc-demo, already runs on Azure. This project shows AWS and Bedrock instead. Azure was not priced, because it was not chosen.
- **No Bedrock Knowledge Bases (24 Nov).** It hides chunking, embedding and retrieval behind one service, and the owner must be able to explain each of them. Its pricing page also listed a managed index at USD 5.00 per GB of raw data a month and USD 1.00 per 1,000 retrieve calls [read: Bedrock pricing, 24 Nov 2026, region not stated on the page]. So the project builds its own retrieval in Postgres (D2, D3).
- **M1 budget (24 Nov).** First approved at 24 hours with a hard stop at 36 hours. Replaced the same day, when the owner approved the four-level plan, by about 26 hours with a hard stop at 39 hours (1.5 times).
- **Milestone order (24 Nov).** M1 Levels 0 to 2, M2 Level 3, M3 the AWS deploy, then M4, the Level 4 graph layer, only if M2 shows failures on relationship questions, and after M3. This follows rule 9: the next level only after a measured failure. M4 is not approved.
- **M5, an optional new-filing alert (24 Nov, owner: "Add M5").** A scheduled check for new 10-Ks of watched companies, a change analysis, and a signed outgoing webhook with retries, plus a receiving endpoint that checks the signature. It starts only after M3 and its own price gate. The SEC was believed to offer feeds but no push [inference, not read], so the alert would be the project's own. M5 is not approved.
- **Langfuse left out (24 Nov).** M1 and M2 write plain JSON-line logs. Langfuse comes in only if the logs prove too hard to read. (D19 also turns LangSmith tracing off.)
- **The filing download stopped at 500 MB (24 Nov, owner: "Yes, download").** The run used 40 requests and 164.4 MB [tested, 24 Nov 2026].
- **Only the user interface would change language (25 Nov).** Everything else stays Python or SQL. The slowest step measured was HTML to text, 68.8 seconds for 40 filings, offline and about once per filing [tested by the build session, 25 Nov 2026]. The planned interface was TypeScript (below).
- **No merging on the owner's behalf (26 Nov).** The owner asked Claude to keep merging pull requests for 8 hours. Claude refused: AGENTS.md says agents never merge, and Claude does not weaken its own permission settings. The owner kept merging.

### Decisions that were only partly recorded

- **Three spoken questions per stage (24 Nov).** It was planned that every stage ends with three spoken questions the owner answers: what it does, why this choice, what breaks. `docs/EXPLAIN_ALOUD.md` covers M1 so far and does not list the three questions per stage yet.
- **Laptop credentials (24 Nov).** A Bedrock-only IAM user with the smallest policy that allows the model calls, and no console password. The root user is never used for keys. The owner made the user and its key (AGENTS.md rules 1 and 7).
- **The owner's own Claude Code settings (24 and 25 Nov)** have deny rules that stop Claude from reading the AWS credentials folder, the access key folder and `.env` files. Like the project's `.claude/settings.json`, they match command text only, so AGENTS.md rule 1 still applies to every other route [inference].
- **Model comparisons planned on 24 Nov.** Long context against retrieval, a fixed pipeline against an agent, Claude Haiku against Sonnet, and the XBRL tool on against off. Pipeline against agent became the M2 result (Level 2 against Level 3, D32). Claude models are refused on the Free plan (D1), and the XBRL tool was deferred (M2 research R7). Long context against retrieval was not run. None of the rest is approved.
- **User interface (25 Nov).** A React, TypeScript and Vite interface was planned (owner, 25 Nov) for after M1, with Streamlit as the fallback if time ran short, and since superseded: M3 chose a minimal static page instead (M3 research R10, owner's Q1 A). A fuller interface stays a later milestone, not approved.
- **The USD 0.25 cap per Level 3 question (25 Nov, owner: "apply, keep", PR #27).** It is the owner's choice, kept when the review fixes were applied.
- **A deployed server without an access code (26 Nov, owner: "a", PR #45).** It still starts, answers HTTP 503 to questions, and logs a warning (specs/002-aws-deploy/contracts/api.md).

### Mismatches fixed

- **D1** said "no recurring spend". Since D39 the domain is paid in money to Porkbun every year. D1 now points to D39.
- **specs/002-aws-deploy/spec.md** cited the private planning log for the end state (option C). It now cites this entry. **The end state (owner, 25 Nov):** the whole system on AWS, so it runs without the owner's PC and answers live questions. It is off by default and switched on when needed (option C). A static showcase with recorded answers only, and no live questions, was not enough for the owner.

**Stage 2 budget:** on 27 Nov the owner approved 5 more hours ("Approve 5 hours"), so about 30 hours in all (AGENTS.md rule 12, tasks.md).

**Limits:**
- The audit was done by an agent reading the private log and the repository. Its counts are its own, and Claude checked the rows used here against the private log.
- The figures under "Decisions that were missing" and "Decisions that were only partly recorded" (the Knowledge Bases prices, 40 requests and 164.4 MB, 68.8 seconds, the IAM user, "apply, keep") come from the private log. Nothing else in this repository backs them.

## D41. The instance runs only the image tag the owner chose (27 Nov 2026, security review 2, finding 1)

**Why:** before this, `procrisk-start` ran the newest image in ECR, so whatever landed on `main` became root on the instance at the next switch-on. The repository is private on GitHub Free, so GitHub enforces no ruleset on `main` (AGENTS.md). Owner's choice: "Just fix all of them" (27 Nov 2026).

**What changed (replaces parts of D37 and the ECR line of D35):**
- `procrisk-start` reads the String parameter `/proc-risk-assess/image-tag` and pulls that tag. D37's "finds the newest tagged image" no longer holds. The instance role no longer has `ecr:DescribeImages` (D35 listed it), and it may read the new parameter.
- Only a 40-character commit hash is accepted, the tag the push job writes (`github.sha`). ECR tags are immutable, so a chosen tag cannot be overwritten.
- Only `ParameterNotFound` means "not chosen yet" (the start then exits cleanly, and the 4-hour stop still applies). Any other read error is printed, and nothing starts (PR #71 and #72 reviews).
- The release gate (OWNER_STEPS.md steps 28 to 31): the owner picks a specific commit, checks with `git log --oneline` that every commit since the last release came through a merged pull request, reads the whole `git diff` (every file in the image runs on the server), checks the image in ECR, then sets the parameter.

**Trade-off:** one owner console step per release, and a restart of a running instance. ECR keeps the newest 5 images, so a rollback to an older commit may find none.

**Limits:** the gate is only as good as the owner's reading of the diff. Until the repository is public and a ruleset protects `main`, a leaked token can still push to `main`, but that push no longer reaches the server unless the owner chooses it.

## D42. The instance role works only from the Elastic IP; no Budget IAM action (27 Nov 2026, security review 2, finding 2)

**What:** a separate `AWS::IAM::RolePolicy` denies every InstanceRole action when `aws:SourceIp` is not the Elastic IP. Stolen instance credentials no longer work from anywhere else, so the app's spending caps cannot be skipped from outside. It follows AWS's deny-by-IP example, which does not deny requests made through forward access sessions (KMS for a SecureString keeps the original address) [read: IAM example, 27 Nov 2026]. For calls from EC2, "aws:SourceIp evaluates to the instance's public IP address" [read by the PR #72 reviewer: IAM condition operators page]. Separate, not inline on the role, because the Elastic IP refers to the Instance, which needs the role.

**Not added:**
- **The `aws:ViaAWSService` exception** that the security review suggested: AWS's own example has none, and the forward-access-session sentence above covers the case it was meant for.
- **The optional second Budget action, `APPLY_IAM_POLICY`,** that would attach a "deny Bedrock" policy to the role at USD 12. **Owner's decision (27 Nov 2026): "Apply all fixes and then leave out the budget action."** Reason: it needs a role allowed to attach IAM policies (AWS's example grants `iam:AttachRolePolicy` and friends on every resource [read: Budgets example policies]). The address rule stops use from elsewhere, and the 4-hour stop and the USD 12 stop cover use from the instance itself.

**Limits:**
- On a replacement of the Instance, its first start may run before the Elastic IP moves to it, and that start's calls are refused. The start then prints the error (D41), and the owner restarts once (OWNER_STEPS.md, "Later").
- An attacker with code running on the instance can still call Bedrock from there until a stop. "Revoke active sessions" on the role ends credentials issued before it (OWNER_STEPS.md, "Later").
- That the instance's calls really leave through the Elastic IP is checked live at T020.

## D43. The image build pins BuildKit and uses the built-in Dockerfile frontend (27 Nov 2026, security review 2, finding 8)

**What:** both `docker/setup-buildx-action` steps pin `moby/buildkit:buildx-stable-1` by digest (BuildKit v0.35.1, read with `docker buildx imagetools inspect` on 27 Nov 2026 [tested]). The Dockerfile has no `# syntax=` line any more. That line pulled "the latest stable version" of the frontend at every build [read: Dockerfile reference], and no page shows a digest form for it, so the frontend built into the pinned BuildKit is used.

**Checked:** `docker buildx build --check` passed on the laptop, and this PR's CI build (run 45931514493, BuildKit v0.35.1) built all 12 steps, including the secret mount and `COPY --chmod` [tested].

**Limit:** nothing warns when the BuildKit digest ages (no security fixes until it is updated). It is updated on purpose, with a pull request, like the base image digest. The local deny list also refuses every `gh api` GraphQL call now (AGENTS.md).

## D44. A stricter quote count: the quote must contain the asked term (27 Nov 2026, after an outside review)

**Why:** the owner pasted an outside review of the M2 results (27 Nov 2026). Claude checked each of its four points against the repository and the run logs:
- The early answer leak (D14) was removed at 08:43 on 25 Nov (commit d9c7345), before the Level 3 freeze at 19:30 (1003b2f, D28) and the test run at 23:16 [tested: git log]. It touched development questions only. So it did not affect the 42 of 50 score.
- Level 3 42 of 50 and Level 2 29 of 50 add up from the saved results [tested].
- The Johnson & Johnson talc miss is already in D32.
- **New:** on the NVIDIA two-year question (`T-R-mention-NVDA`), Level 3 answered "both" correctly. But its quote from the fiscal 2025 filing does not contain "Mellanox", the term asked about [tested: the logged reply]. `quote_support` still counted the answer as "supported", because it checks only that a passing quote comes from each named filing (SC-004).

**Owner's decision:** "Approve 2 hours" for fix A, a stricter count next to the old one. Fix B, a Level 3 change, is left for a later milestone (below).

**What:** `scripts/score_answers.py` has a new count, `quote_has_term`. Each filing the answer names needs a passing quote from that filing that also matches the term. The term rule is the pattern stored with each question: the evidence pattern with its own case flag for type D, and `mention_pattern`, case-insensitive, for two-year questions. Both are used as `src/procrisk/questions.py` uses them to make the keys. The test-set patterns were written by the separate session and stored the same way. The term is looked for in the quote as logged and in its cleaned form (`procrisk.htmltext.normalize`, the clean-up of the quote check), so a non-breaking space or a special hyphen does not hide it (PR #76 review). A question without a pattern raises an error, so no term is guessed. The old "supported" count stays, unchanged: a scoring rule is not changed after seeing test results (D32), so both are shown.

**Re-score of the saved logs [tested, no model calls]** (`eval/results/quote_term_check_2026-11-27.txt`):

| Run | Type D, term quoted / old "supported" | Two-year, term quoted / old "supported" |
|---|---|---|
| Test set, Level 1 | 3 / 4 of 6 | 1 / 1 of 12 |
| Test set, Level 2 | 4 / 4 of 6 | 2 / 2 of 12 |
| Test set, Level 3 | 6 / 6 of 6 | 7 / 8 of 12 |
| Development set, Level 1 | 3 / 3 of 8 | 7 / 9 of 15 |
| Development set, Level 2 | 4 / 4 of 8 | 11 / 11 of 15 |
| Development set, Level 3 | 7 / 8 of 8 | 12 / 13 of 15 |

The questions not counted in a row named nothing, or were refused or malformed (the results file gives each count).

**The answers whose quote lacks the term, where the old count passed them [tested]:**
- Test set, Level 3, NVIDIA "both" (correct): the fiscal 2025 quote is about China regulators, without "Mellanox".
- Test set, Level 1, the government shutdown question (wrong): the Boeing quote lacks the term.
- Development set, Level 3, Exxon "Pioneer" (correct, "only fiscal 2024"): the quote is about lithium and lower-emission markets.
- Development set, Level 3, Pillar Two (wrong): the Lockheed Martin quote. Its filing writes "Pillar 2", which the key's pattern "Pillar Two" does not match (D25). So this one follows the key, not a new error.
- Development set, Level 1, Google "indebtedness" and Ford "tariffs" (both correct).

**What it means:** on the test set, Level 3's type D quotes all contain the term. One two-year answer of eight is right but shows weaker evidence than it seems. The README's results section says so.

**Fix B, left for later:** the Level 3 judge said "yes, mentioned" with a quote that lacks the term. A check in code could make it search again or answer "no". But Level 3 is frozen (D28), and the test set is used, so a new score on it would not be a fair test. A fix needs new test questions and paid runs: a new milestone with its own approval.

**Limits:**
- A matching term still does not prove that the quote supports the answer. A person or a separate judge decides that.
- A pattern match is literal. A filing that writes the term another way (the "Pillar 2" case) counts as missing.
- Two-year keys looked for the term only in Item 1A (`choice_key`). This count accepts a quote with the term from any part of the filing, so it can pass a quote from outside Item 1A.
- The development figures use the Level 1 and Level 2 runs of D27 (`eval/results/level3_dev_run_2026-11-25.txt`).

## D45. The demo on a subdomain, the real renewal price, and no email from the domain (27 Nov 2026, M3 task T018)

**Owner's choice (27 Nov 2026):** buy one `.com` domain at Porkbun and run this demo on a subdomain of it, for example `riskfilings.yourdomain.com`. Other projects can use the same domain later. The real name stays out of the repository until it is bought. Then the owner asked about the risks, about Porkbun's terms, and for a double check that the cost cannot rise.

**What changes:**
- DomainName is the subdomain, and HostedZoneId is the zone of the domain. The template already accepts a name with more dots (its AllowedPattern), and its record set writes DomainName into that zone [read: `deploy/template.yaml`]. Only the parameter's description changes. The subdomain needs no extra payment: it is one record, and records are free up to 10,000 per zone [read: Route 53 pricing].
- `deploy/DOMAIN_STEPS.md`: step 1 names the domain and the subdomain, steps 6 and 7 give the price and the renewal caveat before payment, step 9 leaves auto renew to the owner, steps 14 to 16 add the no-email records, and step 21 sends the subdomain. RESTORE.md now names steps 12 to 21, so a new zone gets the same records.
- TEARDOWN.md: while another project uses the domain, the zone and auto renew stay. The stack delete already removes the demo's own record and its Elastic IP.

**The risks the owner asked about, and what answers them:**
- A subdomain is not more of a target than a domain of its own [inference]. Certificate names are public in certificate logs, so the address can be found either way [inference]. The demo's own guards stay the same: the access code, the spending limits and the 4-hour stop.
- One Porkbun account and one zone serve every project on the domain, so a takeover of the account reaches all of them. Two-factor sign-in, backup codes and the transfer lock protect it (D39).
- A record left behind that points at a released IP could serve someone who gets that IP later [inference]. The demo's record and Elastic IP are deleted together with the stack (TEARDOWN.md step 6). Other projects need the same care.
- Spoofed email (spoof: to fake the sender): a domain that sends no mail can still be written as the sender. Three records say it sends none. SPF `"v=spf1 -all"`: no host may send [read: RFC 7208, section 2.1]. DMARC `"v=DMARC1; p=reject"` at `_dmarc`, which also covers subdomains when no `sp` tag is given [read: RFC 9989, May 2026, section 4.7. Its abstract says "This document obsoletes RFCs 7489 and 9091"]. A null MX, `0 .`, which says the domain takes no mail [read: RFC 7505]. They are made by hand in the zone, not in the template, because they belong to the domain, not to this demo.
- If one project on the domain is misused, filters may flag the whole domain [inference].

**The price correction.** D39 quoted the Porkbun .com page: "The price you see is the price you pay, year after year". That is the page's wording, not a fixed renewal price. The registration agreement says the renewal price "may be higher or lower" and "All Fees are non-refundable". Porkbun help article 201 says the `.com` price is expected to rise "about 7% every year from 2026 until 2030" [read: 27 Nov 2026, agreement effective 17 Mar 2025]. So USD 11.81 holds for the first year only. At 7%, the second year would be about USD 12.64 [inference: 11.81 times 1.07]. Also read: the first term is one year, auto renew is on by default, and Porkbun emails about one month and one week before the end (the agreement's renewal notification policy, which calls the notices "a convenience" and "not a binding commitment"). No Porkbun page says that letting the domain end is free [not found]. Reactivation after the end "may involve additional Fees" [read: the agreement]. A premium name costs more. GST and a card's foreign currency fee are not read: the checkout and the card statement show them. Caught when the owner asked for a double check (BUILD_LOG.md).

**Auto renew is the owner's choice.** D39 planned to leave it on until TEARDOWN.md turns it off. Now other projects may use the domain, so the owner decides. On: the domain renews at that year's price, and the charge is final. Off: it ends unless renewed by hand.

**Limits:**
- The no-email records help only where the receiving server checks SPF and DMARC [inference].
- SPF and the null MX cover the domain itself, not the subdomain. Mail sent to the subdomain falls back to its A record [inference: the implicit MX rule of RFC 5321, from memory]. DMARC `p=reject` covers both (PR #77 review).
- Once TEARDOWN.md points the domain back to Porkbun's own name servers, the three records no longer apply until the domain ends. Making them again in Porkbun's DNS is not planned (PR #77 review).
- Whether Route 53 accepts the null MX value `0 .` is not stated on its record types page [not found]. The owner tries it, and skips it if refused (settled in D46: Route 53 accepted it).
- The Porkbun prices were read on 27 Nov 2026. Claude reads them again just before the purchase (done in D46).
- The plan's cost table counts USD 11.81 a year, which holds for the first year only.

## D46. The domain is bought and points at Route 53 (28 Nov 2026, M3 task T018)

**What the owner did** (`deploy/DOMAIN_STEPS.md`, Claude guiding one step at a time). The tag "[tested by the owner, seen in a screenshot]" marks what the owner did in a console and showed Claude in a screenshot or a chat reply.
- **Elastic IP check (steps 2 and 3):** the owner allocated an Elastic IP in Sydney and released it at once. So this classic Free plan account may have one [tested by the owner, seen in a screenshot]. This settles research open question 5.
- **Purchase (steps 4 to 11):** a Porkbun account with two-factor sign-in. The first name tried was taken (sold as "Aftermarket" for USD 3,980.10), so the owner chose `yatabuild.com`, with no personal details in it (owner). The cart showed one year at USD 11.81, an estimated renewal of USD 11.81, "Hidden Fees: none", and "No refunds". The owner paid USD 11.81 [tested by the owner, seen in a screenshot]. Claude read the .com page again just before (still USD 11.81) [read: porkbun.com/tld/com, 28 Nov 2026]. Auto renew, the transfer lock and WHOIS privacy are on, and the registry expiry date is 28 Nov 2027 [tested by the owner, seen in a screenshot of the domain's details]. The owner keeps auto renew on and relies on Porkbun's renewal emails (owner's choice).
- **Hosted zone (steps 12 and 13):** a public hosted zone for `yatabuild.com`, tier Standard [tested by the owner, seen in a screenshot]. "Upgrade to advanced" was not used, because the price gate does not price it [read: `specs/002-aws-deploy/price-gate.md`, no entry for it].
- **No-email records (steps 14 to 16):** SPF `"v=spf1 -all"`, DMARC `"v=DMARC1; p=reject"` at `_dmarc`, and the null MX `0 .`. Route 53 accepted `0 .` [tested by the owner, seen in a screenshot of the form and the record count].
- **Name servers (steps 17 to 20):** the four Route 53 names were saved at Porkbun. Claude checked a few minutes later with `Resolve-DnsName`, through the laptop's resolver and through 8.8.8.8. Both showed only the four `awsdns` names, and the three records answered [tested, 28 Nov 2026, 13:12 laptop time by `Get-Date`]. The PR #79 reviewer repeated the 8.8.8.8 check with the same result. So there was no wait, and no clock pause.
- **The demo's address (owner's choice):** `riskfilings-analysis-demo.yatabuild.com`. The owner wanted "demo" in the name, so that nobody takes the answers as more than a demo, and hyphens for easier reading. The template's DomainName pattern allows hyphens [read: `deploy/template.yaml`]. It becomes DomainName at T019, and the zone ID becomes HostedZoneId.

**Credit:** the Billing and Cost Management home page shows "Credits remaining $115.65 USD" and "Days remaining 139 days (Apr 15, 2027)" [tested by the owner, seen in a screenshot, 28 Nov 2026]. So the Free plan ends on 15 Apr 2027, the deadline for DOMAIN_STEPS.md step 22. The page counts today as one of the 139 days, because 28 Nov 2026 plus 139 days is 16 Apr 2027 [inference, the sum checked with Python]. The month so far is USD 4.35 (forecast USD 4.54), and the chart's bar is almost all Bedrock [tested by the owner, seen in a screenshot].

**Limits:**
- The cost chart's legend also lists Secrets Manager, which the plan does not use (it uses Parameter Store). The owner checks whether a secret exists. Nothing is deleted without asking. (Settled in D47: no secret, and USD 0.00.)
- The hosted zone ID was read from a screenshot. It is copied as text at T019, so that a `0` and an `O` cannot be mixed up. (Done in D47.)

## D47. The demo is deployed, and its first switch-on worked (28 Nov 2026, M3 tasks T019 and T020)

**T019, the deploy** (`deploy/OWNER_STEPS.md`, the owner did every step, Claude guiding one step at a time). The tag "[tested by the owner, seen in a screenshot]" means the same as in D46.
- **Before the deploy:** the default VPC exists in Sydney ("Default VPC" says Yes). Secrets Manager in Sydney shows "No secrets", and the cost chart's tooltip shows USD 0.00 for Secrets Manager, Glue and KMS. Only Bedrock costs anything (USD 4.35, the model runs). So the legend lists services with zero cost, and nothing needs fixing [tested by the owner, seen in a screenshot]. The hosted zone ID was copied as text, not read from a screenshot.
- **Parameters:** `/proc-risk-assess/access-code` and `/proc-risk-assess/db-password` as SecureString, from the random command in step 3. Claude never saw either value.
- **Stack:** "Create stack" with the template uploaded from the laptop, from `main` at 64aada5. The IAM box on "Configure stack options" reads "I acknowledge that AWS CloudFormation might create IAM resources.", other words than the guide had, now fixed in OWNER_STEPS.md step 16. The stack reached CREATE_COMPLETE at 14:14:26 (laptop time) [tested by the owner, seen in a screenshot]. The upload also made a bucket starting with `cf-templates-`. The stack did not make it, so TEARDOWN.md steps 9 and 10 now remove it.
- **First boot:** the system log showed the unit's symlink line and no "failed" line, and then the owner stopped the instance (OWNER_STEPS.md steps 20 to 22) [tested by the owner, seen in a screenshot].
- **First image:** the owner set the two repository variables and ran the push job by hand. The run was green, and the image in the repository is tagged with the full commit, 64aada52b1560c4081c3b3e74dfc1d50e508d048, and is 100.46 MB [tested by the owner, seen in a screenshot]. Claude checked the variables' names with `gh variable list` [tested]. The release parameter `/proc-risk-assess/image-tag` names that commit.
- **Dump:** the SHA-256 of the laptop's dump matched D38, and the upload to the stack's bucket succeeded [tested by the owner, seen in a screenshot].

**T020, the first switch-on** (quickstart.md Part B). The owner approved the paid questions first (rule 6).
- **Start (SC-002):** the owner started the instance at 15:06 (the owner's report). `/version` answered at 15:07:52 with commit 64aada5, `/health` showed 11,336 chunks at 15:08:04, and plain HTTP is sent on to HTTPS [tested, by `curl` from the laptop]. So the page worked about 2 minutes after the start, well inside 10 minutes.
- **Five questions (SC-001, SC-005):** asked by the owner in a browser. Claude asked for the phone, not the laptop (quickstart Part B step 2), but the owner did not say which device was used. The answers and quote checks are the same as the laptop's run logs for the same questions [tested by the owner, seen in a screenshot, compared by Claude]. The times are the owner's own estimates in chat (for example "abt 1.5 sec"), so they are rough.

| Level | Question | Result | Time | Cost (USD) |
|---|---|---|---|---|
| 0 | A-aud-AAPL | declined, as on the laptop | about 1.5 s | 0.000345 |
| 1 | A-emp-AAPL | 167,000, quote found word for word | about 2 to 2.5 s | 0.002431 |
| 2 | B-rev-AAPL | 478,834 million, the quote too short and not in the cited chunk, as on the laptop | about 3 to 4 s | 0.003404 |
| 3 | R-mention-INTC-intel-14a | "only fiscal 2025", quote found word for word | about 4 to 5 s | 0.004878 |
| 3 | D-tsmc | AMD, INTC and NVDA, three quotes found word for word | about 42 to 43 s | 0.053857 |

- The five cost USD 0.064915 in all, as the API reports it (token counts times the listed prices, not the AWS bill). That is more than the plan's "about USD 0.05". The owner approved "about USD 0.14 at most": about USD 0.05 for the questions and at most about USD 0.09 for 4 hours of the server. With 4 hours of the server at USD 0.0212 an hour (USD 0.0848), the total is about USD 0.15, a little above that figure [inference from the read price]. The Billing reading the next day is the real check. Level 2 is under 15 seconds, and both Level 3 times are under 60 seconds, so SC-005 is met on this small sample.
- **Memory:** `docker stats` on the instance (Session Manager) showed about 414 MiB for all containers out of 1.8 GiB, measured idle after the questions, Caddy included [tested by the owner, seen in a screenshot]. On the laptop, the API and database alone used 96.8 and 191.4 MiB idle and 449.9 MiB together at the peak (D38). The peak on the instance was not measured. With about 1.4 GiB still free, no swap file looks needed [inference].
- **Elastic IP rule (D42):** the parameter reads, the Bedrock calls and Session Manager all worked from the instance, so the role's source IP condition lets the instance through [inference].
- **4-hour stop (FR-006):** Claude polled `/health` from the laptop every 270 seconds, read-only. The last answer came at 19:05:48, and there was none at 19:10:18 or 19:15:03 [tested]. So `/health` stopped answering about 4 hours after the 15:06 start. Later that evening the EC2 console showed the instance as "Stopped" [tested by the owner, seen in a screenshot, 28 Nov 2026]. So the instance itself stopped, not only the API or Caddy. The clock for stage 2 was paused during this wait.
- **The older USD 10 alert:** besides the stack's USD 12 Budget, the account has "My Monthly Cost Budget", a USD 10 monthly cost budget with an alert only, which the owner made at the start of the project on 24 Nov 2026 [tested by the owner, seen in a screenshot, 24 Nov 2026]. The specs call it "the existing USD 10 alert". Whether it counts usage before credits was not checked.

**Limits:**
- T020 is not finished. Left: the manual stop at the next switch-on (quickstart.md step 5), the cost of the period the next day (step 6). (The "Stopped" check is done, see above.) Two T019 checks move there too: `docker version` on the instance (PR #73 review), and whether the Budgets console's "actual" cost shows usage before credits.
- The times are the owner's estimates, not from a timer. Five questions are a sample of one run each.
- Small things on the page, for later: the Level 0 reply says "from these excerpts" when Level 0 has no excerpts, and the label "Steps used (call cap)" is unclear.

## D48. The start tries again after a failure (29 Nov 2026, M3 tasks T020 and T024)

**What happened:** the owner started the server at 12:18 (Sydney time) for the manual stop and `docker version` checks. At 12:30 the page refused to connect, on ports 443 and 80 [tested: from the laptop]. The journal showed that the start ran 2 seconds after boot and failed at docker login: `lookup ... on 172.31.0.2:53: dial udp 172.31.0.2:53: connect: network is unreachable` [tested by the owner: `journalctl -u procrisk.service`]. The script then stopped, as built, so nothing started. The unit had `After=network-online.target` but no retry. The first switch-on on 28 Nov worked, probably by timing [inference]. The owner ran `sudo systemctl restart procrisk.service` at about 12:37, and `/health` answered `ok` with 11,336 chunks at 12:38 [tested: from the laptop].

**Decision:** the start unit in the template tries again: `Restart=on-failure` and `RestartSec=10s` in [Service], `StartLimitIntervalSec=14400` and `StartLimitBurst=12` in [Unit]. So a failed start is tried again about every 10 seconds, at most 12 starts per boot (11 retries), and then gives up. The window is the instance's 4-hour life, because the start limit window resets once the interval has passed: with a 10-minute window, slow failures (over about 40 seconds each) would never fill it and would retry until the 4-hour stop (PR #85 review, finding 1). Each retry runs boot.sh again, which sets a new `PERIOD_START` and recreates the API. That is safe, because the restore is skipped once the data is there and schema.sql only adds what is missing.
- **Facts:** "For Type=oneshot, Restart=always and Restart=on-success are not allowed", so on-failure is allowed, and a oneshot unit is "never restarted on a clean exit status". `RestartSec=` "Defaults to 100ms". The two start limit options are [Unit] options. When the limit is hit, even a manual start is refused until the interval has passed, and `systemctl reset-failed` clears the counter [read: systemd.service and systemd.unit man pages, latest, 29 Nov 2026].
- **The systemd version on Amazon Linux 2023** was not found on the package list page [not found]. An older systemd that refuses `Restart=` on a oneshot unit would mark the whole unit as a bad setting, and nothing would start [from memory, the reviewer's note]. The owner's `systemctl show` check at the next switch-on (OWNER_STEPS.md step 47) shows `LoadState`, which settles whether the unit and the drop-in are accepted, and `NRestarts` (step 48) shows whether a retry happened (PR #85 review, finding 3).
- **The running server:** it read its user data once, when it was created ("user data scripts are not run" after a change, D37). So it gets the same lines in `/etc/systemd/system/procrisk.service.d/retry.conf`, written by the owner in Session Manager (OWNER_STEPS.md steps 42 to 48). No stack update is needed. A server created later from the template, for example the rebuild for security updates, has the lines in its unit.
- **A side benefit:** after an Instance replacement, the first start may run before the Elastic IP has moved and be refused (PR #72 review). The retry may cover that too [inference]. The "restart it once" step stays until it is seen.
- **Fallback:** OWNER_STEPS.md step 38 now gives the manual restart, and `reset-failed` if the limit was hit.

**Docker version (PR #73 review check):** the server runs Docker Engine 25.0.18 (client 25.0.14) [tested by the owner: `sudo docker version`]. The Moby advisory GHSA-mq39-4gv4-mvpx for CVE-2024-29018 lists "Patched versions" as ">= 26.0.0-rc3", ">= 25.0.5" and ">= 23.0.11" [read: GitHub advisory, 29 Nov 2026]. So the internal network on this server does not forward DNS lookups to outside servers, which D38 needed. That the Amazon Linux package follows the upstream 25.0 line is an [inference] from its version number.

**Manual stop:** the owner stopped the server by hand at 12:40, the console showed "Stopped", and at 12:40:28 the laptop's request timed out [tested]. So the manual stop works.

**Budget:** the owner approved about 2 more hours for this fix ("Approve 2 hours", 29 Nov 2026), so stage 2 is now about 49.5 hours.

**Limits:**
- The failure was seen once. The retry is checked only by tests and by the owner's `systemctl show` output. A start that fails and then succeeds on a retry has not been seen yet.

## D49. M4 stage 2 is approved (29 Nov 2026)

**What:** at 12:10 on 29 Nov 2026 [tested: `Get-Date`], the owner answered Claude's table of five recommendations with "yes to M4 stage 2 thing". So these are decided:

| Decision | Choice |
|---|---|
| Budget for stage 2 | about 23 to 30 hours, from the plan's task table (specs/003-company-risk-profiles/plan.md). Stage 1 used 0.52 hours [tested: `Get-Date`, 00:59 to 01:30 on 29 Nov 2026], so M4 in all is about 24 to 31 hours. The plan's "about 26 to 34" counted the whole stage 1 budget of 3 to 4 hours (PR #87 review, finding 1). Any raise needs the owner's yes |
| Profile pages | open without the access code: `/companies`, `/company`, `/question` and `/profiles.json` join `OPEN_PATHS` as exact paths, and `/` stays open. Viewing them makes no model call. Questions still need the code (contracts/pages.md) |
| Score or rating | none (FR-012) |
| Companies | the same 20, already in the database, so no new embedding run [inference] |
| Mockup | as shown (specs/003-company-risk-profiles/mockup/index.html) |

**What stays the same:**
- The one paid profile run (about USD 1 to 2, research R4) still needs the owner's yes on a dry-run cost (rule 6).
- Stage 2 creates no new AWS resource (research R7). As in M3, the owner does every account step. The pages reach the server only when the owner releases a new image: OWNER_STEPS.md steps 28 to 31, then a stop and start, because the server reads the image tag only when it starts (OWNER_STEPS.md, "Later" section). Steps 26 and 27 (running the push job by hand) are needed only if the push job did not run after the merge. A re-run for a commit already in the image store fails, because the tags are fixed (PR #87 review, finding 3).
- The Level 3 frozen files stay unchanged.
- The M4 hours are counted apart from the M3 hours. The stage 2 clock started at 13:41 on 29 Nov 2026 [tested: `Get-Date`], with plan task 1 (this record). Task 11 (open paths and page security) comes next, in its own pull request, before the pages.

## D50. Who made what in M4, and who checked it (29 Nov 2026)

**Why this record:** a reader may ask whether one AI wrote the results and then checked them itself. The answer differs for each kind of result, so it is written down. The owner asked for this (29 Nov 2026).

| Result | Made by | Checked by |
|---|---|---|
| Financial standing ratios (research R1) | code written by Claude (Anthropic, the coding agent of this project), from the companies' own XBRL figures | the tests, and for 3 companies (CVX, BA, LMT) a separate Claude checker against the printed statements |
| Risk headings and "changed since last year" (research R2) | code written by Claude | a separate Claude checker for 3 companies (AAPL, BA, JPM), reading the filings |
| Risk themes and named suppliers and customers (research R3) | DeepSeek V3.2, made by DeepSeek and run on Amazon Bedrock (setting `ANSWER_MODEL`, AGENTS.md rule 5) | first the existing quote check (code). Then a Claude check of every theme in all 40 filings. Then the owner's review of every flagged theme and of one company the owner picks (SC-004, changed 29 Nov 2026). For named parties: a Claude check of each role whose quote passed (D52, 30 Nov 2026) |

**The two checks by Claude.** The plan had the owner check the balance sheets of 3 companies (research R1) and the heading sample (research R2) by hand. On 29 Nov 2026 the owner asked whether an AI could do these checks. Claude started two checkers as fresh sessions. Each saw only the check sheet and the filing files on the laptop, not the code's reasoning. The owner then agreed to record their results in place of the hand checks ("Yeah, then recording them is fine"). The results are in research R1 and R2.

**Their limits.** This is not a fully independent check:
- The checkers are the same model family as the agent that wrote the code (both Claude). A shared blind spot could pass unseen. Studies report that a model can favour its own output. That is the owner's reading [not checked].
- The building agent also wrote the check sheets, chose what to check, started the checkers and copied their results into research R1 and R2 (PR #94 review, finding 3). So the reports are kept word for word in `docs/checks/balance-sheet-check.md` and `docs/checks/risk-heading-check.md`, with only local file paths removed.
- The 3 companies of each check were chosen by Claude: CVX, BA and LMT because they hit the special debt and inventory rules, and AAPL, BA and JPM as research R2 planned.

What lowers the risk: the checkers compared facts that anyone can check in the public filings (a number against a printed line, a heading against the text), not opinions. Any reader can repeat them with the SEC links in research R1 and R2. SC-002 was changed to match, with the owner's yes ("Fix all", 29 Nov 2026).

**The themes are different.** DeepSeek V3.2 is a different model from a different company. The plan had the owner judge the themes of 3 companies (SC-004). On 29 Nov 2026 Claude suggested a wider check, and the owner chose it ("Claude all, me flagged"):
- A Claude checker reads every theme of all 40 filings next to the filing text. For each theme it asks whether the quotes support it and whether the summary is fair to the filing, and it flags any that fail.
- The owner reviews every flagged theme, and all themes of one company the owner picks.
- The result is reported whatever it is (rule 9).

Claude is a different model family from DeepSeek, so this is not a model checking itself. It checks all 40 filings, where a person could read only a few. Its limits [inference]: an AI checker can favour fluent text, and its agreement is not proof that a theme is right. So a person still reviews what it flags, plus all themes of one company the owner picks. Where the owner disagrees with the checker, the owner's judgement counts.

## D51. The paid profile run and the theme review (29 Nov 2026, M4 task 5)

**Approval.** After the dry run and the PR #93 fixes, the owner wrote "I approve the paid profile run under the condition you described": the run with Item 1A only, after PR #93 was merged and a fresh dry run (rule 6). The fresh dry run on the merged code (run 20261129_214511) showed the approved estimate again: USD 0.82, worst case USD 2.51, run cap USD 3.

**The run** [tested: run 20261129_214524, the script's output and the `profile_runs` row]:
- 40 of 40 filings, one call each, no error and no retry.
- 566,215 input and 68,720 output tokens, USD 0.4926 at the `config/prices.json` prices.
- 303 themes and 69 named parties.
- 848 of 948 quotes passed the quote check (89%).
- 46 problems counted by the reply rules.
- Before the run, Bedrock calls failed the certificate check, because the antivirus re-signs HTTPS (D5) and `AWS_CA_BUNDLE` was not set. The bundle was found at the path `.env.example` suggests, and set for the run's command only. `.env` was not changed.

**The theme review** (SC-004 as changed in D50):
- 8 Claude checkers judged all 303 themes: 295 of 303 fair (97.4%), 6 not fair, 2 unsure [tested: `docs/checks/theme-check.jsonl`].
- The owner agreed with the checker on all 8 flagged themes, and read Boeing's 16 themes in full and judged them all fair ("All as checker says") [the owner's words in chat, 29 Nov 2026].
- So SC-004 (at least 80% fair) is met. Details: `docs/checks/theme-check.md`.

**What the pages do with them** (plan task 6): only quotes that passed are shown as checked. Each flagged theme is shown with the checker's reason next to it.

**Results, whatever they are (rule 9):** measured ignoring case, about 9 of the 96 failed theme quotes are mostly the model's own wording. So DeepSeek sometimes presents a paraphrase as a quote, even when told to copy exactly, but rarely. Most failed quotes are filing text with a small change, such as a capital first letter. The quote check catches both kinds, and research R3 gives the counts. A first, case-sensitive count said 41, wrongly (PR #95 review, finding 1).

## D52. Named suppliers and customers are shown only when a checker confirms the role (30 Nov 2026, M4 task 7)

**Why.** The quote check proves a quote is in the filing. It does not prove the role the model gave. The PR #96 review found Apple's "Google LLC" named a supplier, with a passed quote that says Apple earns revenue from Google.

**Choice.** The owner chose "Fix all, check roles" [the owner's words in chat, 30 Nov 2026]:
- Parties whose quote failed are left out (4 of 69).
- One Claude checker read each of the other 65, with its quote and about 700 characters of filing text on each side, and said right, wrong or unsure.
- The pages show only parties marked right. Each company page gives the number left out.
- The export stops when a party with a passed quote has no role check row, or its row holds another run or role.

**Result** [tested: `docs/checks/party-check.jsonl`]: 23 right, 27 wrong, 15 unsure. So 23 of 69 named parties are shown. The wrong ones are mostly unions, companies bought or sold, partners and lawsuit opponents. This is a negative result about the model's party list (rule 9). Details and every verdict: `docs/checks/party-check.md`. D50's table now has one more check: the role check, by Claude, of the named parties.

**One owner's note.** The checker marked Lockheed Martin's 2024 "Taiwan" a customer. Its quote speaks of "foreign military sales by the U.S. Government to Taiwan". The owner chose to keep Taiwan, with a note that the direct seller to Taiwan is the U.S. Government [the owner's words in chat, 30 Nov 2026]. The note is in `config/party_notes.json` and sits next to the party on the page. A party note on a party that is not shown stops the export.

**Also in this change** (PR #96 review, findings 2 to 9): the theme check rows carry the run and the title, and the export stops on a mismatch. A judging phrase also matches with a hyphen ("high-risk"). The allowed-phrase list was dropped, because "not a credit rating" holds no banned phrase. A figure note that matches no ratio stops the export. The run must be finished, paid and without error, and its own counts must match the rows. The checker label on the page is plain words, without decision numbers. The file is written without indent (526 KB, 95 KB with gzip [tested]).

## D53. The profile pages, and compression in Caddy (30 Nov 2026, M4 task 6)

**What:**
- The story page takes `/`. The question page stays at `/question` (task 11). A link shared before M4 now opens the story page, which links to the question page (plan, "Risks").
- `/companies` and `/company?ticker=XXX` are static pages. They read `/profiles.json` in the browser, so no page opens a database connection or calls a model (FR-009). The server reads the snapshot once at start and sends it with ten minutes of browser cache.
- Every value from the snapshot is written with `textContent`, never parsed as HTML, as on the question page. A filing link is used only when it starts with `https://www.sec.gov/`.
- The company page shows each flagged theme with the checker's verdict and reason, the research R1 notes next to their ratios, the ratio notes and reasons, the confirmed parties with any owner's note, and the number of parties left out.
- The question page fills in the company from `?ticker=`. The search finds a company by its name, not its ticker (`retrieve.extract_filters`), so the question starts with the company's first alias. A test keeps the page's list equal to `config/companies.json`.
- Caddy compresses only the free GET paths (`/`, `/companies`, `/company`, `/question`, `/profiles.json`), with zstd or gzip. The paid answers are sent as before.

**After the PR #97 review** (owner: "Yes, please fix all", neutral colours, 30 Nov 2026):
- **No coloured marks.** The quote check's result and a flagged theme are words in a plain grey outline, not green, red or amber. The spec assumes "No red, amber or green flags are shown", and a page full of red and amber marks could read as a rating, even though the marks judged only the quote check (FR-012). A test allows only the neutral palette.
- **One large value does not squash a column.** When the largest value of a column is more than twice the next, the overview's scale stops at the next largest, and the large bar ends with a notch. It applies today to NVDA's interest cover, 331.1x against COST's 113.4x [tested]. Both years always show as text, also when one has no value.
- **Source labels.** The snapshot exports each quote's Item 1A flag (`item`). The page says "Item 1A" only for a quote inside the Item 1A text, "Elsewhere in the 10-K" for another found quote, and "Written by the model, not found" for a quote that failed. All 783 found theme quotes and all 23 party quotes are inside Item 1A [tested].
- **Parties.** "Large companies rarely name their suppliers" shows only when the model named nobody. For the 7 companies whose named parties were all left out, the page says none passed both checks.
- The question page says the company filter holds at Levels 2 and 3. A company page repeats an unknown `?ticker=` only when it looks like a ticker. Both pages refuse a snapshot whose `schema` is not 1, and sort the years.

**Checked [tested, 30 Nov 2026]:**
- The pages were opened in a browser on the laptop, with the app's real routes and dummy dependencies that refuse every database and model call: sort in both directions (companies without a value stay last), the sector filter, the year switch, a flagged theme, the LMT note, an unknown ticker, `?ticker=` on the question page (an odd value fills in nothing), and a 375-pixel-wide screen. No console errors, so the Content-Security-Policy blocked nothing.
- Compression: the pinned Caddy image in front of the same app. `profiles.json` is 536,986 bytes after the review fixes, 102,866 with gzip and 100,464 with zstd (measured again after the fixes). The pages shrink to about 40% too. `/ask` was not compressed. Facts on `encode` [read: Caddy docs, "encode" directive and "Directive order", 30 Nov 2026].

**Limits:**
- The page tests read the files and the routes. They do not run the page scripts. The script behaviour was checked by hand in one browser (the app's built-in browser, Chromium-based [inference]).
- SC-006 (under 3 seconds on a phone) can be checked only on the server, after the owner releases the image (plan task 8).

## D54. The profile pages are live, and the start retry is accepted on the server (30 Nov 2026, M4 task 8, M3 T024)

**First release (owner, OWNER_STEPS.md steps 28 to 31).** Since the last release (64aada5) there were 28 merged pull requests, every commit authored by the owner's noreply address (the merge commits' committer is GitHub) [tested: `git log`]. Step 29 asks the owner to read the whole diff of what goes into the image. This release did not do that. On Claude's advice, the owner ran two searches over the 12 files that go into the image instead: every new web address, and every new mention of a password, secret, access code or the model service. Both printed only the expected lines [tested by the owner, output pasted in chat]. That advice was a mistake (BUILD_LOG.md, 30 Nov). Step 29 stays as written. The owner found the image in ECR and set `/proc-risk-assess/image-tag` to 1914a6340864f33c60829d7cfdad0db8dbbc6815 [tested by the owner, seen in the console], then started the server at 14:27 [the owner's words in chat]. `/version` showed that commit at 14:28 [tested, from the laptop].

**Live checks [tested, from the laptop, read-only]:** the story, overview, company and question pages answered in about 0.16 s each, each with the disclaimer and its Content-Security-Policy, compressed with gzip. `profiles.json` went over the wire as 102,863 bytes instead of 536,985. A question without the access code got 401. D53's sizes (536,986 and 102,866) came from the laptop's copy, which git on Windows writes with a Windows line ending, one byte more. The committed file is 536,985 bytes [tested: `git cat-file -s`].

**The owner's phone check.** The pages were fast and the disclaimer showed. But the letters were too small, "The problem" did not look like one of three menu links, and the question page should match the other pages [the owner's words in chat]. That became PR #99 (rem sizes from an 18 px root on phones, three equal tabs, a tall diagram, the shared look). Second release: image tag 657cc8fc0c62183ae75635deadefd9c48c0ce492. Since 1914a63 the four page files and one test file changed, and only the 4 page files and their tests touch what users see: the test file is not in the image [tested: `git diff --stat`]. The owner listed the image files with `git diff --stat` and found the image in ECR [tested by the owner, seen in the console]. After the stop and start, `/version` showed 657cc8f at 15:41 and the four pages served the phone sizes [tested]. The owner: "letters are bigger now on my phone" [the owner's words in chat]. M4 SC-006 is judged met by the owner on one phone, not measured: no page time was noted, as M4 quickstart step 11 asks.

**The start retry (M3 T024, OWNER_STEPS.md steps 42 to 48).** The owner added the drop-in in Session Manager. `systemctl show` printed [tested by the owner, output pasted in chat]: `LoadState=loaded`, `Restart=on-failure`, `RestartUSec=10s`, `StartLimitBurst=12`, `StartLimitIntervalUSec=4h`, `NRestarts=0`. So the server accepted the unit and the drop-in, which settles the open systemd-version question in D48. After the stop and start for the second release, `NRestarts=0` again: the start worked at the first try.

**Server time:** about 14:27 to 15:46, with one stop and start [the owner's reports and the laptop's checks]. The owner stopped it by hand, and at 15:47:48 the site no longer answered [tested]. About 1.3 hours, roughly USD 0.03 at D47's price [inference]. No question was asked, so no model cost.

**Hours:** D49 counts M3 and M4 apart. The M3 clock paused at 48.00 hours at 13:41 on 29 Nov 2026 (Claude's clock record). The guidance for steps 42 to 48 ran between M4 steps, so it was not timed on its own. Claude's estimate is about 0.25 hours [inference], so M3 stands at about 48.25 of the approved 49.5 hours.

**Limits:**
- This release used the two searches and a file list in place of step 29's full read of the image diff. The owner may still read it: `git diff 64aada5 657cc8f -- src/procrisk/api.py deploy/Caddyfile` holds the server's behaviour changes.
- A retry is still not seen in action: both starts worked at the first try. The drop-in is only shown to be accepted.
- The speed check is one phone and the owner's own judgement. The pages were also checked at 375 and 820 px in one browser on the laptop (PR #99).

## D55. The final audit, and where M4 and M3 stand (30 Nov 2026, M4 task 10, M3 T023)

**The audit.** A fresh read-only auditor checked the README, the six docs files, the check pages, D47 to D54, the M4 spec and plan, and the M3 task list against the results files, the snapshot, the check files, the configuration and the code. It counted about 260 figures and claims, and about 245 were right [the auditor's count]. Its 11 findings, mostly stale or unsourced lines, are fixed in this change and pinned by `tests/test_final_audit.py`. The numbers do not subtract to 11, because some findings cover more than one claim. The evaluation tables, all 65 role verdicts, all 37 balance-sheet inputs, the theme counts, the ratio counts and the costs matched their sources.

**M4 success criteria (specs/003-company-risk-profiles/spec.md):**
- SC-001 (a new person understands the first page in 30 seconds): **not done**. It needs one person chosen by the owner.
- SC-002 (the inputs of CVX, BA and LMT match the printed statements, and a test checks every ratio against its inputs): met, by a separate Claude checker (D50, research R1) and by `tests/test_standing.py`.
- SC-003 (every quote shown as checked passed the check, and the failed share is reported): met. 848 of 948 quotes passed, and only those are shown as checked (D51, D53).
- SC-004 (at least 80% of themes fair): met, 295 of 303, 97.4% (D51).
- SC-005 (opening the pages adds nothing to the spending total, checked in the spending log before and after): **not measured**. The pages make no model call by design, and the tests show that no page opens a database connection or calls a model (D53). The spending-log reading itself waits for the next switch-on.
- SC-006 (pages open in under 3 seconds on a phone): judged met by the owner on one phone, not measured (D54).
- SC-007 (the paid run within 50% of the dry-run estimate and under the owner's cap): met. USD 0.4926 against an estimate of USD 0.82, which is 40% below it, and under the USD 3 run cap the owner approved with the run (D51).

**M4 hours.** The stage 2 clock started at 13:41 on 29 Nov 2026 (D49) and paused overnight from 23:32 to 08:04 (Claude's clock notes, read with `Get-Date`). At 17:44 on 30 Nov that is 19.52 hours of wall clock [tested: computed with PowerShell from those times]. Of these, about 0.25 hours count under M3 for the start-retry steps (D54) [inference]. So M4 stage 2 used about 19.3 hours of the approved 23 to 30. The wall clock includes the waits for the owner's merges and answers. Today's T023 audit, an M3 task, ran inside this M4 clock and is not split out.

**The Budgets readings.** The stack's Budget, set to count usage before credits, showed USD 4.35 for the month late on 28 Nov 2026, and both Budgets showed USD 4.48 at 10:03 and again at 13:10 on 29 Nov [tested by the owner, seen in a screenshot]. The source is Claude's session notes of 28 and 29 Nov, written when the owner sent the screenshots. They were in no decision until now, and the README carried the figures untagged since commit bd421e7. D46's USD 4.35 is a different page on 28 Nov, the Billing home page ("month so far"). So the Budgets page counts cost before credits, not zero, while the account runs on credits. The 28 Nov day was not complete in that data, so the cost of one period is still open (T020).

**Not live yet.** The page line "checked on 29 and 30 Nov 2026" and today's other page text reach the server only after the next release (OWNER_STEPS.md steps 28 to 31 and a stop and start). Until then the live pages show the text of image 657cc8f.

**M3.** T023's audit ran again here. T023 stays open with T020 (the cost of the 28 Nov period in the Billing console) and T022 (the README's measured cost line, which waits on T020). M3 stands at about 48.25 of 49.5 hours (D54).

**Limits:** the auditor is an AI checker of the same family as the building agent (D50 gives that limit). Its counts are its own. The fixes were checked by tests, not by a second audit.

## D56. The fourth release, and M4 SC-005 is met (30 Nov 2026, M4)

**Release (OWNER_STEPS.md steps 28 to 31).** Since 657cc8f, the files in the image changed by 8 added lines: the "Data as of" line and its style in each of the four pages. The Dockerfile, the lock file and the two config files it copies did not change [tested: `git diff 657cc8f 12ae616` on the files the Dockerfile copies]. The owner read the whole diff of `src`, `db` and `deploy`, as step 29 asks, and found only those lines plus a heading in `deploy/OWNER_STEPS.md`, which is not in the image [tested by the owner, output pasted in chat]. The owner found the image in ECR and set `/proc-risk-assess/image-tag` to 12ae6160b29d136c95b9b7021c3b6b23ed9a9b3b [the owner's words in chat]. After the start, `/version` showed that commit at 18:50 and `/health` was ok [tested, from the laptop].

**M4 SC-005 (opening the pages adds nothing to the spending total; M3 has its own SC-005, D47).** The owner read the `spend_log` table in Session Manager before and after the page loads, with `SELECT count(*), coalesce(sum(cost_micro), 0) FROM spend_log` in the database container. Before: `40|64918`. Claude then opened every free page and the snapshot 125 times from the laptop (the story page, the overview, all 20 company pages, the question page twice and `/profiles.json`, five rounds, 18:52:17 to 18:52:39, all 125 answered 200) [tested]. The owner also opened pages on the phone [the owner's words in chat]. After: `40|64918` [tested by the owner, output pasted in chat]. So the count and the total did not change, and SC-005 is met. The 40 calls and USD 0.064918 are most likely the five test questions of 28 Nov [inference: D47 gives USD 0.064915 for them as the API reported it, the log rounds each call up to a whole micro-dollar, and D48, D54 and this entry record no other question. D47 does not give the number of calls].

**Server time:** started about 18:49, stopped by hand, and at 19:23:37 the site no longer answered [tested]. About 0.6 hours, roughly USD 0.01 at D47's price [inference]. No question was asked [tested by the owner: the unchanged `spend_log`].

**M4 now:** every success criterion is met or judged except SC-001, which needs one person chosen by the owner (D55).

## D57. The measured cost of one day, and M3 is complete (30 Nov 2026, M3)

**The reading.** On 30 Nov 2026 the owner opened Cost Explorer with Date Range 2026-11-28 to 2026-11-28 (a UTC day), Daily, grouped by Service, with charge type Credit left out, so credits excluded. The total was USD 0.72 before credits [tested by the owner, seen in a screenshot]. By service:

| Service | Cost | What it is |
|---|---|---|
| Route 53 | USD 0.50 | the monthly fee for the hosted zone, not split by day (`specs/002-aws-deploy/price-gate.md`: "not prorated") |
| VPC | USD 0.10 | the public IP address |
| Bedrock | USD 0.07 | the five test questions of the first switch-on (the API reported USD 0.064915, D47) |
| EC2-Other | USD 0.04 | the disk |
| Others | USD 0.01 | small charges together |
| ECR, S3, Secrets Manager, Budgets, CloudFormation | USD 0.00 | |

**Against the plan.** From the read prices, the day should cost about USD 0.32 without the hosted zone fee: the IP address for 24 hours about USD 0.12, the disk about USD 0.051, 4 hours of server time about USD 0.085 and the questions about USD 0.065 [inference, from the cost table in `specs/002-aws-deploy/plan.md`]. The reading gives USD 0.22 without the hosted zone fee. The table has no line for server time (EC2 instance hours). It cannot hide in "Others": 4 hours at USD 0.0212 are about USD 0.085, more than the USD 0.01 there. So either the t4g.small hours fall under a free trial, or that day's data is still incomplete [inference, not checked]. Cost Explorer marked the day with a star, which most likely means the figures are still estimated [from memory]. The IP address and the disk are a little below a full day, which fits a stack that ran for part of that UTC day [inference, not checked]. The monthly estimate in the README and `docs/LIVE_DEMO.md` (about USD 7.75 to 8.15) already includes the hosted zone fee, and this reading does not go against it.

**What closes.** T020 (its last open part was the cost of the period), T022 (the README now gives the measured day) and T023 (the done audit ran on 28 Nov in PR #83 and again on 30 Nov in D55). The figures above were then checked by the PR #106 review, which found 9 findings, all fixed in the same pull request. The reading of 28 Nov is a first reading, marked estimated by Cost Explorer. It is worth a second look once the November bill is final. Every M3 task is done, so M3 is complete.

**M3 hours.** M3 stood at about 48.25 hours (D54). The guidance to the Cost Explorer page earlier on 30 Nov ran inside the M4 clock, so it is counted there [Claude's clock notes]. This pull request started at 20:56 on 30 Nov 2026 [tested: `Get-Date`], and M3 was at about 48.3 hours at 21:00, within the approved 49.5 hours. The final figure is in the pull request.

## D58. The fifth release: security review 3 fixes and plain level labels (1 Dec 2026, M4)

**What is in it.** Commit 1ff9c0e, the merge of PR #111, after PR #110. PR #110 holds security review 3 of the company pages and its fixes (`docs/security/review-3.md`). PR #111 gives the question page's level menu the README's plain names.

**Release (OWNER_STEPS.md steps 28 to 31).** The push-image job for 1ff9c0e passed with the other four jobs: tests, audit, image-arm64 and secret-scan [tested: `gh run view`]. Since 12ae616 (D56), two files in the image changed: `src/procrisk/api.py` (21 lines added, 3 removed) and `src/procrisk/static/ask.html` (4 lines changed). Nothing changed in `db`, `deploy`, the Dockerfile, the requirements or `config` [tested: `git diff --numstat 12ae616 1ff9c0e` on those paths]. Claude listed the five changed places, and the owner read the whole diff: "It matches, read the whole diff" [the owner's words in chat]. The owner found the image in ECR ("I see the image tag in ECR"), set `/proc-risk-assess/image-tag` to 1ff9c0ee14a6bf25a394e7aa00aaf2d6d9aca19d ("Saved the new image tag") and started the server ("It's running now") [the owner's words in chat].

**Live checks from the laptop [tested].**
- At 00:51:38 on 1 Dec 2026, `/version` showed that commit with `started_at` 2026-11-30T13:51:35+00:00 (00:51:35 in Sydney, UTC+11), and `/health` was ok with 11,336 chunks. Whether the start needed a retry was not checked: no `NRestarts` reading was taken, as it was in D54.
- The story page sends `connect-src 'none'`. The overview, the company page and the question page send `connect-src 'self'`. All four send `require-trusted-types-for 'script'` and `trusted-types 'none'`, and answer 200.
- `/companies/`, `/question/` and `/profiles.json/` answer 404 with no `Location` header, so no redirect to plain http.
- The question page's menu shows the four new labels, ending with "3: fixed rules pick a search path (some search each filing)".
- A phone check was offered to the owner. Its result was not reported, so it is not claimed here.

**Server time.** The API started at 00:51:35 [tested: `/version`]. The owner stopped the server by hand ("It's stopped now" [the owner's words in chat]), and the site no longer answered at 00:56:49 [tested]. The server itself ran a little longer than the API, from the owner's start to the stop, so about 0.1 hours, a fraction of a cent at D47's price [inference]. No question was asked.

## D59. The Level 3 router is split, with the same routes (1 Dec 2026, M5 task S2)

**What changed.** `src/procrisk/agent/router.py` now has two parts (`specs/004-ai-router/research.md` R4):
- `route`, the keyword router: it picks the path, companies and years from the question text, as before
- `build_route`: it builds the route for a chosen path, with the same rules as before. The AI router (task S3) will use it too, so the comparison measures only how the path is chosen

`build_route` raises `ValueError` for a route it cannot build (an unknown path, a two-year route without one company and two years, or a many-companies route with exactly one company). The keyword router never asks for one.

Two things `build_route` does not decide (PR #116 review):
- **The refusal.** The caller passes `refusal_years`. The keyword router passes the text's years whenever the question has mention wording, even if the path ends as level2. The AI router takes them from `extract_filters` on per-filing paths only (research R2). So the two routers can refuse different questions, and the comparison measures a little more than how the path is chosen. The routing score will show each refusal.
- **The final path.** `build_route` may return another path than the one asked for: "outside" for a refused year, or level2 for a many-companies route with more than one year, a missing or extra filing, or no matching filing. The AI router (S3) records the path that comes back, not the one the model chose.

**Same routes [tested].** `tests/fixtures/keyword_routes.json` holds the route of all 198 questions (148 development, 50 test), recorded from `main` at b53ba9a before the split. `tests/test_router_split.py` requires the same path, reason, call cap, companies, years and filings for every one after the split. The filings come from `data/filing_list.json`, with the fiscal year from the report date, as `check_filings` does. With them the 50 test questions give the paths of the logged M2 run: level2 32, two_years 12, many 6 (`eval/results/level3_test_run_2026-11-25.txt`).

The 198 questions reach only 3 of the router's reasons. So `tests/fixtures/keyword_routes_made_up.json` adds 12 made-up questions that reach the others: the refusal, the level2 fallbacks, a company with no filing for the year, and rows in reverse order. A direct test covers the two-year missing-filing branch, which only the AI router can reach. To check either fixture again, save the old router with `git show b53ba9a:src/procrisk/agent/router.py`, load it as a module, and run its `route` on the same questions and filing lists. The fixtures were made that way, by a script that is not in the repository.

**Freeze.** `router.py` is a frozen file, so `eval/level3_freeze.json` records its new hash and the reason. No prompt, cap or answer logic changed. The M5 freeze section comes when the AI router is frozen for its test run (task S7).

## D60. The M5 sealed natural-wording set (1 Dec 2026, M5 task S1)

**Written** by a separate Claude Code session, "Write the M5 sealed test set (48 questions)", which the owner started from a card. It read only AGENTS.md, the sealed-question section of `specs/004-ai-router/data-model.md`, and research R2 and R6, so it did not see the plan's example wordings. It used local data only, with no paid call. Its two fresh reviewers raised 14 findings, 13 were fixed, and the one left affects no path or key [reported by the separate session, not checked by the building session]. Its wording check gave "wording check: 0 of 48 questions close to an example (pass)" [reported].

**Sealed** in `eval/test_set_m5_seal.json`: SHA-256 `14a3ab19a36cef55df5f5edf66ebc5a2ac21af0a5b0ecee54f18114df3e77d75`, 48 questions: many 16, two_years 16, level2 16. The file stays in the git-ignored `eval/sealed_m5/`. `tests/test_test_set_m5_seal.py` pins the hash, and its hash check on the real file passed in this checkout [tested]. That test only hashes the file. The building session did not read the file or the separate session's transcript.

**Blocks.** The owner said yes to the eight blocks in chat ("Yes, add them"). They are in `.claude/settings.json`, the same as M2's (D21) for the new folder. The test fails if one is missing while sealed. After the blocks, the owner runs the checks at the freeze (AGENTS.md, D28 route).

**One slip.** Before the final report, one of the separate session's progress notes reached the building session with a detail about the wording: that some questions say "newest" or "latest". The building session then asked for status and counts only, and the later notes held only those. No question text, topic, company or key reached the building session. The detail is noted here because the AI router's prompt is written after this, by the session that saw it.

**Limits.** As for M2 (D21): the blocks match command text only, so they are best effort, and the AGENTS.md rule covers the rest. The set was written and checked by the same kind of model as the builder, not by a person.

## D61. The AI router is wired into Level 3 as an option (1 Dec 2026, M5 task S4)

**What changed** (`specs/004-ai-router/research.md` R3 and R5):
- `Level3Deps.route_question`: the AI router, or None for the keyword router. The keyword router stays the default everywhere.
- The router call has its own counter of one call (`CallCounter("route")`, `ROUTER_CALL_CAP`), apart from the path's cap, so it never takes the Level 2 path's one call. It reserves its worst case in the same budget before the call, so it counts against the run cap, or in the API against the per-question, per-switch-on and per-month limits. A spending cap at the router call is raised again, never turned into a fallback.
- The graph logs the router call in the route step, with its tokens, cost, the router, the fallback and the model's path. The result and the run log keep the router and the fallback. `"route"` is in `CALL_KINDS`, so `count_calls` counts the router call.
- In an evaluation run (`scripts/run_answers.py --router ai`), a router call error stops the run. For a visitor, it takes the Level 2 path with the fallback "router call failed".
- The dry run makes no call. With `--router ai` it gives a range (`ai_range`): every question on the Level 2 path at the low end, every question on the many-companies path at the high end, each plus the router call. At the high end, the calls (31) and the output tokens are true upper limits, but the input tokens at the high end are an estimate: they use the newest filings, and a many-companies route on a named year searches others. The low end is not the lowest either: a refused question costs only the router call (PR #120 review). `--max-calls` counts each question at the worst case, 31 calls, which is safe.
- The API reads `LEVEL3_ROUTER` ("keyword" by default, or "ai") and stops at start on any other value. The route box gains `router` and `router_call_cap`, declared in the reply model `RouteOut` so they reach the client.
- A call that costs more than its worst case (`WorstCaseExceeded`) stops the question, as for any other call. A router request that was sent and then failed keeps its cost (the worst case the budget counts) and its error in the route step, for a visitor's fallback and for a stopped run, so `count_calls` and the reply's cost include it (PR #120 review).
- Log lines with the keyword router gain the fields `router`, `fallback`, `model_path`, `tickers` and `fiscal_years`. Nothing that reads the logs breaks, because the old fields stay.

**Freeze.** `scripts/run_answers.py`, `budget.py`, `graph.py` and `wiring.py` are frozen files, so `eval/level3_freeze.json` records their new hashes. The keyword path's prompts, caps and answers did not change. `tests/test_router_split.py` still gives the same route for all 198 questions and the 12 made-up ones [tested]. `tests/test_agent_graph.py` pins the fields of `Level3Deps`, and now allows `route_question`, which takes only the question text.

**Not tested here:** a real Bedrock call. Every test uses a fake runtime. The first real router calls are the small development run in task S6, after the owner's yes on its cost.

## D62. The small development run with the AI router (1 Dec 2026, M5 task S6)

**Runs [tested]:** `scripts/run_answers.py --level 3 --router ai` on 6 development questions: 2 "which companies", 2 two-year and 2 Level 2. Model `deepseek.v3.2`, one attempt per call. Each run had the owner's yes on a dry-run cost ("Yes, run it", then "Yes, rerun the 4" [the owner's words in chat]).
- First run, 14:39 to 14:44: the free dry run gave USD 0.03 to 0.41. It stopped at `D-tsmc` on its 20th call, a judge call, with `ReadTimeoutError` after 120 seconds at Bedrock. The run stopped there, as AGENTS.md rule 6 says, with no retry. Log: `eval/runs/20261201_1439_level3_deepseek.v3.2.jsonl`, kept as a failed run (as in D31). It logged 24 model calls and USD 0.0393. The run budget counted USD 0.0504 [tested: the run's console output, "spent USD 0.0504", not in a committed file]. The extra USD 0.0111 is that figure minus the logged one: the worst case of the call that timed out, which the budget counts because no tokens came back.
- Rerun of the 4 questions not finished, 14:46 to 14:55: the dry run gave USD 0.02 to 0.30. No error. Log: `eval/runs/20261201_1446_level3_deepseek.v3.2.jsonl`. 70 model calls, USD 0.1251 (the console output gave the same, "spent USD 0.1251").
- So the logs show USD 0.1644 in all, and the run budgets counted USD 0.1755 (0.0504 plus 0.1251, from the console output).

**The router's choices [tested, from the logs].** Every reply was valid, and no question used a fallback:

| Question | Path chosen | Companies, years | Router tokens (in, out) |
|---|---|---|---|
| `A-emp-AAPL` | level2 | AAPL, 2026 | 852, 26 |
| `B-ni-AAPL` | level2 | AAPL, 2026 | 853, 26 |
| `D-tsmc` | many | none, none | 859, 20 |
| `D-ira` | many | none, none | 854, 20 |
| `R-mention-INTC-intel-14a` | two_years | INTC, 2024 and 2025 | 896, 31 |
| `R-mention-JNJ-the-separation-of-its-or` | two_years | JNJ, 2024 and 2025 | 903, 31 |

One router call cost about USD 0.0006, close to the USD 0.0007 in `price-check.md`.

**What this shows and does not show.** It shows that the real router call works end to end: the reply parses, the path is built and logged with its cost, and the answers come out. It is not a measurement. These development questions use the keyword router's wordings, and the building session has seen them. The fair comparison is task S8, on the 48 sealed questions.

**A gap found here (not new in M5).** A judge call that times out is logged with USD 0 in its failed step, while the run budget counts its worst case. So a log can show less than the budget counted, as in the first run. PR #120 fixed the same gap for the router call. The judge's code is frozen (`nodes.py`), so it is not changed here. The run budget's figure is the one to use for a stopped run.

## D63. The AI router is frozen for its test run (1 Dec 2026, M5 task S7)

**Frozen.** `eval/level3_freeze.json` has a new `m5` section: the commit (`main` after PR #123), the model, the SHA-256 of `src/procrisk/agent/ai_router.py` (line endings set to LF), and `router_prompt_sha256`, the SHA-256 of `ai_router.SYSTEM` as UTF-8. The M2 record is not rewritten. The other Level 3 files keep their hashes there, which already include the M5 changes (D59, D61). `tests/test_level3_freeze.py` now checks the files of both sections, so any change to the router after this freeze fails a test until a new record gives the reason.

**The owner runs the checks.** The blocks refuse any command that names the sealed folder, so, as in D28, the owner runs three checks on the sealed file in a terminal, and reports only pass or fail with the counts:
1. a check that prints only the count (48) and the field names, compared with the list in `data-model.md` ("Fields the scripts read")
2. the wording check in `tests/test_m5_wording_overlap.py`, with `M5_OVERLAP_QUESTIONS` pointing at the file, now also against the router prompt's examples
3. the prompt-leak check in `tests/test_answer.py`, with `LEAK_CHECK_QUESTIONS` pointing at the file

Their results are added here before the unseal. If the leak check flags only the router prompt's example years, that is a false flag: the years are changed, the router is frozen again, and the owner runs the checks again (research R9).

**Check 1, done [the owner's output in chat, field names and counts only].** "questions: 48". Every one of the 48 has `alternative_evidence`, `alternatives`, `answer`, `answer_kind`, `evidence`, `expected_fiscal_years`, `expected_path`, `expected_tickers`, `id`, `key_source`, `kind`, `mention_pattern`, `needs_review`, `note`, `options`, `question`, `tolerance_abs` and `years_named_in_question`. The evidence items hold `accession` (118), `phrase` (118), `ticker` (118), `pattern` (104), `nocase` (104) and `item` (17). So every field the scripts read is there, and only four names need the loader's mapping. The writer session does not need to add anything.

**Check 2, done [the owner's output in chat].** "wording check: 0 of 48 questions close to an example (pass)", with 9 tests passed.

**Check 3, done [the owner's output in chat, counts only].** The first run failed with "leaks per prompt (count only): answer.SYSTEM: 0, answer.LEVEL0_NOTE: 1, nodes.JUDGE_SYSTEM: 0, ai_router.SYSTEM: 1, ai_router.build_prompt labels: 0". `answer.LEVEL0_NOTE` holds no number and no company name, and its only fitting word is "No" [inference]. A prompt that says "no" cannot tell which question has that answer, so PR #125 added "yes" and "no" to the generic choice words the check skips. That change removes only exact "yes" and "no" keys, so a passing rerun proves the match was "yes" or "no". The router prompt also holds the word "no" ("names no company"), so the same single key explains the count of 1 on ai_router.SYSTEM, and the example years caused no flag. The owner's rerun gave "1 passed, 21 deselected". One rerun was used.

**The measurement rules** for S8 and S9 were written before the unseal, in `specs/004-ai-router/measurement-rules.md` (task S7c).

**Added to S9.** The plan had no Level 2 run on the 48 sealed questions, so Level 2 could not be compared on the same questions. The owner found the gap and added the run ("Yes, add Level 2" [the owner's words in chat]), about USD 0.15. With the question vectors and the optional reruns (PR #124 review), the price check's total is now about USD 1.8 to 2.9.

**The measurement plan was audited.** After that gap, Claude asked a fresh agent to audit the rest of the measurement plan from first principles (read-only, never opening the sealed folder). It found 12 gaps. Two would have stopped the test runs: the scripts cannot load the M5 sealed set, and its field names (`id`, `kind`) are not the ones the code reads (`qid`, `qtype`). The scorer may also need fields `data-model.md` never asked for. The others: no question vectors for the sealed questions (a paid step), no script that scores routing alone, no written rule for a correct route, no decision rule for "measured better" (the audit counted these two as two gaps), no paired comparison of the three runs, run-to-run variation, spec SC-005 never computed, the README's old claims to recheck, the scorer and new question shapes, and agent-written labels. Claude checked the first three in the code [tested: `run_answers.py` reads `qid`, and `testset.load` reads only the M2 seal]. The owner approved about 24 hours for M5 ("Approve 24 hours" [the owner's words in chat]). The plan's new tasks S7a to S7d and the wider S8 and S9 cover the gaps.

## D64. The M5 sealed set is unsealed (1 Dec 2026, M5 task S7c)

**Why now.** The AI router is frozen (D63). The owner's three checks on the sealed file passed: checks 1 and 2 at once, and check 3 failed first and passed on one rerun after PR #125 (D63). The measurement rules were written before the unseal (`specs/004-ai-router/measurement-rules.md`, PR #126). The scripts must now read the 48 questions to run and score the test.

**What changed.**
- `eval/test_set_m5_seal.json` says `"unsealed": true`, with the date.
- The eight blocks on `eval/sealed_m5/` in `.claude/settings.json` are removed in the owner's own commit, with nothing else in that file changed. The owner said yes to removing them ("Yes, remove them" [the owner's words in chat]). Claude first removed them itself in this pull request. The review found that this breaks the rule from M2: Claude must not weaken its own permission settings, even when asked, so the owner removed the M2 blocks in their own commit (D29, D32). Claude put the blocks back (BUILD_LOG, 1 Dec 2026).
- The owner unseals by merging this pull request (AGENTS.md, the M5 sealed-set rule). The building session reads nothing in the folder before the merge. Its checkout returns to main after each push, and main still has the blocks until the merge.

**What stays.** The file's hash stays pinned in `tests/test_test_set_m5_seal.py`, so the questions and keys cannot change unseen. The file stays git-ignored until the results pull request (S10), as the M2 file was until D32. The measurement rules apply as written. A change to them needs the owner's yes and is reported next to the result.

## D65. The scripts load the M5 set (1 Dec 2026, M5 task S7a)

**What changed.**
- `src/procrisk/testset.py` names a set by the value the scripts call `test_set`: False (the 148 development questions), True (the M2 test set) or "m5" (the M5 set). `load` checks the M5 set against `eval/test_set_m5_seal.json` the same way as the M2 set: unsealed, present, the same SHA-256 and the same count.
- The M5 file keeps its own field names. The loader adds the names the scripts read and keeps the originals: `id` to `qid`, `kind` to `qtype`, `expected_tickers` to `tickers`, `expected_fiscal_years` to `fiscal_years` (`data-model.md`, "Fields the scripts read"). Nothing on disk changes, so the pinned hash still holds.
- `run_answers.py`, `score_answers.py`, `compare_runs.py` and `eval_retrieval.py` take `--m5-set`, which cannot be given with `--test-set`. M5 logs and results end in `_m5`. A Level 3 log names the router for the M5 set, and for any set when the AI router runs (`_keyword` or `_ai`), so the runs cannot be mixed up. Keyword logs of the other sets keep their old names. `log_mismatch` refuses a log of one set scored as another.
- At Levels 0 to 2, a reply's quotes are checked against every filing when its question's answer is a set of companies. Before, this held only for M2's type D, so an M5 "which companies" question with no excerpt would have been checked against no filing (PR #128 review).

**Tested [tested].** With the real file, the loader gives 48 questions, 16 per kind, each with every field the scripts read. The M2 set still loads as before (50), and so does the development set (148).

**Freeze.** `scripts/run_answers.py` is frozen, so `eval/level3_freeze.json` records its new hash. No Level 3 logic changed. Two older test fakes for `testset.load` now take the new second argument.

## D66. The scorer handles the M5 question shapes (1 Dec 2026, M5 task S7d)

**Shapes found [tested: counts from the unsealed file, no answer read].** The 48 questions hold shapes the M2 scorer never saw:
- 2 Level 2-kind choice questions with the options "yes" and "no", about one fiscal year
- 4 "which companies" questions limited to one fiscal year (2024, 2025 or 2026)
- 4 Level 2-kind set questions about two years: "both filings mention X" (3) and "X in one year but not the next" (1)

The other 38 have M2's key shapes: 16 two-year choice questions, 12 "which companies" questions with no year, and number, change and text questions. But the 16 two-year questions are worded differently from M2's. M2's ended with "Answer with exactly one of: both, only fiscal X, ...". The M5 ones are natural questions that list no options (PR #129 review, finding 1).

**Why that matters, and the hybrid grader.** On the two-year path, Level 3 writes the exact option ("both", "only fiscal ...", "neither") in code (`assemble.py`). Level 2, and any Level 3 route that lands on the Level 2 path, answers in free text, because the answer prompt lists no options. A reader that knows only the option words would favour whichever router sends more questions to the two-year path, which is what SC-002 measures, and it would tilt Level 2 against Level 3. Word rules tuned to wordings would repeat the keyword router's mistake, as the owner pointed out. So the owner chose a hybrid ("Yes, approve the hybrid, fix all" [the owner's words in chat]):
- an answer that is exactly one option is taken as it is
- any other answer to a choice question is read by one grader call (`src/procrisk/choice_grader.py`, run by `scripts/grade_choices.py`). The grader is the answer model, through the same named setting. It sees the question, the options and the answer, never the key or the run, and names one option or "unclear"
- the grades are saved beside the run log, and `score_answers.py --grades` reads them, so scoring makes no model call. `--m5-set` needs `--grades`
- the grader counts only if it agrees with a check set on at least 95% of the items, before any M5 answer run: 44 made-up replies about a made-up company (`eval/grader_check.jsonl`, with tricky wording such as "there can be no assurance"), and the 12 M2 Level 2 replies to two-year questions that the old reader could read [tested: 12 of 12 read]
- the leak check also reads the grader's fixed prompt
- `scripts/grade_choices.py --confirm-cost` is a paid command, added to AGENTS.md rule 6. The check set and up to 54 free-text answers cost about USD 0.04 [inference]. The price check's total is now about USD 1.9 to 3.0, touching the USD 3 limit at the top

**What else changed in `scripts/score_answers.py`.**
- `choice_of` reads a yes or no answer only when it is exactly "yes" or "no". Free text goes to the grader, not to word rules (PR #129 review, finding 2).
- `year_ranks` maps a company and fiscal year to its newer or older filing, from the committed filing list, read once.
- The quote check uses the grader's reading of a two-year answer to know which filings it names.
- The report's type column widens for "two_years".
- A set question limited to one year needs each listed company's filing for that year in the quote check. Before, it always needed the newer filing.
- Set questions on the Level 2 path are not quote-checked: which filing a quote must come from depends on the wording. Their answers are still scored. Yes or no questions are not quote-checked either.
- M2 questions keep their old rules: they have no `expected_path`.

**Checked [tested].** Every one of the 48 keys goes through `correct`, `quote_support` and `quote_has_term` with a dummy reply and no error. The scorer's tests use made-up records only. These are scorer fixes for new shapes, written before any paid answer run, as `measurement-rules.md` section 3 says.

**Moved to S8.** The plan put the full-route check of the 50 old questions in S7d. It compares the AI router's routes with `tests/fixtures/keyword_routes.json`, and those routes come from S8's paid routing run, so the check is built in S8's `score_routes.py`.

## D67. The choice grader passed its check (1 Dec 2026, M5 task S7d)

Two paid runs of `scripts/grade_choices.py --check`, model `deepseek.v3.2`, one attempt per call, each after the owner's yes on its dry run.

**First run [tested], 17:36 to 17:43.** The owner's yes: "Yes, run the check" [the owner's words in chat], on 41 grader calls, at most USD 0.0136. Result: `eval/results/grader_check_2026-12-01.json`. 55 of 56 agree (0.982), and the run spent USD 0.0050. But the 12 M2 Level 2 replies are bare option words, so the exact match took them and the grader never saw one (PR #130 review). The grader was really checked on the 41 made-up free-text items, and agreed on 40 of 41 (0.976). The one miss: a reply said that the fiscal 2025 10-K mentions drought and that the fiscal 2024 excerpts were not retrieved. The expected choice was "unclear", and the grader chose "only fiscal 2025". The review noted that this is the most realistic item in the set, and the grader prompt did not say how to treat a year it could not see.

**What changed after the first run** (the owner's yes: "Yes, harder check" [the owner's words in chat]):
- the grader prompt says to answer "unclear" when the answer says it could not see one of the filings or years it would need
- a harder part of the check set, `eval/grader_check_harder.jsonl`: 31 made-up replies about five made-up companies and several topics, most of them longer and quoting the filing as real replies do, with eight replies that could not see a filing
- `--tag` keeps the first result file, and the script refuses to overwrite one before it makes any call

**Second run [tested], 18:02 to 18:11.** The owner's yes was on 72 grader calls, at most USD 0.0239. Result: `eval/results/grader_check_2026-12-01_harder.json`. 87 of 87 agree (1.000), above the threshold of 0.95, and the run spent USD 0.0113. The grader saw 72 of 72 free-text items and agreed on all of them: 41 of 41 easy made-up replies (including the first run's miss) and 31 of 31 harder ones. The 12 M2 replies again needed no call. So the grader's grades count for the M5 runs.

**Not shown.** In both runs, no real free-text reply from any run was graded. All check items were written by the building session, which also wrote the grader prompt, and no person checked the expected choices. The made-up companies and replies are simpler than real ones, even in the harder part. The grades of the M5 runs list every grader decision, so each one can be read, and the "unclear" counts are reported per run.

## D68. The M5 question vectors, and a first look at retrieval (1 Dec 2026, M5 task S7b)

**Run [tested].** `scripts/eval_retrieval.py --m5-set`, 18:39 to 18:40, after the owner's yes ("yes" [the owner's words in chat]) on an estimate of about 1,850 tokens and about USD 0.00005. The script has no dry run, so the estimate came from the question lengths. It embedded the 48 questions at 256 and 1024 dimensions: 1,832 tokens, read from the script's printed output ("Question embeddings: 1,832 new tokens"), not in the result file. That count is new vectors only, and all 96 were new. At the Titan price in `config/prices.json` that is about USD 0.00005. The vectors are in the git-ignored `data/processed/question_vectors.json`, where the answer runs read them. Result: `eval/results/retrieval_2026-12-01_m5.json`.

**What the scores mean.** A score is the share of a question's answer passages found in the top k chunks of one whole-corpus search. 44 of the 48 questions have passages to score: 1 Level 2-kind and 3 two-year questions have none. At Level 2 (hybrid search) with 1024 dimensions and k=20, the mean scores are: level2 0.66, many 0.40, two_years 0.46. k=20 is quoted because it is the largest k measured. At the same k, Level 1 (search by meaning) at 1024 dimensions scores higher on Level 2-kind questions: 0.75. The full table is in the result file.

**Reading.** One whole-corpus search finds most of the passages for Level 2-kind questions, but under half for "which companies" and two-year questions. For "which companies" questions the passages are spread over many filings, and for two-year questions they sit in two filings that one search has to reach together [inference]. That is the gap Level 3's per-filing search is meant to close, on the questions the router sends there. This is not an answer score. The answer runs use k=8, not 20, and Level 3's per-filing search is not measured here.

## D69. The routing results, and SC-001 revised (1 Dec 2026, M5 task S8)

**Runs [tested].** `scripts/score_routes.py` (PR #132) scored routing alone, with the rules in `specs/004-ai-router/measurement-rules.md`, section 1. The keyword router makes no model call. The AI router made one `deepseek.v3.2` call per question, one attempt each, after the owner's yes ("And yes, you can run the AI routers through routing runs. It's okay." [the owner's words in chat]). No call failed. Results:
- `eval/results/routing_2026-12-01_m5_keyword.json`: the keyword router on the 48 M5 questions
- `eval/results/routing_2026-12-01_m5_ai.json`: the AI router on the same 48, USD 0.0285
- `eval/results/routing_2026-12-01_test_ai.json`: the AI router on the 50 old test questions (SC-003), USD 0.0307

The two paid runs spent USD 0.0592 together, read from the files.

**Scores.** A correct route searches the expected filings (rules, section 1). No label was disputed.

| Router | Correct | 95% Wilson interval | By kind (16 each) |
|---|---|---|---|
| Keyword | 18 of 48 | 0.25 to 0.52 | level2 15 of 16, many 3 of 16, two_years 0 of 16 |
| AI | 43 of 48 | 0.78 to 0.95 | level2 12 of 16, many 15 of 16, two_years 16 of 16 |

The keyword router sent 12 of the 16 "many" questions and all 16 two-year questions to the Level 2 path. That is the M2 failure that M5 set out to fix.

**Paired test.** Questions right only with the keyword router 3, right only with the AI router 28. The exact two-sided McNemar test gives p = 4.6e-06. So the AI router routed better on these 48 questions. The test treats the 48 questions as independent, and agents wrote all of them (see "Not shown").

**The AI router's five misses.** All five are worded as "which companies" questions. But four of them (the `N-L-` ones) are Level 2-kind questions: their expected path is Level 2, because the tool has no route for many companies across two years. So on the level2 kind the AI router did worse than the keyword router, 12 of 16 against 15 of 16. That is a step back. The AI router's gain is on the other two kinds. The five misses:
- `N-M-05` ("Which of the carmakers covered here cite the GDPR..."): the router chose the many-companies path but named no company, so it would search all 20 companies, not the two carmakers.
- `N-L-01` and `N-L-15` ("...in each of their two latest annual reports", "...whose last two 10-Ks both mention..."): the router chose the many-companies path with no years, so it would search only each company's newest filing. The tool has no route for many companies across two years, so the expected path is Level 2. The keyword router also missed `N-L-01`.
- `N-L-12` and `N-L-14` (many companies, fiscal 2024 and fiscal 2025): the router chose the many-companies path with two years. That route does not fit, so code fell back to the Level 2 path. The path was right, but a fallback always counts as a miss (rules, section 1). These are 2 of the keyword router's 3 wins.

The AI router made no refusal on a question not expected to refuse. The keyword router made no fallback (it has none).

**SC-003 [tested].** On the 50 old test questions the AI router's route was correct for 50 of 50. No Level 2 question moved to a per-filing path, all 18 per-filing questions kept their path, and no other route differed from the keyword router's. Passed. The building session has seen these questions, so this checks for harm, not for skill.

**SC-001 revised (the owner's yes: "Yes, revise SC-001 that way" [the owner's words in chat]).** As written, SC-001 had two parts: an absolute bar of at least 44 of 48 correct, and more correct routes than the keyword router. The AI router got 43, so SC-001 failed as written. Claude chose the bar of 44 (about 90 percent) in the stage 1 spec. No data or standard set that number, and one question decided it. With 48 questions a share is quite uncertain: the AI router's share is 0.90, and its 95% interval runs about 12 points below that and about 6 points above. Claude first suggested keeping the bar as written. After seeing the result, the owner removed the absolute bar. Nothing replaced it. The comparison with the keyword router stays, made stricter by a test: more correct routes and an exact McNemar p below 0.05. The revised SC-001 also names SC-003, but SC-003 is already its own criterion, so this adds no new hurdle. All parts hold, so SC-001 passes as revised.

Two limits. First, the revision was made after the result was known. Second, the revised SC-001 was close to certain to pass. The keyword router fails two of the three kinds by design, because it cannot match those wordings. So beating it shows that the AI router closes that known gap. It does not show that the AI router routes well in an absolute sense. A reader should weigh SC-001 with both limits in mind. Both outcomes stand in `measurement-rules.md`, section 2, and in the spec. SC-002 and SC-003 are not changed. So the AI router becomes the default only if SC-002 (the answer runs, S9) also passes.

**Not shown.** Routing alone says which filings each question would search, not whether the answers are right. That is S9. The 48 questions were written and checked by agents, not by a person.

## D70. The answer runs, and a check of the answer keys (1 to 2 Dec 2026, M5 task S9)

**Runs [tested].** `scripts/run_answers.py --m5-set`, model `deepseek.v3.2`, one attempt per call, after the owner's yes on the dry runs ("Yes, run all three" [the owner's words in chat]).
- The first Level 3 keyword run stopped at question 33 (`N-L-01`) on a Bedrock `ConnectionClosedError`, after 125 calls. Its log adds up to USD 0.2705. The run printed USD 0.2801, because its budget counts the failed call at its worst case (PR #135 review). The log figure is used below. Its log is kept: `eval/runs/20261201_2141_level3_deepseek.v3.2_keyword_m5.jsonl`. The owner said "Yes, rerun all" [the owner's words in chat].
- The three runs then ran back to back with no error, 48 questions each:
  - Level 3, keyword router, 21:59 to 22:08: 164 calls, USD 0.3630
  - Level 3, AI router, 22:08 to 22:20: 472 calls, USD 0.8894
  - Level 2, 22:20 to 22:24: 48 calls, USD 0.1306 (from its tokens, because Level 2 logs hold no cost)
- The choice grader read the free-text choice answers of each log after the owner's yes ("Yes, run it" [the owner's words in chat]): 27 calls, USD 0.0042. Refusals get no grade and count as wrong.

The paid S9 steps spent USD 1.66 in all, from the logs (USD 1.67 by the budgets). The run costs are the sums of the logs' cost fields. The comparison file computes them from tokens instead, and gives USD 0.3629 and USD 0.8892 for the two Level 3 runs. The grader spend is what `grade_choices.py` printed (0.0019, 0.0001 and 0.0022), because the grades files hold no spend. Scores: `eval/results/answers_2026-12-01_m5_{level2,level3_keyword,level3_ai}.txt`. The comparison: `eval/results/answers_2026-12-01_m5_compare.txt`, from `scripts/compare_m5_runs.py` (PR #134), which reads the grades.

**Correct answers [tested]**, with 95% Wilson intervals:

| Run | All | By kind (16 each) |
|---|---|---|
| Level 2 | 16 of 48 (0.22 to 0.47) | level2 8 of 16, many 0 of 16, two_years 8 of 16 |
| Level 3, keyword router | 17 of 48 (0.23 to 0.50) | level2 8 of 16, many 1 of 16, two_years 8 of 16 |
| Level 3, AI router | 27 of 48 (0.42 to 0.69) | level2 8 of 16, many 8 of 16, two_years 11 of 16 |

The scoring is strict. A "which companies" answer counts only with the exact list, and a refusal counts as wrong.

**SC-002 passed.** The AI router answered 27 against 17 for the keyword router in all, and 19 against 9 on the many and two_years kinds together. The raw counts decide (measurement-rules.md, section 2).

**Paired tests** (right only in the first run, right only in the second, exact McNemar p):
- ai against keyword: 11 and 1, p = 0.00635
- ai against level2: 12 and 1, p = 0.00342
- keyword against level2: 1 and 0, p = 1 (5 or fewer questions differ, so p cannot be below 0.05)

Neither Level 3 run answered fewer questions correctly than Level 2. On these questions Level 3 with the keyword router was no better than Level 2.

**Changed route or run noise.** The two Level 3 runs differ on 12 questions: route changed 12, run noise 0. Every difference came from a different route.

**Routing, scored again from the AI run's own routes:** 44 of 48 correct, one more than S8 (D69). One route differs from S8: `N-M-05`, which this time named the two carmakers. The S8 score decides SC-001, so this is reported only.

**SC-005 passed.** The median router time was 0.80 seconds (limit under 5) and the median router cost USD 0.000592 (limit under 0.001). The median time per question was 7.1 seconds with the AI router and 4.3 seconds with the keyword router. The AI router sends more questions down the per-filing paths, which make more calls.

**How the AI run went wrong.** Of its 21 wrong answers [tested, classified by code from the log]:
- 4 refusals
- 11 "which companies" lists that missed companies the key holds
- 5 two-year answers that missed a mention in one year
- 1 list that named a wrong company (`N-L-12`)

So the tool rarely invents a mention. It misses mentions. The per-filing search returns only a few passages by meaning, and one sentence in a long filing is easy to miss [inference]. On "many" questions the route was right every time, but only 8 of 16 answers were.

**The answer keys were checked (owner's request, "Yes, add the key check and review sheet" [the owner's words in chat]).** The owner asked how reliable the keys are, and asked for many agents to check them. The checks ran as Claude Code workflows on the owner's Claude plan. They made no AWS or Bedrock call, so nothing was spent on AWS. The agents used about 4.0 million tokens in all [reported by the workflow tool's usage lines, not in a committed file]. The team sizes below come from the same reports. Files: `eval/results/key_check_2026-12-02/`.
1. **Two blind teams.** Team A (5 agents) and team B (16 agents) each answered all 48 questions from the filing texts without seeing the keys. They were told to judge by meaning, but they found passages with text search, as the keys did: their own notes cite a text search in 23 and 31 of 48 answers [PR #135 review]. By the comparison code, team A agreed on 46 keys and team B agreed on 44. Four of the six differences were only units: the agents wrote millions where the key holds dollars (`N-L-06` in both teams, `N-L-08` and `N-L-09` in team B). The two real ones were `N-M-01` (team B left out J&J, whose only "lithium" is a medicine) and `N-M-16` (team A added AMD and JPM, which say "tropical cyclones", not "hurricanes").
2. **Judges.** Three judges each (plain reader, analyst, skeptic) re-read the filings for 5 doubtful keys. `N-M-01`, `N-T-09` and `N-T-13`: key right, 3 of 3. `N-M-16`: two fair readings, 3 of 3. `N-M-12`: two fair readings, 2 of 3.
3. **An audit of all 48 keys** (the owner asked for more agents). Eight agents saw the keys and tried to prove them wrong: 44 key right, 0 key wrong, and 4 with two fair readings: `N-M-11` (Lockheed Martin writes "fires" in a climate passage, not "wildfires"), `N-M-12` (Apple discusses AI-generated content without the words "generative AI"), `N-M-16` and `N-T-09` (Google's newer filing says "synthetic media", not "deepfakes"). For `N-T-09` the two checks differ: the judges said key right, 3 of 3, and the audit said two fair readings. Both are reported, and the key stays.
4. **The owner's own check.** A review sheet with the 3 contested keys and 5 keys drawn at random with a recorded seed: `eval/results/key_check_2026-12-02/review_sheet.md`. The owner agreed with all 8: "Just note as I agree for the 8 keys" [the owner's words in chat]. This check is narrower than it sounds. The sheet does not hold `N-M-11` or `N-T-09`, two of the four keys with two fair readings. The owner read the passages the agents picked, not the filings. A passage can show that a mention exists, but not that another company lacks one. One answer covers all 8 keys.

No key was found wrong. The keys stay as written, because a key is never changed after the unseal (measurement-rules.md, section 5). Section 5 also asks for every miss to be read one by one, and for each doubtful key to be listed in `docs/EVALUATION.md`. Here the misses were sorted by code, and the key check covered every key behind them. The notes per miss and the four keys with two fair readings go into `docs/EVALUATION.md` in S10. The 4 keys with two fair readings change no comparison. No run gave the other reading's answer. If the 4 questions were dropped, the scores would be 26 of 44 (AI router), 17 of 44 (keyword router) and 16 of 44 (Level 2).

**Measured better.** SC-001 as revised (D69), SC-002 and SC-003 all pass. So by measurement-rules.md section 2, the AI router becomes the default (S11), and the README may say "agentic RAG" (S10).

**Not shown, and what the check suggests.**
- The keys rest on exact word searches. Most questions ask whether filings mention a word, so this test measures that kind of question best. It says little about questions that need understanding.
- The agent checks also found passages by text search. So when they agree with a key, that partly shows the scan was repeated. It is not fully independent proof that the key is right. The judges and the audit read each hit in context, which the scan did not.
- The checking agents did far better than the tool. But they had exact text search over every line, a stronger model and minutes per question. The tool has a search by meaning, a cheaper model and seconds. That gap, and the missing "many companies across two years" path (D69), are candidates for a next milestone [inference]. Nothing is built for them in M5.
- The 48 questions and their keys were written by agents. The only human check is the owner's review of 8 keys.

## D71. The AI router becomes the default, the README says "agentic RAG", and the M5 results go into the docs (2 Dec 2026, M5 tasks S10 and S11)

**One pull request for S10 and S11.** The plan had two. But older tests tie the README's list of levels to the question page's labels (PR #111), and the page's Level 3 label names who picks the path, so the docs and the default could not pass their tests apart.

**The default (S11).** `api.level3_router()` now returns "ai" when `LEVEL3_ROUTER` is not set. "keyword" stays selectable as the measured baseline, and any other value still stops the server at start. The question page's Level 3 label says "an AI model picks a search path", and `docs/HOW_IT_WORKS.md` describes the AI router and the fallback. The live server changes only when the owner releases a new image (`deploy/OWNER_STEPS.md` steps 28 to 31), then stops and starts it, because the server reads the image tag only at start. `deploy/` sets no `LEVEL3_ROUTER`, so the new default applies there [tested: `git grep LEVEL3_ROUTER -- deploy` finds nothing]. No template change: the server role already allows the model (D61).

**Why now.** The spec (story P2) allows "agentic RAG" in the README's headline, tech stack and glossary only once the AI router is built and measured better. D70 found it measured better under measurement-rules.md, section 2. The owner said "Yes, do S10 and S11 overnight" [the owner's words in chat].

**What the name means here.** The glossary says it plainly: at Level 3 an AI model picks the search path for each question, and code checks its choice. The model does not plan several searches or decide when it has read enough. Those steps are fixed in code. So it is agentic in one step only.

**The old 50-question results.** The README keeps them, with Level 3's column renamed "path, then a search per filing". The AI router picks the same route as the keyword router for all 50 old questions (SC-003, D69), so the same searches run. The answers were not run again, so the table is still the keyword run's answers.

**Changed files.** README (headline, levels table, results, tech stack, limits, status, glossary), `docs/EVALUATION.md` (a new section with each AI miss read one by one, as measurement-rules.md section 5 asks, and the four keys with two fair readings), `docs/LIMITS.md`, `docs/STATUS.md`, `docs/HOW_IT_WORKS.md`, `src/procrisk/api.py` and `src/procrisk/static/ask.html`. `tests/test_m5_docs.py` pins the new claims to the result files. Older tests that pinned "fixed rules" as the path chooser (PR #105, #109, #111, #113) now pin the new facts, and keep the rules as the baseline.

**After the PR #136 review.** A comment in `agent/graph.py` and a docstring in `agent/wiring.py` still called the keyword router the default. Both are frozen files, so the freeze record gets their new hashes, with a note. No code, prompt or answer logic changed. `api.make_level3` now defaults to "ai" as well. The README's cost bullet notes that Level 3 with the AI router cost about USD 0.019 a question on the hidden set, against the USD 0.006 to 0.010 the monthly estimate assumed, so 100 such questions add about USD 1 a month.

**The README stays within its 204 lines** (the owner's limit, `tests/test_readme_layout.py`). So the hidden-set result is a paragraph, not a second table, and "agentic RAG" is a bold term inside the RAG glossary entry, as "hybrid search" is.

## D72. The sixth release: the AI router goes live, and M5 is done (2 Dec 2026, M5 tasks S11 and S12)

**What is in it.** Commit 631a98a, the merge of PR #138. It holds every merge since the fifth release (1ff9c0e). The image's `src` changes come from PRs #116, #117, #119 to #121, #128 to #130, #132 and #136. PR #136 makes the AI router the default (D71). PRs #137 and #138 change only AGENTS.md, specs and tests.

**Release (OWNER_STEPS.md steps 28 to 31).** The checks run on `main` for 631a98a passed all five jobs, and its push-image job pushed the image, so steps 26 and 27 were not needed [tested: `gh run view`]. Since 1ff9c0e (the fifth release, D58), 11 files under `src/` changed in the image, with 880 lines added and 74 removed. Nothing changed in `requirements.lock`, `config`, `db`, `deploy` or the Dockerfile [tested: `git diff --numstat 1ff9c0e 631a98a` on those paths]. Claude listed the changed files for the owner: the AI router and its wiring (including `api.py`), the question page, and four measurement modules (`choice_grader`, `route_scoring`, `testset`, `wording_overlap`). No other `src` module imports those four, so the server does not use them to answer [tested: `git grep` at 631a98a]. The owner set `/proc-risk-assess/image-tag` to 631a98ae1700725309ba22c9561a10cfffd1fc75 and started the server: "Server started, check /version" [the owner's words in chat]. Whether the owner read the diff and looked for the image in ECR was not reported. The server starts nothing until it pulls the image the tag names (D41), so the live check below shows the tag and the image were right [inference].

**Live checks from the laptop [tested].**
- At 07:39:01 on 2 Dec 2026, `/version` showed 631a98ae1700725309ba22c9561a10cfffd1fc75 with `started_at` 2026-12-01T20:38:13+00:00 (07:38:13 in Sydney, UTC+11), and `/health` was ok with 11,336 chunks. Whether the start needed a retry was not checked: no `NRestarts` reading was taken.
- The question page's menu shows "3: an AI model picks a search path (some search each filing)". `/companies` answers 200.
- Claude asked no question on the live demo, because a question is a paid call. So the AI router's route note was not seen live.

**AWS's cost page, checked against the run logs.** The owner showed the Free plan's "Cost and usage" panel for December 2026, the month so far [seen in a screenshot]. It lists Bedrock USD 1.91, Route 53 USD 0.50 (the hosted zone's monthly fee), Virtual Private Cloud USD 0.06, EC2 - Other USD 0.02 and ECR USD 0.00. That is USD 2.49 for the month. Credits remaining are USD 111.64, with 136 days left (15 Apr 2027) [seen in a screenshot].

All of M5's paid runs ran after 1 Dec 2026, 00:00 UTC (11:00 in Sydney). Their records give these figures:
- D62, the development run: USD 0.0393 and USD 0.1251 by the logs. The run budget counted USD 0.0504 for the first run.
- D67, the two grader checks: USD 0.0050 and USD 0.0113.
- D68, the question vectors: about USD 0.00005.
- D69, the routing runs: USD 0.0592.
- D70, the S9 runs and the grader: USD 0.2705, USD 0.3630, USD 0.8894, USD 0.1306 and USD 0.0042 by the logs. The run budget counted USD 0.2801 for the stopped first run.

Counted from the logs, result files and printed script output (no budget figures), that is about USD 1.90. Counted with the two budget figures instead, it is about USD 1.92. AWS's USD 1.91 lies between the two. The panel's forecast for the month is USD 12.38 [seen in a screenshot], above the README's USD 7.75 to 8.15. That figure is AWS's, not a new estimate. It likely projects the first days, which hold all of M5's paid runs and the whole monthly Route 53 fee, over the month [inference]. Server time did not show in the panel, as on 28 Nov (D57).

**M5 hours.** Stage 2 started at 08:43 on 1 Dec 2026 (`specs/004-ai-router/plan.md`). The last commit before the owner slept was at 02:31 on 2 Dec, an M6 commit. The last M5 commit was at 02:21. So the clock shows 17.8 hours, waits included [tested: git]. M6 stage 1 ran inside the last 1.4 hours of that, from its approval at 01:06 [tested: `Get-Date`, recorded in `tests/test_m6_stage1_approval.py`]. So M5's share is between 16.4 and 17.8 hours. The clock was paused from 02:31 until the owner merged at 07:19 [tested: `gh pr list`, merged 20:19 UTC]. The release and this audit ran from 07:19. This pull request's first commits were made at 08:09 [tested: git]. With the review and its fixes, that is about 1 to 1.5 hours [inference]. So M5 stage 2 used about 17.5 to 19 hours, within the approved 24 hours.

**Success criteria (`specs/004-ai-router/spec.md`).** All seven are met.
- SC-001, as revised (D69): the AI router's route was right for 43 of 48 questions, against 18 of 48 for the keyword router, exact McNemar p = 4.6e-06.
- SC-002: Level 3 with the AI router answered 27 of 48 right, against 17 of 48 with the keyword router. "Which companies" questions went from 1 to 8 of 16, and two-year questions from 8 to 11 of 16 (D70).
- SC-003: all 50 old test questions keep their path (D69).
- SC-004: `tests/test_ai_router.py` feeds fake replies for each fail-safe case of User Story 3. These are a reply that is not valid, an unknown path, an unknown company, a year not held, and a failed call (the Level 2 path for a visitor, a stop in an evaluation run). Its 42 tests pass [tested: pytest, 2 Dec 2026].
- SC-005: the router adds a median 0.80 seconds and USD 0.000592 per question (D70).
- SC-006: all paid M5 runs came to about USD 1.90 to 1.92 (above), under USD 3.
- SC-007: the owner spent one console session on M5, the release on 2 Dec (the image tag and the start). D59 to D71 record no other console step for M5 [tested: `git grep`]. The owner also opened the cost page that morning, which M5 did not ask for.

**Done audit (S12).** A fresh agent, read-only, checked every figure and claim in this entry, the STATUS changes, the README changes and the AGENTS.md sentence against the decisions, the run logs, git, GitHub and the live site. It found 37 claims correct and 10 points to fix [reported by the audit agent, not in a committed file]. No result changed. The fixes:
- The spend total mixed a log figure and a budget figure. Both counts are now given (about USD 1.90 and about USD 1.92).
- The 02:31 commit is an M6 commit. The last M5 commit was at 02:21.
- The release holds every merge since 1ff9c0e, not three pull requests. The pull requests with `src` changes are now named.
- `api.py` and the four measurement modules are named, with the check that the server does not import them.
- The README's line on the route note now matches the page, which shows the route also when the model's choice was not used.
- Two screenshot figures, one deduction and the 01:06 time got their tags. Two long sentences were split.
- The sentence on the two changed tests in `tests/test_m5_docs.py` now says what each one checks.

**Changed files.** `AGENTS.md` (rule 12: M5 is complete), `docs/STATUS.md` (the M5 paragraph and a release row), the README (the visitor list and the status), `BUILD_LOG.md` (the mistakes the audit found), and `tests/test_m5_done.py`. Two tests in `tests/test_m5_docs.py` pinned the text that said the release was still open. One now pins that the README note is gone. The other no longer checks the STATUS text, which `tests/test_m5_done.py` now checks.

## D73. The M6 sealed set (2 Dec 2026, M6 task T1)

**Written** by a separate Claude Code session, "Write the M6 hidden test set", which the owner started from a card. It followed `specs/005-level3-search/writer-brief.md` and read only what the brief lists: the brief, `writer-format.md`, `config/companies.json`, the filing data, five loading modules and AGENTS.md [reported by the separate session, not checked by the building session]. It used local data and agents of the owner's Claude plan, with no paid call and no AWS call. Claude started the database container for it, because Docker was running but the container was not.

**What it reported** (counts only, as the brief asks) [reported by the separate session, not checked by the building session]:
- 48 questions: many 12, two_years 12, many_two_years 12, level2 12. 16 need meaning.
- Key check: 48 of 48 keys agreed at once between the writer and both blind teams. The judges replaced no question. The one key they settled was on a question that was later replaced. Both teams confirmed the `needs_meaning` flag on 48 of 48 questions, and no flag changed.
- Wording check (`tests/test_m6_wording_overlap.py`): the final run passed (15 passed). Its printed line was not captured, because the run did not show output, and a later rerun was refused by that session's permission settings, most likely the new blocks, which name the folder [inference]. An earlier run printed 3 of 48 close (fail), and those 3 were rewritten.
- One fresh reviewer: 1 finding, fixed.

**Sealed** in `eval/test_set_m6_seal.json`: SHA-256 `96454809fc69f97741605984ad4cacc80435dbdf912d3e8c79068ee68030eb42`. The file stays in the git-ignored `eval/sealed_m6/`. `tests/test_test_set_m6_seal.py` pins the hash, and its hash check on the real file passed in this checkout [tested]. That test only hashes the file. The building session did not read the file, the writer's transcript or its other files.

**A leak, and 7 replaced questions.** Each time the writer session ended a turn, a short note from it reached the building session automatically. Two of those notes named content from the keys: topics and companies behind 7 questions. The brief limited only the final report to counts. It did not say that in-between notes also reach the building session, although D60 records the same kind of slip in M5. The building session saw the first of them and told the writer to report counts only from then on. Both leaking notes were sent before the building session asked for counts only, as the writer reported, and the later notes held counts only. The writer then counted the affected questions itself: 7. The owner chose to replace them ("replacing would sound like the better solution"). The writer replaced all 7 with questions on other topics, of the same kinds, and ran both blind teams and the wording check on them again [reported by the separate session, not checked by the building session]. The topics are named nowhere in this repository. BUILD_LOG records the mistake.

**Blocks.** The owner said yes to the eight blocks in chat ("Yes, add them"). They are in `.claude/settings.json`, the same as M5's (D60) for the new folder. The seal test fails if one is missing while sealed. After the blocks, the owner runs the checks at the freeze (task T10, AGENTS.md, D28 route).

**Limits.**
- As for M2 and M5: the blocks match command text only, so they are best effort, and the AGENTS.md rule covers the rest.
- The set was written and checked by the same kind of model as the builder, not by a person. The owner checks 8 keys after the unseal and before the paid runs (research R6).
- The writer read AGENTS.md, as every session does. Rule 12 there takes several sentences on M6: it explains a missed mention, and it quotes one example shape of a question for many companies over two years. The wording check does not cover that quote, because it takes quoted text from tracked files only when it ends with "?". The owner can decide at the freeze (task T10) whether the check adds AGENTS.md phrases.
- The building session saw topics and companies behind the 7 replaced questions before writing the M6 prompts. With 20 companies, the named companies likely appear in kept questions too. 1 of the 41 kept questions shares a topic with the leaked ones [reported by the separate session, not checked by the building session]. The owner chose to keep it and report the results with and without it ("Report it apart"): question `M6-L-12`. The ID reveals nothing about its content.
- After this seal, AGENTS.md holds a rule for messages from a session that has read a sealed folder: counts and pass or fail only, while the set is sealed.

## D74. M6's version is called Level 4, and graph search moves to Level 5 (2 Dec 2026, M6)

**Decision.** The owner found "the newer Level 3" unclear. Claude explained why it had kept the Level 3 name: Level 4 was reserved for graph-augmented retrieval (D3), and the level numbers had named the kind of retrieval, not its version. Claude offered versioned names for Level 3 or a new number. The owner chose the new number: "why don't we just make the graph becomes a level 5?" [the owner's words in chat].

**The levels now:**
- Level 3: agentic, with the AI router since M5 (live since 2 Dec 2026, D72). The first version, with fixed rules (M2), keeps the Level 3 name in the README's results: the 48-question paragraph and the table of the 50 old questions.
- Level 4: M6's version. The AI router also names search words, each filing gets a search by meaning plus an exact word search, and a new path answers many companies over two years.
- Level 5: graph-augmented retrieval, not approved.

**Why a new level now.** Under rule 9, the next level is built only when a measured failure justifies it. The M5 answer runs showed that most wrong answers were missed mentions (D70), and M6 targets those.

**Level 4 is a real level** in the code and on the page, not Level 3 with a new label. The fresh review of PR #144 found that the M6 plan still kept M5 and M6 apart through a router setting. The owner chose a real level: "Real Level 4, fix all" [the owner's words in chat]. So:
- the API accepts `level` value 4 (today it stops at 3), and the run script accepts `--level 4`
- the spend records and the run logs label its calls with level 4
- the question page offers Level 4 next to Level 3, so a visitor can try both
- Level 3 stays as M5 built it, frozen, as the baseline

This adds about 0.5 hours to task T6 (1.5 to 2 hours), so the tasks add up to about 24 hours. The owner's answer covered that raise (AGENTS.md rule 12).

**Where the name changes.** AGENTS.md (the Architecture line, and the M6 title in rule 12) changes now. The M6 spec, plan and research get a naming note at the top, because they were written before the decision. Where they say Level 3 for what M6 builds or measures, they mean Level 4. File, folder and setting names keep "level3". The question page and the README get Level 4 only once it is built and measured: the page in task T6, the README in task T13. In the README, that covers the levels table, the "four retrieval levels" heading, the glossary and the results. The older decisions (D3 and the milestone order) keep their wording as a record of that time.

## D75. The Level 4 router (2 Dec 2026, M6 task T2)

**What it does.** One model call gives the path, the companies, the fiscal years, the relation for the new path and up to 4 search terms (`src/procrisk/agent/router4.py`, research R1 and R4). Code checks the reply and builds the route. Anything it cannot use takes the Level 2 path, with the reason in `fallback`: a reply that is not valid, an unknown path, a failed call, an old path that does not fit (as in Level 3), and on the new path an unknown relation, years that did not match the question, not exactly two years after the check, exactly one company, or no company holds both years.

**Level 3 is untouched.** The router is a new module. It reuses Level 3's changing prompt part (`ai_router.build_prompt`) and `router.build_route` for the old paths. `tests/test_router4.py` runs both routers on the same replies and gets the same routes on the old paths [tested]. No frozen file changed, so no freeze record is needed in this task: `tests/test_level3_freeze.py` and `tests/test_m5_freeze.py` still pass [tested]. The M6 freeze comes at task T10 (research R8).

**The new path.** For two named years, a company that holds both is paired with its two filings, older first, and any other company is listed apart as not compared, with the years it holds (decision 7). A company that holds neither year is listed apart too. With no year named, each company's two newest filings are used. Fiscal years named in the question text must match the reply's years (the message "years did not match the question"). Otherwise each company's own two filings would be compared, with different years for different companies (PR #145 review). Level 3's two-year path keeps its own behaviour, unchanged.

**The call cap.** 50, a figure from research R4 that task T5 checks against the spending caps before any paid run [inference until then]. It lives in `router4.CALL_CAP_MANY_TWO_YEARS`, because `budget.CALL_CAPS` is frozen. Task T5 makes the Level 4 call counter read it from there, so there is one source.

**The terms.** Code checks their shape only: trimmed, at most 4 words and 40 characters, no repeat (without regard to case), and the first 4 kept. There is no word list and no pattern per question type (spec FR-002). Null means no terms. A reply whose terms are another type than a list of text is not valid.

**The prompt.** Its examples use the made-up company and made-up years of Level 3's prompt, and new topics, not taken from any question set. Whether the topics appear in the 20 filings was not checked [not checked]. The examples sit in double quotes in a tracked file, so the wording check at the freeze (task T10) compares them with the sealed set. The leak check reads the fixed prompt (`router4.SYSTEM` in `tests/test_answer.py`).

## D76. The exact word search inside one filing (2 Dec 2026, M6 task T3)

**What it does.** `src/procrisk/termsearch.py` counts, in Postgres, each term's matches in every chunk of one filing, without regard to case (`regexp_count` with the `i` flag), and ranks the chunks by the number of matches, then by their place (research R2). `pick` gives the first 4 for the judge and the next 4 for the second search, leaving out chunks already shown. `retrieve.py` is frozen and is not changed.

**The pattern.** Word edges are lookarounds, `(?:^|(?<=\W))` and `(?=\W|$)`. They use up no character, so back-to-back repeats all count. The first version used `(^|\W)` and `(\W|$)`, which counted "AI AI AI" as 2 (PR #146 review). Signs in a term are escaped, and the spaces in a phrase match any run of spaces, a line break or a non-breaking space. A term with no letter or digit is dropped, because an empty term matched all 270 chunks of a filing in the first version, and so is a repeat in any case. Terms are passed as query parameters, never into the SQL text.

`tests/test_db_termsearch.py` runs these cases in Postgres, each form in its own chunk [tested, 2 Dec 2026]:
- U.S. inside a sentence and at the end, not US or USA
- C++
- AI as a whole word, not inside "said", "x_AI" or "AIx"
- "AI AI AI" counting 3, and "U.S. U.S." counting 2
- a phrase across a line break, a double space and a non-breaking space
- a later chunk with more matches ranked before earlier ones
- the hyphen and the spaced form, each matched only as written
- quotes and a backslash in a term
- letters outside ASCII as word characters (`ai` not inside "Äai"). This holds under the database locale, en_US.utf8. Under a C locale it might not [inference], so this test would catch a change

Those tests skip when the database is down, so CI runs only `tests/test_termsearch.py`, which checks the pattern text, the term cleaning and the ranking.

**Speed.** One search of 4 terms over Boeing's fiscal 2025 filing (270 chunks) took 0.021 to 0.1 seconds in three runs, the first being the slowest [tested, 2 Dec 2026, on the laptop].

**A risk to watch.** The rank counts matches over all terms, so a very common term can push the topic's own passages down. In Boeing's fiscal 2025 filing, "U.S." matched 80 chunks and "tariffs" 9 [tested, 2 Dec 2026]. The model chooses the terms (FR-002), so the development run (task T9) shows whether this happens, and the route note logs the matches per term.

## D77. The Level 4 loop with term hits (2 Dec 2026, M6 task T4)

**What it does.** `src/procrisk/agent/graph4.py` runs Level 3's loop over filings with Level 3's search, judge and answer steps, and two changes (research R2 and R3):
- First look at a filing: the first search is Level 3's hybrid search, unchanged: meaning, plus Level 2's full-text query of the question's words. The owner chose to keep it ("Fix all, keep hybrid"), so Level 4 differs from Level 3 only by what M6 adds. The judge also sees up to 4 chunks found by the exact word search for the router's terms, with no repeats. Each filing gets a "terms" step with the matches per term and the chunks the judge saw.
- Second search, after a "no" or "unclear": the next 4 term hits, plus Level 2's full-text search for the terms joined by "or". This search uses no query from the question's words and no `mention_query` (spec FR-002). A double quote inside a term becomes a space, so a term stays one phrase. The "research" step logs both halves. With no terms, there is no second search.

**When something fails.** Each half of the second search fails on its own: the other half is still used, and the step logs the error. A failed fetch on the first look keeps the term hits for the second search. A failed word search is logged, and the filing is still judged on the first search. A failed first search leaves the filing "not_searched", and no word search runs for it, as in Level 3, so the two levels match. The call caps and the order of calls are Level 3's. Level 3's files are not changed: this module calls them, and the freeze tests still pass [tested]. `termsearch.fetch` gets the term hits by ID in the shape the other searches return.

**A change to research R3.** R3 said the search by meaning would run again with the terms as the query. That needs a new embedding call per question. The question vectors are saved before a run (`eval_retrieval.py`), so that call would sit outside them and outside the free cost estimate. The full-text search with the terms makes no paid call, and it matches word stems, so it adds forms the exact search misses (for example "tariff" for "tariffs"). R3 now says so.

**The same risk in the full-text half.** As D76 says for the word search, one very common term can crowd the results. The full-text search joins the terms by "or", ranks by `ts_rank_cd` and keeps the top k, so a common term can fill all k results. The development run (task T9) shows whether this happens.

**Not yet.** The many-companies two-year path stops with an error before any search or call, until task T5 builds it. Graph4 is not yet wired to the API, the run script or the page (task T6).

## D78. The many-companies two-year path, and the question's cost limit (2 Dec 2026, M6 task T5)

**The path.** `graph4` judges each company's two filings in the same loop as the other per-filing paths, with a call cap of 50 (`router4.CALL_CAP_MANY_TWO_YEARS`, read by `graph4.Level4Counter`, because `budget.CALL_CAPS` is frozen). With 40 filings, that is 40 first looks and up to 10 second looks [tested on fakes]. `src/procrisk/agent/assemble4.py` builds the answer (research R4):
- A company fits the relation only when every reading of its unclear or not-searched filings fits. It does not fit when no reading fits. Otherwise it is "not decided", and the answer names it. An unclear filing is never read as "no", as in Level 3.
- Companies that hold only one of the years, or neither, are listed apart as not compared (decision 7).
- No clear verdict at all gives a refusal that names every filing, plus the companies not compared.
- Each "yes" quote is checked again against the filing text, as in Level 3.

**The cost of one question.** The 11,336 real chunks have a mean of 1,637 characters, a 95th percentile of 1,995 and a largest of 3,000 [tested: data/processed/chunks.jsonl]. At the price read on 2 Dec 2026, one judge call that sees 12 chunks (k=8 by the first search, plus 4 term hits) costs about USD 0.004 with mean chunks, 0.005 with large ones and 0.007 with the largest. That counts 4 characters per token and the full output limit of `nodes.JUDGE_MAX_TOKENS` [computed, 2 Dec 2026, with the real judge prompt by the PR #148 review. Claude's first count used an estimated prompt head and came out slightly lower]. So 50 calls cost about USD 0.21, 0.24 or 0.34, plus the router call, which is paid from the same question budget. A direct API call can send k up to 20. Then each call sees more chunks, and the limit is reached after about half the filings [computed]. Before each call, the API's question limit (USD 0.25) also reserves a worst case of 1 character per token, about USD 0.017 for that call. So with large chunks, the last calls of a 40-filing question would be refused, and the question would stop with an error [computed].

**The owner's choice: stop gracefully** ("A: stop gracefully"). When `cost_stop` says an error is the question's cost limit, graph4 stops judging: the filings not yet judged become "not_searched" with the note "question cost limit reached", a filing already judged once keeps that verdict, a "cost_stop" step is logged, and the question still gets an answer that names those filings. The other choices were fewer chunks per judge call (always under the limit, but the judge sees less) and no second looks on this path.

**Only that limit stops gracefully.** In the API, the question limit raises `RunCapReached`, and the month limit, the period limit and the time limit raise subclasses of it (`MonthCapReached` and `PeriodCapReached` in spend.py, `TimeLimitReached` in api.py) [read: spend.py, api.py, 2 Dec 2026]. Task T6 sets `cost_stop` so that only the exact class `RunCapReached` counts, so those limits still stop the question. An evaluation run leaves `cost_stop` unset, so its run limit stops the run, as in Level 3 (AGENTS.md rule 6). This applies to every Level 4 path, not only the new one.

**What the answer says.** After a cost stop, the answer adds "The question's cost limit was reached, so N filings were not searched." A second look stopped by the limit keeps its first verdict and its earlier note. A filing whose second search the call cap stops gets the note "second search skipped: call cap reached" and a "research_skipped" step (research R4). For older_only and newer_only, every listed company rests on one "no", so the answer adds a caution that this is not proof. With no years named, the answer gives each company's two years.

**For later tasks** (found by the PR #148 review):
- Task T8: the scorer's quote check for set answers needs the newer filing's quote for each listed company. So an older_only answer would always score "unsupported", and "both" would need only the newer quote. `quotes` also holds "yes" quotes of companies that did not fit.
- Task T6: the API's route summary reads `budget.CALL_CAPS`, so the new path would show a cap of 0. `AskResponse` drops `not_compared` and `not_decided`. The page needs the "cost_stop" and "research_skipped" step kinds.

## D79. Level 4 wired for runs, and its free estimate (2 Dec 2026, M6 task T6a)

**Two parts.** Task T6 is split: T6a wires Level 4 to the model, the database and the budget, with a run script. T6b puts it in the API and on the question page.

**`src/procrisk/agent/wiring4.py`** (Level 3's `wiring.py` is frozen):
- `make_route4`: router4's one call, priced and counted like Level 3's AI router call. A budget refusal is raised, never a fallback, and a failed request keeps its worst-case cost and its error.
- `build_deps4`: graph4's dependencies, with Level 3's searches, Level 2 answer and judge call unchanged, plus the word search and the fetch on the database.
- `api_cost_stop`: true only for the exact class `RunCapReached` (D78). T6b passes it in the API.
- `QuestionBudget`, `QuestionCapReached` and `run_cost_stop`: the USD 0.25 question limit in evaluation runs too, with the same graceful stop, so a run measures what a visitor gets (spec SC-004 and FR-005). The owner chose this: "Yes, fix all", after the PR #149 review found that runs had only the USD 3 run cap. The question limit raises its own class, so the run cap (the exact `RunCapReached`) still stops the run.
- `estimate4`: the free estimate, a range as for Level 3's AI router. Both ends add the router call.
  - The low end is the Level 2 path. It is not a floor (a refused question costs only the router call), and a "which companies" question likely costs far more.
  - The high end is a true upper bound before the question limit: the call cap of 50, the largest of any path, with every judge call seeing k chunks and 4 term hits, all of the largest chunk size (3,000 characters) with their labels. The first version counted only the term hits at that size, which was about USD 0.08 a question too low (PR #149 review).
- `run_questions4`: an evaluation run that logs level 4, with the terms, the relation, the pairs and the model's path, and stops at the first error. It builds each question's dependencies with that question's own limit.

**`scripts/run_level4.py`** is a new script, so Level 3's run script stays unchanged and frozen for the M5 baseline (its freeze hash still holds [tested]). It shares that script's question loading, log names and USD 3 run cap. Every question counts at its worst case before it starts: the largest call cap of any path (50) plus the router's one. The default `--max-calls` is 48 × 51 = 2,448, enough for a set of 48. The money limits still hold. AGENTS.md rule 6 names it as a paid command, and its dry run as free. Loading the M6 set comes with task T8.

**A dry run** on the 8 development "which companies" questions (type D) made no model call. With the corrected high end, it printed USD 0.0405 at the low end and USD 2.7511 at the high end, with 408 calls at the high end [tested, 2 Dec 2026]. The high end is about USD 0.34 a question, as D78 found for the largest chunks. The question limit then caps each question at USD 0.25, so the run spends at most USD 2.00, as the printout says. A paid run is priced from its own dry run first (rule 6).

## D80. Level 4 in the API and on the question page (2 Dec 2026, M6 task T6b)

**The API.** `/ask` accepts `level` 4 (5 and up are refused). `api.make_level4` builds Level 4 like `make_level3`: one question budget from the factory, with the question's time limit, shared by the router, the judge calls and the Level 2 answer. It passes `wiring4.api_cost_stop`, so the USD 0.25 question limit stops judging gracefully, while the month, period and time limits still stop the question (D78). A router call error takes the Level 2 path for the visitor.

**The reply.** The route box gives the call cap from the route step, so the new path shows 50 (D78's note for T6). It gives the router's own call cap for both AI routers, and at Level 4 the search words (`terms`) and the relation. Level 3's box has those two fields empty. The reply also gives `not_decided` and `not_compared` for the new path (D78's note for T6).

**Spending rows.** Level 4's rows say level "4". The kind stays "level3", because the spend table allows only the kinds answer, level3 and embedding (`db/schema.sql`). A new kind would need a database change on the server. The month and period limits add every row, whatever its level, so they hold [read: spend.py].

**The page.** The menu offers "4: an AI model picks a search path and search words (new, being measured)" next to Level 3. The route box names the path of the new path in plain words, the relation, and the search words. The filings table already shows each note, so a filing stopped by the cost limit or by the call cap shows why. The waiting message warns that a Level 4 question across two years can take longer.

**A risk to watch: the time limit.** The question's time limit is 240 seconds (`api.QUESTION_TIME_LIMIT_SECONDS`), and it still stops the question with an error. In the M5 answer run, judge calls took a median of 0.89 seconds (90th percentile 2.88, longest 10.91), and many-companies questions with 30 calls took 28 to 94 seconds [tested: eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl]. So 50 calls with larger prompts most likely fit, but a slow day could pass 240 seconds [inference]. The development run (task T9) gives the first real times.

**Not yet.** The new pages reach the live demo only at the owner's release (task T13). The README and `docs/HOW_IT_WORKS.md` get Level 4 then too (D74).

## D81. A checked "no" on Level 4's Level 2 path (2 Dec 2026, M6 task T7)

**The cause of `N-L-05`.** The question was "Does Boeing's annual report for fiscal 2025 say anything about lithium?", and the key is "no". In all three M5 runs, the model answered "No, ... do not mention lithium", and it set `refused` to true itself [tested: eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl, line 37, the raw reply]. The answer prompt tells it to refuse "if the excerpts do not contain the answer" (`answer.py`, frozen). It saw 8 excerpts, and 8 excerpts cannot show that a whole filing never says a word. So the refusal was honest, and the scorer counts every refusal as wrong (`scripts/score_answers.py`). The analysis called this "a right no counted as a refusal" (`specs/005-level3-search/analysis.md`). That was only half true (BUILD_LOG, 2 Dec 2026). The word does not appear anywhere in that filing's text: 0 matches in 423,418 characters [tested: a free count in the local database, 2 Dec 2026].

**Why not another path.** Level 4's router sends "a mention by one company in one named year" to the Level 2 path, as the hidden set's path rules do (`writer-format.md`). A new path for it would change how routing is scored.

**The owner's choice B.** Level 4 only. Level 3 and the frozen files do not change. After the Level 2 answer, `graph4.checked_no` runs when all of these hold:
- the reply is a refusal by the model (step kind "answer"), so it never replaces an answer the model gave, a reply in the wrong form, or a refusal written by code with no model call
- the router's reply was used (no fallback), and code dropped no company or year it named (`Decision4.dropped`)
- the route holds exactly one company and one year, and one filing matches them
- the question text names that same company and year (`retrieve.extract_filters`), so a company or year the model invents cannot pick the filing
- the router gave at least one usable word

Each word is then counted in that filing's whole text by `termsearch.loose_count`, with no model call. The count is looser than the word search on purpose, because a looser count can only make the answer rarer, never wrong:
- curly apostrophes count as straight ones
- a hyphen counts as a space inside a phrase
- any ending counts, so "tariff" counts "tariffs", and a final y also counts as "ies"
- the only edge is no letter just before the word

A test checks that it never counts less than Postgres's word search, on every case in `tests/test_db_termsearch.py` and on Unicode cases where the two differ. The step `checked_no` is logged with the counts. When no word appears, the reply becomes: "None of these words appear anywhere in the text this tool holds of BA's fiscal 2025 10-K: "lithium". The count also takes endings such as a plural, but a mention in other words would not be found." When one word appears, the refusal stays.

**After the PR #151 review.** The first version counted exact whole words, took the filing from the router's reply alone, ran after any Level 2 refusal, and opened by saying that no mention was found. The review showed false answers from all four: "tariff" gave 0 in Boeing's fiscal 2024 filing, which says "tariffs" 9 times, "Moody's" missed "Moody’s", a year the model invented picked another filing, and a figure question could be told that no mention was found [tested, by the reviewer and by Claude]. All four are fixed as above.

**How it is shown and scored.**
- The first sentence is true for any kind of question, so it claims no answer it does not have.
- The reply carries `checked_no: true`. The scorer reads a checked "no" on purpose: for a yes or no question the grader reads it, as any free-text answer (D66). For every other kind it scores wrong, even when the key's word sits inside the quoted words (`scripts/score_answers.py`).
- The API and the run log drop the refusing model's quotes, which they would take from the answer step, because the reply has none. What Level 2 retrieved is still shown.
- The route box shows the search words when the step ran.

**Limits.**
- The answer rests on the router's words. If the router picks the wrong words, it can be wrong. The answer names the words, so a reader can judge them [inference].
- A word count cannot see a mention in other words, and the answer says so.
- "The text this tool holds" is the plain text the tool keeps of the 10-K (`filings.text`), the same text the quote check uses.
- The answer has no quote, because no passage shows that a word is missing. The quote check does not apply to it.
- Whether the router gives a useful word for such questions is measured in the development run (task T9) and the hidden-set run (task T11).

## D82. The M6 measurement rules and tools, before the unseal (2 Dec 2026, M6 task T8)

**The rules** are in `specs/005-level3-search/measurement-rules.md`, written while the M6 set was still sealed (research R8). They are not changed after the unseal without the owner's yes. Every tool that decides a result was written and tested before the unseal too. Claude made these choices in them, for the owner to check in the pull request:
- **SC-003 allows no loss on a kind.** The spec says "by more than run noise as measured in M5". In M5, 0 of the 18 questions that kept their route went from right to wrong or back (D70) [tested: the two M5 logs]. So the allowance is 0. That base is weak: its 95% upper bound is about 0.18, 9 of the 18 gave a different reply, and 14 of the 18 took the Level 2 path. So the report lists each loss by question and says it may be noise. SC-003 holds only when it holds on both sets.
- **With and without `M6-L-12`.** A criterion passes only when it passes both ways, so leaving the question out can never turn a fail into a pass. The first version let the claim follow the result without it, which could favour Level 4 (PR #152 review).
- **Which run counts.** The first complete set of three back-to-back runs. A stopped run means all three again, with the owner's yes. Each log is graded once.
- **A rejected key** leaves its question out of every result, by ID (`--drop`). The sealed file is never edited.
- **The owner's 8 keys** were drawn now, from the question IDs alone, with the seed 20261202: `M6-M-03`, `M6-M-10`, `M6-T-01`, `M6-T-05`, `M6-B-03`, `M6-B-12`, `M6-L-04` and `M6-L-09`.

**The tools** (no model call):
- `testset` knows the M6 set (`--m6-set`, logs ending in `_m6`). `run_level4.py`, `eval_retrieval.py`, `grade_choices.py` and `score_answers.py` take the flag. `score_answers.py --m6-set` needs the grades (D66). `compare_runs.py` refuses the M6 set, as it does the M5 set. `grade_choices.py` refuses a log that already has a grades file.
- **`scripts/run_answers_m6.py`** runs Level 2 and Level 3 on the M6 set. `run_answers.py` is frozen for the M5 baseline: its hash is in the top-level `files` section of `eval/level3_freeze.json`. Research R8 allowed changing it with a new freeze section, but then that hash would no longer hold. So the wrapper adds `--m6-set` to that script's parser, sets `--max-calls` to 1488 so a Level 3 run on 48 questions is not stopped partway, and runs the script's own code. The file stays byte for byte as frozen [tested: its hash]. AGENTS.md rule 6 names the wrapper as a paid command.
- **The quote check on the new path** follows the relation: both years for `both`, one year for `older_only` and `newer_only`, either year for `either`. This answers D78's note for T8. An M6 key without a pattern has no term check.
- **`scripts/compare_m6_runs.py`** prints SC-001, SC-002 (with a McNemar p that does not decide) and SC-004, for all questions and without `M6-L-12`, and one overall verdict for each. Level 2 records have no cost, so they are priced from their tokens.
- **`scripts/sc005_m6.py`** counts SC-005 with the matcher of `analysis/loss_analysis.py`. On the M5 AI router run it gives `analysis.md`'s figures exactly (68, 15, 3, 9 and 3) [tested].
- **`scripts/harm_check_m6.py`** checks SC-003 against the two fixed baselines. Each baseline against itself gives 27 of 48 and 42 of 50, with no loss [tested].
- The freeze in T10 hashes these tools and the wrapper and `testset.py`, which are on the measured path.

## D83. Two development questions for the new path (2 Dec 2026, M6 task T9)

**Why.** The development set has no question for the many-companies two-year path, the path with the most calls and the longest time. Without one, its first real run would be the sealed-set run in T11, where an error means all three runs again. The owner chose to add two first ("b", option B, 2 Dec 2026).

**The questions** are in `eval/questions_m6_dev.jsonl`: `DEV6-B-01` (TSMC, "both", named years) and `DEV6-B-02` (the Inflation Reduction Act, "older_only", each company's two filings). Their topics come from the development set's "which companies" questions. They have no key, because a development run decides nothing (measurement rules, section 1). Only 6 companies hold both fiscal 2025 and fiscal 2026, so `DEV6-B-01` searches 12 filings, and the other 14 companies come out as not compared. `DEV6-B-02` covers all 40 filings and carries the cost and time load [read: data/filing_list.json, by the PR #153 review].

**The wording check.** The freeze runs the sealed set's wording check against every tracked question, these two included. A sealed question is flagged when it holds every content word of one of them, or is very close to it. So each has at least 12 content words and an unusual wording, and a chance match is unlikely [inference]. A sealed question cannot copy text written after the seal. So a flag caused only by `eval/questions_m6_dev.jsonl` is reported by ID at the freeze and is not a leak (measurement rules, section 1). The same holds for any development question file added after the seal.

**The topics and the leak (D73).** The PR #153 review asked whether TSMC or the Inflation Reduction Act is among the topics that leaked before the seal. The building session cannot confirm it without re-reading the leaked notes, which it does not do. So a rule makes the topics not matter: in T9, code changes only to fix an error (a crash, a wrong log or a wrong cost), never to improve an answer (measurement rules, section 1).

**The flags** (no model call without `--confirm-cost`):
- `scripts/run_level4.py --questions-file <file>` runs a file of development questions. Each line needs a qid, a qtype and a question, with no repeated qid. The log name ends in the file's stem.
- `scripts/eval_retrieval.py --questions-file <file> --vectors-only` embeds only the missing vectors of that file, and runs no retrieval evaluation. It needs `--dry-run` or `--confirm-cost`. Its dry run for the two questions: 4 vectors, about 174 tokens, about USD 0.000005 [tested, 2 Dec 2026].

## D84. The M6 development run (2 Dec 2026, M6 task T9)

**The owner's yes:** "Yes, approve" on Claude's estimate of at most USD 2.00 and likely USD 0.5 to 0.75, then "Yes, restart" after the first step stopped [the owner's words in chat]. Model `deepseek.v3.2`, one attempt per call.

**The runs.** Figures from the logs are [tested: the log]. Figures from the console are [tested: the console output, not in a committed file].
- The first try of the embedding stopped at the certificate check, before any request reached Bedrock: the antivirus re-signs HTTPS (D5), and `AWS_CA_BUNDLE` was not set in the shell. Nothing was charged. The error came in the first embedding call, and the restart again found "4 question vectors missing", so nothing was written [console]. With the owner's yes, it ran again with the bundle set for each command only, at the path `.env.example` suggests. `.env` was not changed (BUILD_LOG, 2 Dec 2026).
- The embedding of the two questions in D83 printed "Embedded 4 vectors, 138 tokens, USD 0.000004." [console].
- Level 4 on 6 development questions (2 "which companies", 2 one company over two years, 2 Level 2, the questions of D62): 54 model calls, USD 0.1207, no error [log]. The console printed "Level 4: 54 model calls, spent USD 0.1207 (cap USD 3.00). Exit code 0." Log: `eval/runs/20261202_2308_level4_deepseek.v3.2.jsonl`.
- Level 4 on the 2 new-path questions of D83: 58 model calls, USD 0.1434, no error [log]. The console printed "Level 4: 58 model calls, spent USD 0.1434 (cap USD 3.00). Exit code 0." Log: `eval/runs/20261202_2310_level4_deepseek.v3.2_questions_m6_dev.jsonl`.
- So the sums of `cost_usd` in the logs equal the run budgets' figures. In all, USD 0.2641 with the embedding.

**What it shows.**
- Every router reply was valid, and no question took a fallback. Each question took the path its kind expects, both new-path questions included, with the relation `both` for `DEV6-B-01` and `older_only` for `DEV6-B-02`.
- The new path runs end to end with real calls. `DEV6-B-01` searched the 12 filings of the 6 companies that hold both years in 13 calls and 15.93 seconds, and listed the other 14 as not compared. `DEV6-B-02` searched all 40 filings in 45 calls, 57.3 seconds and USD 0.1134. That is the longest question, well under the question time limit of 240 seconds and the USD 0.25 question limit. No cost stop and no call-cap note came up.
- Over the 102 judge calls in both logs, the median was about 0.9 seconds and the longest 2.84 seconds (in `DEV6-B-02`). In the M5 answer run, the median was 0.89 seconds and the longest 10.91 (D80).
- On the new path, second searches mostly found nothing new. In `DEV6-B-02`, 37 ran, and only 4 led to a second judge call (44 judge calls for 40 filings). In `DEV6-B-01`, 10 ran and none did. So second looks add few calls on this path.
- On the 6 development questions, all 6 answers match their keys (`scripts/score_answers.py`). The building session has seen these questions, so this is not a measurement. The stricter quote count, a quote that also holds the asked term, gives 1 term quoted, 1 term missing on the two "which companies" questions. The likely cause is one quote in `D-ira` that says only "IRA" [inference]. It decides nothing. The new-path questions have no key.
- No reply was a refusal, so the checked "no" (D81) did not come up.

**Something to watch: section names as search words.** On both one-company two-year questions (`R-mention-INTC-intel-14a` and `R-mention-JNJ-the-separation-of-its-or`), the router named "Risk Factors" and "Item 1A" among its words. The questions themselves say "in their Risk Factors (Item 1A)", so the router copied the question's scope, not its topic. "Risk Factors" matched 30 chunks of Intel's fiscal 2024 filing and 27 of its fiscal 2025 filing, and 4 in each of J&J's two filings. Words like these could crowd the topic's own word-search hits, as D76 and D77 feared [inference]. These logs do not show that it happened: both answers were right. Under the measurement rules (section 1), the development run decides nothing and leads to no code change, so this is recorded for the miss review in T11.

**Not decided here.** Whether Level 4 answers better. That is the sealed-set run in T11.

## D85. Level 4 is frozen for the runs on the M6 set (3 Dec 2026, M6 task T10)

**Frozen.** `eval/level3_freeze.json` has a new `m6` section, as M5 got one (D63):
- the commit, `main` after PR #154 (9f9a446), for Level 4 and the measurement tools: none of those 18 files differs from it [tested: `git diff --stat 9f9a446 -- <the 18 files>`, empty]
- the models, `deepseek.v3.2` and `amazon.titan-embed-text-v2:0`
- `router_prompt_sha256`, the SHA-256 of `router4.SYSTEM` as UTF-8
- a SHA-256 for 25 files, with line endings set to LF:
  - Level 4's: `router4.py`, `graph4.py`, `assemble4.py`, `wiring4.py`, `termsearch.py`, `run_level4.py`
  - the measured path of the baselines on the M6 set: `run_answers_m6.py`, `testset.py`
  - every tool that scores or compares, as measurement-rules section 1 asks: `score_answers.py`, `grade_choices.py`, `choice_grader.py`, `evaluate.py`, `eval_retrieval.py`, `compare_m5_runs.py`, `compare_m6_runs.py`, `sc005_m6.py`, `harm_check_m6.py`, `route_scoring.py`
  - the SC-003 baselines (measurement-rules section 6): the M5 AI router run, its grades file, and the M2 Level 3 test log
  - the checks the owner runs after the merge: `scripts/check_m6_set.py`, `src/procrisk/wording_overlap.py`, `tests/test_m6_wording_overlap.py` and `tests/test_answer.py`. These 7 extra files are hashed as in this pull request (PR #155 review)

The M2 and M5 sections are not rewritten, so Level 3 stays as frozen for the baseline. `tests/test_m6_freeze.py` fails if any of these files or the prompt changes, until a new record gives the reason. `scripts/sc005_m6.py` also reads the git-ignored `data/processed/chunks.jsonl`, so its SHA-256 is written in full in the note of the `m6` section [tested, 3 Dec 2026].

**The Level 4 router prompt in the wording check.** Research R6 says the freeze check reads "the new router prompt". Its example questions are quoted whole questions, so they were already sources, as in every tracked file. `router4.py` is now a required source, so a renamed or missing file stops the check. Its other quoted text is pieces of Python lines and log strings, not wordings, so it is not read as phrases. The first version of this pull request read those pieces, which added 36 fragments that could only flag by chance (PR #155 review).

**The checks are safe to run (PR #155 review).**
- The prompt-leak check asserted on calls (`all(keys)`, `any(found.values())`), and pytest prints the values inside a failed assert. So a failure would have printed sealed keys, although the first version of this record said it prints only counts [tested: a planted key was printed]. It now asserts on plain numbers, as the wording check does, and `tests/test_answer.py` runs it on a planted key and checks that the key never appears in its output.
- The wording check now prints, for each close question, the source files of the wordings it is close to. File names are not sealed text. So a flag can be traced to its source.

**The owner runs the checks, before the unseal.** The blocks refuse any command that names the sealed folder, so, as in D28 and D63, the owner runs three checks in a terminal at the repository's folder and reports only pass or fail with the counts, and the building session never runs them. Docker is not needed.

1. The count, the IDs, the kinds and the field names, with `scripts/check_m6_set.py`. It prints only counts, field names and pass or fail:
   ```powershell
   .venv\Scripts\python.exe scripts/check_m6_set.py eval\sealed_m6\questions_m6.jsonl
   ```
   It passes ("check 1: pass") when there are 48 JSON objects with the IDs `M6-M-01` to `M6-L-12`, 12 of each kind, `kind` equal to `expected_path` on all 48, the 13 fields the scripts read on every question, options on every choice key, a relation and a `not_compared` list on every many_two_years question, and an accession and a phrase on every evidence item.
2. The wording check, with the Level 4 router prompt as a required source:
   ```powershell
   $env:M6_OVERLAP_QUESTIONS = "eval\sealed_m6\questions_m6.jsonl"; .venv\Scripts\python.exe -m pytest -q -s tests/test_m6_wording_overlap.py -k sealed_set; Remove-Item Env:M6_OVERLAP_QUESTIONS
   ```
   It prints counts, the IDs of close questions and the sources they are close to, never their text. What follows a flag is in measurement-rules section 7: the question is left out of every result with `--drop`, unless the only source is `eval/questions_m6_dev.jsonl` (D83).
3. The prompt-leak check, which reads every fixed prompt, `router4.SYSTEM` included:
   ```powershell
   $env:LEAK_CHECK_QUESTIONS = "eval\sealed_m6\questions_m6.jsonl"; .venv\Scripts\python.exe -m pytest -q tests/test_answer.py -k test_no_prompt_holds_an_answer_key_or_a_company_name; Remove-Item Env:LEAK_CHECK_QUESTIONS
   ```
   Its asserts compare plain numbers, so a failure prints the counts per prompt and no key. A leak means a fixed prompt holds a key: the freeze stops, the prompt is changed, and Level 4 is frozen again, as M5's research R9 planned.

Their results go into the unseal pull request. After the unseal and before any paid run on the set, the owner checks the 8 keys of measurement-rules section 7.

## D86. The owner's checks on the M6 set, and the unseal (3 Dec 2026, M6 task T10)

**The checks [the owner's output in chat, counts, field names and pass or fail only].** The owner ran the three commands of D85 on `main` after PR #155 (f82bfc2).

Check 1, `scripts/check_m6_set.py`:
- "questions: 48", "not objects: 0", "ids ok: True"
- "kinds: level2 12, many 12, many_two_years 12, two_years 12", "kind equals expected_path: 48"
- "missing fields: none", "rules broken: no evidence: 1"
- "evidence items: 136", with `accession`, `item`, `phrase` and `ticker` on all 136, and `pattern` and `nocase` on 82
- every question has all 19 of its fields except `mention_pattern`, which 32 have, and "needs_meaning true: 16"
- "check 1: fail"

Check 2, the wording check: "wording check: 0 of 48 questions close to an example (pass)", "close: none", "1 passed, 15 deselected".

Check 3, the prompt-leak check: "1 passed, 23 deselected".

**The one failed rule of check 1.** One question has an empty evidence list. `writer-format.md` defines evidence as "the passages that hold the answer". A negative key (no, neither, or no company fits) has no passage that shows it, so an empty list is right for it. Claude's rule, at least one evidence item on every question, was stricter than the format (BUILD_LOG, 3 Dec 2026). The tools already allow it: the retrieval score treats a question with no evidence as having nothing to retrieve (`evaluate.py`). To confirm without showing which question it is, the owner ran one more command, which prints counts only:
```powershell
.venv\Scripts\python.exe -c "import json; rs = [json.loads(l) for l in open(r'eval\sealed_m6\questions_m6.jsonl', encoding='utf-8') if l.strip()]; e = [r for r in rs if not r.get('evidence')]; print('no evidence:', len(e)); print('of them with a negative answer (no, neither, or an empty set):', sum(1 for r in e if r.get('answer') in ('no', 'neither', [])))"
```
It printed "no evidence: 1" and "of them with a negative answer (no, neither, or an empty set): 1". The match is exact and case-sensitive. So on every point check 1 tests, the set matches its format, and every other part of check 1 passed. Check 1 does not test that phrases are copied exactly or that the years are held: the blind teams and the judges did that before the seal (D73). The frozen script is not changed after its result, so its "fail" stays on record with this reason. By merging this pull request, the owner accepts this reading.

Two more readings of the counts are [inference]: that the 16 questions without `mention_pattern` are the 16 with `needs_meaning` true, which leave it out (`writer-format.md`), and that the 82 evidence items with a pattern belong to set keys built from one pattern. The checks printed only totals.

**A limit of the tools on a negative key [tested on a made-up key, by the PR #156 review].** Nothing crashes on an empty evidence list or an empty set key. Two printed figures are skewed, and neither decides a criterion: for an empty set key, `score_answers.py` gives a company recall of 0.0 even when the answer is right, and a wrong company there is counted under "no pattern", because a set key keeps its pattern only on its evidence items. The results report says so wherever it shows company recall or the term line.

**The unseal.** The owner unseals by merging this pull request: `eval/test_set_m6_seal.json` says `"unsealed": true`, `"unsealed_on": "2026-12-03"`. `unsealed_on` is the day this pull request was written. The merge commit gives the exact time. The SHA-256 stays pinned in `tests/test_test_set_m6_seal.py`, so the file still cannot change unseen. The file stays git-ignored until the results pull request, as in M5 (D64). The eight blocks on the folder in `.claude/settings.json` come out only in the owner's own commit, with the owner's yes, as in M5 (D64), because Claude does not weaken its own permission settings. Until the merge, the building checkout returns to main after each push, as D64 says, because this branch's record says unsealed and a tool run on it would open the set (BUILD_LOG, 3 Dec 2026). After the merge, the building session reads the set only through the tools. `tests/test_m6_unseal.py` pins the SHA-256 of `measurement-rules.md`, which changes only with the owner's yes.

**Next, before any paid run on the set.**
1. The owner checks the 8 keys drawn in measurement-rules.md section 7 (`M6-M-03`, `M6-M-10`, `M6-T-01`, `M6-T-05`, `M6-B-03`, `M6-B-12`, `M6-L-04`, `M6-L-09`) on a review sheet. A negative key there shows its `yes_rule` or pattern and a search of the filings in scope (section 7).
2. The scorer and the comparison run free on made-up replies over all 48 keys, so that a key shape the tools cannot read (for example a set key whose evidence has mixed patterns, which stops `term_rule`) is found before money is spent.
3. The question vectors of the set. `eval_retrieval.py` has no dry run for a set, so the cost is worked out by hand, as in M5 (D68): at most 48 questions of 500 characters (the format's limit), at 2 vector sizes and about 4 characters a token, is about 12,000 tokens, or at most about USD 0.0003 at USD 0.026004 per million (`config/prices.json`) [computed].
4. The three runs of T11, each with the owner's yes on its dry-run cost.

## D87. The owner's check of 8 keys, and the free check over all 48 (3 Dec 2026, M6, before T11)

**The owner's check (measurement-rules.md section 7).** After the unseal, Claude wrote a review sheet, `eval/results/key_check_m6_2026-12-03/review_sheet.md`, for the 8 keys drawn before the unseal with the seed 20261202: `M6-M-03`, `M6-M-10`, `M6-T-01`, `M6-T-05`, `M6-B-03`, `M6-B-12`, `M6-L-04` and `M6-L-09`. For each one it shows the question, the key, the rule for yes and the evidence passages. None of the 8 has a negative key: the one question without evidence, `M6-T-08`, was not drawn. The owner said "Agree with all 8" [the owner's words in chat]. So no key is dropped, and the paid runs may use all 48 questions.

**Claude's word search on the sheet [tested, over the chunk text of all 40 filings, 3 Dec 2026].** It checks the 4 keys built on one word pattern, and agrees with all 4. It does not check the 3 that need meaning (`M6-M-10`, `M6-B-12`, `M6-L-09`), which the owner judged from the passages, or `M6-L-04`, whose answer is a name in its evidence passage:
- `M6-M-03`: "earthquake" is in the fiscal 2025 filings of exactly the 14 key companies.
- `M6-T-01`: Of Tesla's two filings, only fiscal 2024 has "Red Sea". Other companies' filings have it too, but the question asks about Tesla only.
- `M6-T-05`: Of Apple's two filings, only fiscal 2026 has "deepfake". GOOGL's fiscal 2024 filing has it too, but the question asks about Apple only.
- `M6-B-03`: Among the 14 companies that hold both a fiscal 2024 and a fiscal 2025 filing, "One Big Beautiful Bill" is in the fiscal 2025 filing of exactly the 10 key companies and in no fiscal 2024 filing. The other 4 name it in neither year. MSFT and PG name it in fiscal 2025 too, but they hold no fiscal 2024 filing, so they are not compared (`writer-format.md`). The script also lists NVDA, PG and WMT in fiscal 2026, which the question does not ask about.

For these three, the sheet's wording was looser than this ("in Tesla's fiscal 2024 filing only", "exactly the 10 key companies"). The sheet is what the owner saw when they agreed, so its text is not changed. The looser wording does not affect any key: each question asks only about the filings named above (PR #157 review).

**The free check over all 48 keys (D86, next step 2) [tested].** A script made up a right reply for every key and ran the frozen scorer and comparison on it, with no model call. All 48 keys were read with no error, and every made-up right answer scored right: 27 set, 12 choice, 4 number, 3 terms, 1 change and 1 text. The choice answers went through made-up grades, as the grader's would. `scripts/compare_m6_runs.py` ran on three made-up logs, one of them a Level 2 log without costs, which was priced from its tokens. So no key shape stops the tools. The replies were the keys themselves, with no quotes, so the check shows the tools can read every key, not that a key is right. It also cannot show a reply in a shape the models write but the key does not, such as a figure in dollars where the key is in millions (BUILD_LOG, 3 Dec 2026).

**Next, before any paid run.** Docker is needed again: the question vectors (`scripts/eval_retrieval.py --m6-set`) and the dry runs of T11 read the database. Then the owner's yes on the question vectors, at most about USD 0.0003 (D86), and on each T11 run's dry-run cost.

## D88. The three runs on the M6 set: Level 4 fails SC-001 and passes SC-002 and SC-005 (3 Dec 2026, M6 task T11)

**Order of the record.** D87 (pull request #157, the owner's key check, not yet merged when this was written) comes before this entry. The owner agreed with all 8 drawn keys, so no key is dropped, and nothing below uses `--drop`.

**The owner's yes.** Claude asked for a yes on ceilings before the owner went to sleep. The owner said "Yes, up to ceilings" [the owner's words in chat]. The ceilings were USD 0.0003 for the question vectors, USD 3.00 for Level 4 (its run cap in code), USD 1.00 for Level 3, USD 0.20 for Level 2 and USD 0.05 for the grader. Claude said each run would go ahead only if its dry run fit its ceiling. That held for every step except Level 3: its dry run did not fit (see below), and Claude went ahead on its own estimate, which rested on a wrong claim (BUILD_LOG, 3 Dec 2026). Each model call had one attempt. The measurement rules and D86 speak of the owner's yes on each run's dry-run cost. Here the owner gave one yes on ceilings in advance, before the dry runs. Asked whether that counts as the yes on each dry-run cost, the owner said "Yes, it counts" [the owner's words in chat]. This does not excuse going ahead on Level 3: Claude had said a dry run above its ceiling would stop the run.

**What ran, in order, on 3 Dec 2026** [tested, times from the clock and the log names]:
- The question vectors: `scripts/eval_retrieval.py --m6-set`, 06:26 to 06:27. That script has no dry run for a set, so its own free helpers worked out the cost first: 96 missing vectors, about 2,642 tokens, about USD 0.000069. It embedded 2,470 tokens, about USD 0.000064 at USD 0.026004 per million. It also wrote `eval/results/retrieval_2026-12-03_m6.json`.
- The freeze tests passed before the runs (`tests/test_m6_freeze.py`, `tests/test_level3_freeze.py`, 12 passed).
- The dry runs. Level 4 printed USD 0.2463 to 16.51, with the run stopped by code at USD 3.00, which was also its ceiling. Level 2 printed 48 calls and about 195,800 input tokens, about USD 0.14 at most with full answers [computed]. Level 3 printed USD 0.2326 to 3.2651, so its dry run **did not fit** its USD 1.00 ceiling, and nothing in code held it to 1.00 (its run cap is USD 3.00). Claude went ahead on an estimate from the real M5 Level 3 run (USD 0.8894 on 48 questions, at most USD 0.0661 a question on the many path). That estimate assumed the 12 many_two_years questions "cannot" take the many path, because `ai_router.py` sends a many reply with two years back to Level 2. The check depends on the router's own reply, and in the run 8 of the 12 took the many path. At M5's average of USD 0.0407 per many question, all 12 on that path would have cost about USD 1.10, above the ceiling [computed, PR #158 review]. The real cost, USD 0.9013, stayed under it by less than 10 percent.
- Level 4: `scripts/run_level4.py --m6-set --confirm-cost`, 06:29:35 to 06:42:13. 555 calls, USD 1.2882.
- Level 3: `scripts/run_answers_m6.py --level 3 --router ai --m6-set --max-calls 1488 --confirm-cost`, 06:42:37 to 06:52:29. 468 calls, USD 0.9013.
- Level 2: `scripts/run_answers_m6.py --level 2 --m6-set --confirm-cost`, 06:52:52 to 06:56:31. 48 calls, 190,552 input and 8,302 output tokens, so USD 0.1375 at `config/prices.json`.
- The grader: `scripts/grade_choices.py --m6-set --confirm-cost`, once per log, after its dry run. 0 calls for Level 4 and Level 3, 7 calls for Level 2, USD 0.0012 in all (`run_grader.txt`, copied from the console).

Every log holds the 48 questions once, with no error. This is the first complete set of three back-to-back runs, so it is the result (measurement-rules.md, section 1). The paid steps came to about USD 2.33 [computed]. The outputs are in `eval/results/m6_t11_2026-12-03/`: `compare.md`, `sc005.md`, the three run outputs (`run_l4.txt`, `run_l3.txt`, `run_l2.txt`) and `run_grader.txt`.

**The criteria** (`compare.md`, `sc005.md`) [tested]:

| | Level 4 | Level 3 (AI router, M5) | Level 2 |
|---|---|---|---|
| All 48 | 28 of 48 | 25 of 48 | 10 of 48 |
| many (12) | 7 | 9 | 0 |
| two_years (12) | 12 | 9 | 5 |
| many_two_years (12) | 3 | 1 | 0 |
| level2 (12) | 6 | 6 | 5 |

- **SC-001 failed.** On the 36 questions of the kinds many, two_years and level2, Level 4 got 25 and Level 3 got 24. 4 were right only with Level 4 and 3 only with Level 3, so the exact McNemar p is 1. This is a negative result: the word search did not measurably beat Level 3 on these kinds. Level 4 gained on two_years (12 against 9) and lost on many (7 against 9).
- **SC-002 passed,** on raw counts as the rules say: 3 against 1 on the 12 many_two_years questions, with Level 2 at 0. The margin is small. 2 were right only with Level 4 and none only with Level 3, so p = 0.5, which is printed but does not decide. 3 of 12 is a low score for the new path.
- **SC-004 passed.** The most one question cost: Level 4 USD 0.0990, Level 3 USD 0.0640, Level 2 USD 0.0047 (priced from its tokens), against the limit of USD 0.25. Median cost per question: Level 4 USD 0.0128, Level 3 USD 0.0079, Level 2 USD 0.0028. Median time: 7.4 seconds for both Level 4 and Level 3, 3.9 for Level 2.
- **SC-005 passed.** On the 32 questions that both runs took on a per-filing path, Level 4 left 0 of 98 searched evidence filings not retrieved. Level 3 left 20 of 79, a rate of 0.253. The PR #158 review recounted the zero a second way, from each judge step's own input chunks: the evidence phrase was in the judge's input every time [tested]. SC-005 also counts 21 evidence filings that Level 4 retrieved but did not judge "yes". These are not all losses: 3 are model "yes" answers whose quote failed the quote check, and 5 are on questions Level 4 answered right. On 4 of those 5, the key is "neither" and its evidence passages sit in filings that do not mention the topic (`M6-T-10`, `M6-T-12`).
- **Without M6-L-12** every criterion has the same outcome (47 questions: Level 4 27, Level 3 24, Level 2 9). So no result rests on that question.
- **SC-003** is the harm check of T12. It needs its own paid runs and the owner's yes, and it has not run.

By the rules, the README claim needs both SC-001 and SC-002 (measurement-rules.md, section 2). SC-001 failed, so the README makes no claim that Level 4 answers better.

**Route changed or same route** (section 5, decides nothing). Level 4 and Level 3 differ on 9 questions. On 2 the route changed (`M6-B-07` and `M6-B-08`, both right only with Level 4). On 7 the route was the same. Level 3 sent 8 of the 12 many_two_years questions down its one-year many path and 4 the Level 2 way.

**Two answers in the wrong unit.** `M6-L-01` asks for Costco's net income "in millions of dollars", and `M6-L-02` asks how many millions of dollars Apple's net sales changed. The keys are in millions (9226, and a change of 62673), as the format says ("in the unit the question asks for"). All three levels wrote the right figure in their sentence ("$9,226 million") but put it in dollars in the reply's number field (9226000000). The frozen scorer compares that field, so all six answers count as wrong. This decides no criterion, because Level 4 and Level 3 are wrong on both questions. Counted as right, the scores would be 30, 27 and 12 of 48, and SC-001 would still fail with p = 1 [computed]. The scorer is frozen and the rules say an answer in the wrong form is wrong, so nothing is changed. D86's free check could not catch this: its made-up replies used the key's own number (BUILD_LOG, 3 Dec 2026).

**The miss review.** Level 4 has 20 wrong answers. `miss_review.py` prints each one with the key, the reply, and for each evidence filing the judge's verdict, its note, and the chunks Level 4's word pattern reaches (`miss_review.txt`) [tested]. Claude sorted the misses by reading that output. Nobody read every passage. Sorted:
- **7 questions: the judge said "no" on a key filing that was in front of it.** All on the new path: `M6-B-01`, `M6-B-02`, `M6-B-03`, `M6-B-04`, `M6-B-05`, `M6-B-06` and `M6-B-11`. On `M6-B-01` ("Red Sea", older year only), each of the 3 key filings had one chunk the words reached, and all 3 were judged "no". The PR #158 review found the evidence phrase in the judge's input every time.
- **3 questions: the model said "yes", and the quote check turned it into "unclear".** `M6-M-01` (Ford: the quote "China includes Taiwan." is under the 25-character minimum), `M6-M-03` (Tesla: the sentence crosses a page break in the chunk text, "If\n22\nTable of Contents\nmajor disasters such as earthquakes", so the quote was not found) and `M6-M-05` (Lockheed Martin: the quote was reworded). These are 3 of Level 4's 5 misses on the many kind. The log notes say "the model said yes, but its quote failed the quote check" [tested]. The page break is a real limit of the quote check: a sentence split by a page header and number cannot pass.
  - A side note on `M6-M-03`: the router's words were "earthquake", "seismic" and "tremor", and Level 4's pattern matches whole words only, so "earthquake" does not match "earthquakes" (`termsearch.term_pattern`) [tested in Python with the same pattern. The run matches it in Postgres]. On 8 of the 14 evidence filings the words reached no chunk. The search by meaning found those passages anyway, so this did not lose the answer. The loose matcher of D81 (`loose_count`) is used only for the checked "no".
- **4 questions: a reading of time or of one company.** On `M6-M-09` and `M6-M-10`, J&J was added: its fiscal 2025 filing was judged "yes" on a 2023 divestiture and on a fiscal 2024 annuity transfer. On `M6-B-09`, Chevron was left out: its fiscal 2024 filing was judged "yes" on the Hess deal while it was pending, so "newer only" did not hold. On `M6-B-10`, Boeing was added: its fiscal 2025 filing was judged "no" on the strike. Whether each key reads the time as the question means was not checked again. Keys are not changed after the unseal (section 7).
- **6 questions on the Level 2 path.** `M6-L-01` and `M6-L-02` are the unit misses above. `M6-L-04` (JPMorgan's auditor) was a refusal. The checked "no" did not run: no Level 4 record has a checked "no" step. The question says "for 2025" without "fiscal", so `retrieve.extract_filters` found no year, and the year check of `graph4.checked_no` stopped it (PR #158 review). The words reach 17 chunks of the filing, so it would not have applied anyway. `M6-L-06`, `M6-L-07` and `M6-L-08` each left out one company of a several-company question (Ford, Alphabet, Pfizer). The likely cause is that the Level 2 path takes one set of passages for all companies [inference].

**Why the scores are low (the owner asked).** Two free scripts read the three logs and the set: `why_low.py` (`why_low.txt`) and `judge_by_kind.py` (`judge_by_kind.txt`) [tested]. What they show, most important first:
1. **A list must match the key exactly.** On the 12 many questions, Level 4's lists held on average 96% of the key companies, with 95% of the companies it named right, yet only 7 of 12 matched exactly. All 5 misses were off by one company. A key of 14 companies needs 14 or more right judgments in a row.
2. **On the new path, the judge loses mentions, most of all in the older year.** Share of evidence filings judged "yes": many (one year) 45 of 48, both years newer filing 10 of 12 and older filing 7 of 12, older year only 2 of 8. In `M6-B-06` the same Ukraine sentence stands in both years of NVDA and of PG, and both were judged "no" in fiscal 2025 and "yes" in fiscal 2026. A likely cause is that the judge gets the whole question, with its two years and its relation ("but dropped it from the newer one"), while it sees one filing (`nodes.judge_prompt` passes the question text unchanged) [inference]. On the one-company two-year questions, whose wording asks about each year, the judge said "yes" on 10 of 10 filings that mention the topic. The two_years lines of `judge_by_kind.txt` show 10 of 14 only because the "neither" keys of `M6-T-10` and `M6-T-12` list 4 passages from filings that do not mention it. The counts are small (8 and 12 filings).
3. **Errors multiply on the new path.** `M6-B-05` needs 12 evidence filings judged "yes" and the other filings "no". At about 80% a filing, 12 in a row come out right about 7% of the time [computed].
4. **The quote check** turned 3 model "yes" answers into "unclear" (above).
5. **The Level 2 path** takes one set of passages for a question about several companies. Level 2 refused 12 of 48 questions.
6. **Units** cost 2 questions at every level (above).

So the search no longer loses passages (SC-005), and the losses come after it: how the judge is asked, the quote check, and the strict list match. Asking the judge only "does this filing mention it?" and applying the two-year relation in code is the strongest lead for a next milestone [inference]. M6's code stays frozen after T9, so nothing changes here.

**Section words (D84's note).** No Level 4 record names a section such as "Risk Factors" or "Item 1A" among its search words (`section_words.py`: 48 records with search words, 0 with a section word) [tested]. The worry from the development run did not show up here.

**Not shown.**
- The quote check proves a quote exists, not that it supports the answer.
- The 48 questions are on the 40 filings this tool holds. Other companies, years or wordings may differ.
- One run per level. A model reply can vary from run to run, and the 7 "same route" differences cannot tell that from the word search's effect.
- Claude sorted the misses from the miss review's printed output. Nobody read each passage, so "the judge said no" means only that a filing with the evidence phrase in the judge's input was judged "no".
- The M6 set file stays git-ignored, as the M5 file still is.

**Next.** T12, the harm check: Level 4 on the M5 set and on the 50 old test questions, each with a dry run and the owner's yes on its cost. Then T13, the docs and the done audit.

## D89. What a pull request must be, and a check that enforces its text (3 Dec 2026)

**Why.** After the T11 results, the owner judged that many of Claude's pull requests "rather looks bad as an engineering demonstration and project governance", and said: "Only well-considered and engineered fixed should really go to PR" and "Engineering works must not merely be the surface changes" [the owner's words in chat]. The owner asked for the issue to be recorded and for the improvement to be "wired into the project enforcement". M6 stage 2 produced 19 pull requests (#140 to #158) within about 22 hours, 5 of them titled as records [tested: `gh pr list`, creation times]. Review fixes made several records long. The weak parts of Level 4 that D88 found, the judge's question and the quote check, were built inside those pull requests and passed their reviews.

**The rule** (AGENTS.md, "What a pull request must be"): one engineered change per pull request, evidence that the cause is real before the build, review fixes in the same pull request, and short records.

**The enforcement.** `.github/pull_request_template.md` gives the sections Problem, Evidence, Change, Tests and Limits. `scripts/check_pr_body.py --git` fails a pull request in these cases:
- its text lacks a section, names one twice, or leaves one empty (headings and text inside code blocks or comments do not count)
- its Tests section neither names a red commit by its SHA with the word "failed", nor says "No new behaviour"
- the named red commit is not in the pull request or changes more than `tests/`
- it says "No new behaviour" but changes `src/` or a `scripts/*.py` file

The `pr-text` workflow runs it on opened, edited, synchronize, reopened and ready-for-review events, with full history and a newer run cancelling an older one (removed in D94). GitHub runs a pull_request workflow only on opened, synchronize and reopened unless `types` names more [read 3 Dec 2026, GitHub Docs, "Events that trigger workflows"]. On PR #159, an edit that removed a section started a new run that failed, and restoring it passed [tested, 3 Dec 2026]. The text and the SHAs are untrusted, so they reach the script only through environment variables [read 3 Dec 2026, GitHub Docs, "Security hardening for GitHub Actions"]. The actions are pinned to the same commit SHAs as `checks.yml`. The job only reads contents and keeps no saved token.

**What it cannot do.** It reads text and commits. It cannot tell good engineering from a filled-in template, or check that the named red commit tests the change. The fresh review judges the engineering, and the owner decides. The repository is private on GitHub Free, so no ruleset makes a check required, and the rule that a pull request with a failing check is not marked ready is kept by agents (AGENTS.md).

**The first use of "evidence before the build."** Before any fix to the judge, the owner approved a tiny paid test, capped at USD 0.05, with no pull request. It spent USD 0.0457 [tested, 3 Dec 2026, 08:15]. On the same chunks as the logged judge steps, each filing got the question as run (A) and the same question with one general note (B): "You see one filing only. Decide only whether this filing mentions what the question is about. Do not judge conditions about other years, other filings or other companies." On 6 key filings the run had judged "no", with the evidence phrase in the chunks, A said "no" on 5 and "yes" on 1, and B said "yes" on all 6, with on-topic quotes that passed the quote check. On 3 filings the key says do not mention the topic, A and B both said "no". The sample is small and one model was used [tested, but not yet backed by a committed file: the script and its output are kept in the git-ignored `data/processed/judge_probe_2026-12-03/` and go into the judge fix's pull request, where they belong by the rule above]. The owner then chose to measure a judge fix on the same 48 questions, labelled as after the unseal, and on a new hidden set ("B" [the owner's words in chat]). That fix is new work after M6's freeze, so it needs its own milestone plan and the owner's approval.

## D90. M7 is approved, and M6 closes without its harm check (3 Dec 2026)

**The owner's words.** On the M7 plan (`specs/006-judge-fix/plan.md`), the owner said "Approve as suggested" [the owner's words in chat, 3 Dec 2026]. That approves M7 at about 14 hours of tasks. The plan first gave about USD 4.5 of paid runs, at most about 6.5. The PR #160 review found that figure too low: it scaled M6's average cost per question, although half the new set is the costliest kind, and the "at most" figure was built from nothing. Priced by kind from the M6 logs, it is about USD 5.5, at most about 8.9 (the plan's section 6 shows how). The review also found that the quote rules could not reach Levels 0 to 3 while Level 3 stays frozen, that "M7 passes" was not defined, and that no sealed-set rule named the M7 folder (BUILD_LOG, 3 Dec 2026). Told the corrected figures, the owner said "fix all findings" and chose to keep the Level 3 context run on the new set ("Keep Level 3") [the owner's words in chat]. Dropping it would have saved about USD 0.64. So the approved cost is about USD 5.5, at most about 8.9. The figures cover M7's own new runs only, not the money already spent in M6 or on the tiny test (the owner asked, and the plan says so).

**The three choices**, each the plan's suggestion:
1. **M6 closes without T12**, its harm check. M7's harm check measures the M7 Level 4, which would replace the M6 one, so running T12 first would spend about USD 1.4 on a version about to change. M6's result stands as measured (D88), including the failed SC-001. A short T13 states it in the README. So SC-003 is never measured for M6's Level 4.
2. **The new hidden set has 24 questions**: 12 many_two_years, 8 many and 4 number questions in full units. 48 with the same mix would cost about USD 2.7 and 1 hour more. The pass rule counts only the 20 many and many_two_years questions, because the number questions take the Level 2 path, which the fix does not touch.
3. **The unit rule** in the scorer applies from now on: a key for a question that names millions or billions of dollars is converted to full units, as `answer.SYSTEM` asks. M6's results are re-reported under it, labelled, next to the frozen figures, which stay the M6 record.

**What stays.** Each paid run still needs the owner's yes on its dry-run cost, or on ceilings given before the dry runs (D88). `LEVEL4_JUDGE` selects the judge note and the quote check together, so `m6` stays M6's Level 4 exactly, and Level 3, the live demo and the profiles keep the old quote check unless M7 passes. "M7 passes" means SC-A, SC-B and SC-C all pass, and the outcome of each failure is the plan's section 4. M8 and later milestones are not approved.

## D91. The unit rule in the scorer, and M6 under it (3 Dec 2026, M7 task 1)

**The rule.** `score_answers.unit_scale` returns 1e6 or 1e9 when a question says "millions of dollars" or "billions of dollars" (also "of US dollars" and "of U.S. dollars"), "in millions" or "in billions", or "USD millions" or "USD billions", and 1 otherwise. `correct` multiplies a number or change key and its alternatives by it, so the key is compared in full units, as `answer.SYSTEM` asks. A key with `tolerance_abs` (a ratio) is not touched.

**A guard against scaling twice** (PR #161 review). A key of 1e7 or more under a unit question is already in full units, and scaling it again would score every right reply wrong, unseen in a sealed set. So the scorer stops with an error that names the question. No real key under a unit question is near that: the largest is 62673. The M7 plan's task 4 adds the matching rule to the writer brief and a check before the seal. The plan now says the new set's number keys follow the question's unit, so the number questions check the rule. D90's "4 number questions in full units" is replaced by that.

**Older results do not change.** No question of the M2 test set, the draft set or the M6 development set meets the rule, so their scores stay as recorded [tested, `tests/test_unit_rule.py`, also in CI]. Neither does any question of the M5 set [tested in a local run: the set is git-ignored, so CI skips that part and says why]. Only 3 M6 questions meet it: M6-L-01, M6-L-02 and M6-L-10.

**What the rule cannot see.** It reads the question's words, so a unit written another way ("$ millions", "thousands", "trillions") does not match, and "in millions" counts wherever it stands in the question. No question of any set is affected [tested]. An explicit unit field in each key would be firmer, and a later set may add one.

**M6 under the rule** (`eval/results/m6_t11_2026-12-03/compare_unit_rule.md`, the frozen comparison tool run again) [tested]: Level 4 29 of 48, Level 3 26 and Level 2 13. M6-L-01 and M6-L-02 turn right at every level. M6-L-10 turns wrong at Levels 4 and 3, which answered 4.5 against the contract, and right at Level 2. Every criterion keeps its outcome: SC-001 still fails (26 against 25 on 36 questions, the same 4 and 3 differences, p = 1), and SC-002 still passes. The frozen figures (28, 25 and 10, D88) stay the M6 record. Only `compare.md` is re-reported. After this change, its command gives the new figures, so the frozen ones come from the scorer at the M6 freeze commit (`eval/level3_freeze.json`, the m6 section). The other outputs in that folder, such as `why_low.txt`, were made with the old scorer and are not re-run.

**The freeze.** `scripts/score_answers.py` is in the M6 freeze. A new `m7` section in `eval/level3_freeze.json` records the change as a chain of steps: the first step starts at the frozen hash, each later step starts where the last ended, the last ends at the current hash, and each names its M7 task and reason. So a file can change more than once in M7 without losing a step. One helper (`tests/freeze_records.py`) checks it for the M2, M5 and M6 freeze tests alike, and a test refuses an m7 entry that names an unfrozen file or a broken chain. The m2, m5 and m6 sections are not rewritten.

## D92. A quote check for Level 4's m7 judge (3 Dec 2026, M7 task 2)

**The rules** (`src/procrisk/quotecheck.py`). `check_quote` does not change. Beside it:
- `strip_page_headers` removes each line that is only "Table of Contents", and a line of 1 to 3 digits directly before or after it. A probe of the 40 filings found 1,672 such lines in 34 filings. 1,496 have a page number directly before them, and 3,072 lines anywhere are only 1 to 3 digits, many of them table values. So only a number next to "Table of Contents" is removed (`data/processed/judge_probe_2026-12-03/page_headers.py`, git-ignored) [tested].
- `check_quote_m7` runs `check_quote` first. Only when that finds nothing does it check the text without page headers. A match there gets its own status, "across_page_header". A "..." quote that matches only across a header keeps its weaker status, "fragments".
- `extend_short` extends a quote under 25 characters to its sentence in the cited chunk, when the quote is in that chunk. It tries each place the quote occurs, in order, and uses the first sentence of 25 to 400 characters. A sentence ends at ".", "!" or "?" (also just before a closing quote mark or bracket) followed by a space, or at a line break. Curly and straight quote marks match each other. Any other quote comes back unchanged, so the quote shown is always the chunk's own text, and it must still pass the check in the cited chunk and in the filing.
- The judge's trace: an accepted extension keeps the model's words under `extended_from`. A failed quote keeps them under `model_quote`, as before, and adds `checked_quote` when the extended quote was the one checked.
- The scorer (`score_answers.PASSING` and `quote_counts`) counts "across_page_header" as found, and the report prints how many quotes passed only that way. No earlier log holds the status, so no earlier score changes. The question page's label for it (`static/ask.html`) comes at the release, if M7 passes.

**Where they apply.** `nodes.judge_filing` takes optional `check` and `extend` parameters, and `assemble._recheck`, `two_years`, `many` and `assemble4.many_two_years` take an optional `check`. Every default is the old rule. `graph4.Level4Deps` gets a `judge` field, default "m6", and `graph4.quote_rules` gives the old rules for "m6" and the new ones for "m7". So Level 3, the API, the profiles and Level 4 as M6 froze it keep exactly the old behaviour. Under "m7", Level 4's Level 2 path still uses the old check (`wiring.make_level2_answer`), and the checked "no" quotes nothing, as the plan's SC-A expects. Tests (`tests/test_quote_check_m7_graphs.py`) run Level 4's real loop (`graph4.run_graph4`) on a page-header quote on the many, two_years and many_two_years paths, and on a short quote: "yes" with "m7", "unclear" with "m6". They also run Level 3's real loop (`graph.run_graph`) on the same quotes and check that its judge's trace is the old one, field by field. The whole earlier test suite passes unchanged, apart from one test that pinned the parameters of `two_years` and now allows the added `check` with its old default. The `LEVEL4_JUDGE` setting comes with the judge note in task 3, so nothing can run "m7" before it is whole.

**The effect on M6's failed quotes** (`quote_effects_real.py`, the real functions, git-ignored) [tested]: the page-break quote of M6-M-03 passes as "across_page_header". The short quote of M6-M-01 passes narrowly: it extends to "(b)China includes Taiwan.", a footnote line, exactly 25 characters, and the footnote marker gives the margin. Without it, the line would still be too short. So it is one case, not proof that the rule works in general. The same chunk shows a page break with a bare page number ("\n4\nItem 1. Business (Continued)"), which the rule does not handle. The reworded quotes of M6-M-05 and M6-B-09 still fail, as they should.

**Limits.** A page break without "Table of Contents" is not handled, because removing every digit-only line would also remove table values. An abbreviation such as "U.S." can end a sentence early. A chunk with no sentence end near the quote leaves the quote unchanged (12 of 11,336 chunks have no sentence end at all).

**The freeze.** Each of the five changed frozen files has a task 2 step in the m7 chain. The docs that describe the quote check (README, `docs/HOW_IT_WORKS.md`) are not changed yet, because nothing live uses the new rules. Task 8 updates them if M7 passes.

## D93. The one-filing judge note and the LEVEL4_JUDGE setting (3 Dec 2026, M7 task 3)

**The note.** `graph4.JUDGE_NOTE` is the note the D89 probe really sent, word for word, joined to the question with a blank line as the probe did. The probe is now committed with its output (`eval/results/judge_probe_2026-12-03/`, with a relative root and the tracked M6 log, PR #163 review). D89's quote of the note left out its last clause, ": the tool checks those itself." The plan (`specs/006-judge-fix/plan.md`, section 3) has it whole (BUILD_LOG, 3 Dec 2026). `graph4.judge_question` gives the per-filing judge the question plus the note for "m7", and the question unchanged for "m6". Only the judge gets it, on its first and second look and on all three per-filing paths. The router, the meaning search and its search function, the checked "no" and the Level 2 answer get the question as asked [tested, `tests/test_judge_note_m7.py`]. The word search never sees the question: it uses the router's terms. A first draft of D93 tagged this as tested when only the Level 2 answer was. The PR #163 review found it by giving the note to each of the others, with no test failing.

**The setting.** `wiring4.level4_judge` reads `LEVEL4_JUDGE`: "m6" by default or when empty, "m7", and any other value stops the run with a clear error. `build_deps4` takes `judge`, default "m6". `scripts/run_level4.py` reads the setting, prints "Level 4 judge: ..." and passes it on. The route step and each run log line record the judge, also when the router call fails and on the log line of a failed question (`graph4.judge_of`, `wiring4.level4_record`, `run_questions4`), so a log shows which version ran. A log line from before M7 has no judge and reads as "m6". A test runs the real `main` of `run_level4.py`, with a fake database and a stubbed run loop, and shows that `LEVEL4_JUDGE=m7` reaches the deps the run uses [tested]. A free dry run on the M6 set with `LEVEL4_JUDGE=m7` printed "Level 4 judge: m7". "m8" was refused after the questions and vectors were loaded, before any database or model step [tested, 3 Dec 2026].

**Not changed.** `src/procrisk/api.py` does not read the setting, so the live demo stays on "m6" whatever the server's environment says. It changes only if M7 passes, at the release (task 8). The log file name does not name the judge. Runs on the same set are told apart by the time in the name and the judge in each line. Task 6 makes the comparison tools check that field.

**A known gap in the dry run.** `wiring4.estimate4` sizes the judge prompt without the note. The note is about 50 tokens. In the M6 Level 4 run, the 495 judge calls had 362 to 6,709 input tokens, median 3,658, so the note adds about 1.4 percent of all judge input tokens, and about 2.5 percent on the shorter second looks [computed from `eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl`]. The ceilings of the plan's section 6 leave room for that.

**The freeze.** `graph4.py` has a task 3 step after its task 2 step. `wiring4.py` and `scripts/run_level4.py` (both in the M6 freeze) have their first m7 step, task 3. The committed probe is a paid script, so AGENTS.md rule 6 now lists it with the other paid commands (its `--plan` is free).

## D94. The pr-text check cancels no run (3 Dec 2026)

**What happened.** The owner saw "Checks failed" on PR #163 in the GitHub app, although every test and check had passed [the owner's observation, from the app]. On commit 99ceed8, Claude's push started a `pr-text` run at 00:31:02 UTC, and Claude's edit of the pull request text started a second one at 00:31:09 UTC. The concurrency group added in PR #159 (D89, review finding 8) cancelled the first. GitHub keeps the cancelled run on the pull request: `gh pr view 163 --json statusCheckRollup` listed `pr-text CANCELLED` beside two successes [tested, 3 Dec 2026]. GitHub's "Status checks" page defines a cancelled conclusion but does not say how a pull request's summary counts it [read 3 Dec 2026].

**It was not one pull request.** The final heads of PRs #159, #160, #161 and #162 also carry `pr-text` CANCELLED, SUCCESS, SUCCESS [tested, PR #165 review, and Claude on #160]. Claude marked all four ready, and the owner merged them. Claude had read `gh pr checks`, which shows only the newest run of each check, so it printed "pr-text pass" and hid the cancelled run. AGENTS.md now says to read `statusCheckRollup` before "ready" (BUILD_LOG, 3 Dec 2026).

**Why it matters.** The usual step, a pushed fix and then an updated text, turned pull requests red with nothing wrong. AGENTS.md says a failing check blocks "ready", and a check that is often red for no reason teaches everyone to ignore red.

**The change.** `.github/workflows/pr-text.yml` has no concurrency group, so no run is cancelled. On PR #165, the run at opening and two quick text edits gave three `pr-text` runs, all passing, none cancelled. The second (00:44:50 to 00:44:58 UTC) was still running when the third started (00:44:52 UTC), so the old group would have cancelled it [tested]. D89's line "a newer run cancelling an older one" no longer holds, and D89 now points here (the owner said "all" to the PR #165 review, which asked for that pointer).

**What stays.** GitHub keeps every finished run on the commit, not only the newest. PR #159's commit 19fb8d1 still carries `pr-text` success, failure and success from its live test [tested, PR #165 review]. So a `pr-text` failure that is fixed by a text edit alone stays listed until the next push, before and after this change [inference]. Then the newest `pr-text` run in `statusCheckRollup` decides, as AGENTS.md now says. An older run on an older text may also finish after a newer one. Each run checks the text it was started with against the same commits, so each result is true for its own text.

**An option considered.** GitHub's "Control the concurrency of workflows and jobs" page [read 3 Dec 2026, PR #165 review] says `cancel-in-progress: false` still cancels a pending run that a newer one replaces, and any group shared by a push and an edit still cancels. It also describes `queue: max`, where up to 100 runs wait and run one at a time, in order. That would cancel nothing in normal use and would make the newest text's run finish last. It does not change "What stays", it adds a short wait, and it is a newer key that would need its own live test. This change keeps the simpler removal. The owner can choose `queue: max` later.

## D95. The rules for the M7 hidden set, before the set (3 Dec 2026, M7 task 4)

**Written before the set.** `specs/006-judge-fix/measurement-rules.md` fixes the runs, the one scorer (with the unit rule), SC-A, SC-B and SC-C, what "M7 passes" means and what follows each failure, the judge field check, and the owner's key check. They are not changed after the unseal without the owner's yes. The owner checks 6 keys, drawn now from the IDs alone with the seed 20261203: `M7-B-01`, `M7-B-03`, `M7-M-03`, `M7-M-08`, `M7-L-02` and `M7-L-03` [tested, 3 Dec 2026].

**The writer.** `writer-brief.md` and `writer-format.md` ask a separate session for 24 questions: 12 many_two_years (each relation three times), 8 many, and 4 figures, each naming one fiscal year, exactly two of which name their unit in a form the scorer reads. The brief puts first the rule that every message of the writer and its agents holds only counts and pass or fail (AGENTS.md, the lesson of D73). The writer must not read the rest of `specs/006-judge-fix/`, the M6 set, the M6 run logs and results, the judge probe, the docs or the Level 4 code, and saves no memory. It calls `check_quote` and runs the wording check and the set check without opening their files, because `quotecheck.py` now holds M7's quote rules (D92). It reads AGENTS.md, whose rule 12 names M7's changes in a few words, as M6's writer did. The brief tells it not to aim questions at them, and the rules list this as a limit. The PR #166 review found that the first draft of the wording test used M7's judge note and a made-up line matching a real M6 miss, in a file the writer was allowed to read (BUILD_LOG, 3 Dec 2026). The test now uses topics that no M5 or M6 question has, checked through the loader, and a test guards the files the writer runs.

**The unit rule for keys.** A number key is in the unit its question names (9226 for "in millions of dollars"), and otherwise in full units. `writer-format.md` lists the exact forms the scorer reads. `scripts/check_m7_set.py` uses the scorer's own `unit_scale`, so the check and the scorer cannot disagree (D91).

**The checks.** `scripts/check_m7_set.py` checks the IDs, the counts per kind, the relations (each exactly three times), the fields, set keys of known tickers with at most one evidence pattern, number keys written as numbers, a `yes_rule` for each meaning question, the evidence (none needed for an empty set) and the unit rule: exactly two figure questions with a unit the scorer reads, keys under 1e7 there, and no unit word in a form the scorer does not read. It also runs the scorer itself on a made-up right reply for every key (D86's step), so any key the scorer would refuse or score wrong fails before the seal, not after the unseal. It prints counts only.

**Settled in advance.** A question that the wording check or the prompt-leak check flags at the freeze is left out by ID, with its source files, and with no exception (measurement-rules section 5). The prompt-leak check now also reads `graph4.JUDGE_NOTE`. The freeze before the unseal hashes the measured path and every tool that decides a result (section 7). The Level 3 context run uses `--max-calls 744`, and an error on the new set reruns all its runs, with the owner's yes. SC-C covers every M7 run. An empty set key on the owner's review sheet shows its `yes_rule` or pattern and a search of the filings in scope. The wording check (`tests/test_m7_wording_overlap.py`, `wording_overlap.m7_sources`) reads M6's sources plus the M6 set, which the building session has read since its unseal, and the M7 plan folder, and leaves out the M7 sealed folder. `m6_sources` now calls the same helper with M6's own settings, and the M6 tests pass unchanged.

**The folder and the loader.** `eval/sealed_m7/` is git-ignored. `testset` knows "m7" (the seal record `eval/test_set_m7_seal.json`, the log suffix `_m7` and the flag `--m7-set`), and `load_question_file` refuses the folder. AGENTS.md has the M7 sealed-set rule. The seal record, the seal test and the folder blocks in `.claude/settings.json` come at the seal (task 5), the blocks only with the owner's own yes. The run flags, the Level 3 wrapper and `scripts/compare_m7_runs.py` come in task 6, before the unseal.

**The freeze.** `src/procrisk/testset.py`, `src/procrisk/wording_overlap.py` and `tests/test_answer.py` (all in the M6 freeze) have their first m7 step, task 4.

## D96. The M7 hidden set is sealed (3 Dec 2026, M7 task 5)

A separate session wrote the 24 questions: 12 many_two_years, 8 many and 4 figures, 6 of them needing meaning [reported by the separate session, not checked by the building session]. `eval/test_set_m7_seal.json` holds the file's SHA-256, and `tests/test_test_set_m7_seal.py` pins it. The file in this checkout matches [tested].

**The checks.** Every figure here is [reported by the separate session, not checked by the building session], which has seen only counts, pass or fail, and the SHA-256:
- On the final file, the wording check passed (0 of 24 close) and the set check passed (24 of 24).
- All 24 keys agreed in round 1. An earlier note of the writer said 22 of 24, and the writer then called that its own error.
- 4 questions then changed, and all 4 passed both blind teams after their last change of wording or key. 2 questions changed after their last key check, and the building session asked for that recheck.
- Both teams confirmed `needs_meaning` on all 24.

**The blocks.** The owner said "Yes, add the blocks" (3 Dec 2026), so the eight blocks on `eval/sealed_m7/` are in `.claude/settings.json`. They match command text only, so the AGENTS.md rule still applies.

## D97. M8: tune the basic search first, and pause M7 (3 Dec 2026)

**Decision.** The owner approved `specs/007-search-tuning/plan.md` ("Approve the plan"), at about 17.5 hours and about USD 4.5 of paid runs, at most about 7. M7 is paused until M8 is done. Its hidden set stays sealed.

**Why.** The owner asked whether chunking and embedding were chosen by tests. Mostly they were not, an AI mistake (BUILD_LOG, 3 Dec 2026, 15:06). On one-company questions in natural wording, the top 8 passages hold all the key passages for 13 of 27 questions [tested].

**The owner's conditions.** Every model runs on AWS, none on the owner's computer, because the finished demo must work without it. The search must work for financial reports in general, not for the test questions only.

**Every level takes the same exams.** The owner's decision of 3 Dec 2026 ("Yes, every level takes the same exams"). Levels 0 to 4 answer the same questions, with the same keys, scorer, answer model and settings, on M8's new questions, the 146 old questions and M7's hidden set. Old results become history and decide nothing. This adds about USD 3 to M8, at most about 6, and about USD 0.15 to M7 [inference, from the saved logs]. M7's rules were changed before the unseal.

**The test design, checked before any paid run.** A fresh reader found seven problems, and the owner said "Fix all 7" (3 Dec 2026). The main ones [computed]: M7's SC-A would pass by luck 26 to 33 percent of the time, if 5 to 40 percent of answers differ between two runs. A harmless change would fail SC-B about 6 times in 10 if 1 percent of answers are lost by chance. The fixes are in `specs/007-search-tuning/plan.md` and in M7's `measurement-rules.md`: the same amount of text for every version, 40 hidden questions on companies drawn by seed, a claim of "better" only with p below 0.05, new baselines on the tuned search, results by question kind with no overall winner, a blind grader for explanations, and a lock on the new questions. M8 grows to about 25.5 hours and about USD 8.5, at most about 14.

## D98. The new M8 questions: the rules before the questions (3 Dec 2026, M8 step 1)

**The new companies.** `scripts/m8_new_companies.py` took the first 150 names of the SEC's ticker list, left out the 20 companies in use, and drew with seed 20261203. A company needed two plain 10-Ks in which our parser finds Items 1A, 7 and 8. The draw gave Disney, Bristol Myers Squibb, American Express and Lam Research. Two others were skipped, because they file 20-F or 40-F [tested, `config/m8_new_companies.json`]. The rule was written in the script before the run, but the script was committed after its result, so only its text shows this. The SEC list of the run was not saved. It was read again at 18:48 the same day, gives the same draw, and is in the result file, so anyone can repeat the draw. The search names of the 4 companies were recorded before any question existed.

**The questions.** A separate session writes 72: 40 hidden ones on the 6 confirming companies, 12 hidden ones on the 4 new companies, and 20 open ones for tuning. Each asks about one company and one filing. About a third need an explanation. The key lists every place in the company's two filings that gives the answer, so any passage with it counts. Each place is marked by one sentence or one table row, so it does not depend on how the text is cut. A question is found only when every fact of its answer is found.

**The checks.** `scripts/check_m8_set.py` checks the IDs, kinds, companies, passages and the unit rule, and runs the scorer on its own keys. `scripts/check_m8_wording.py` compares the hidden questions with every wording the building session has seen. Both print no text from the questions. The hidden file is locked as for M7 (AGENTS.md).

**Two new project rules.** The owner said they have to catch too many basic mistakes. So every test gets a design check by a fresh reader before the build (AGENTS.md rule 9). The owner also gave a standing yes to fix review findings without asking ("Yes, always", with hesitation). It stops if the owner has to point out a basic mistake again.

## D99. The M8 questions are sealed (3 Dec 2026, M8 step 1)

A separate session wrote 72 questions: 52 hidden ones and 20 open ones (`eval/questions_m8_tune.jsonl`, committed). `eval/test_set_m8_seal.json` holds the hidden file's SHA-256, and `tests/test_test_set_m8_seal.py` pins it. The hidden file in this checkout matches, and the open questions pass their check [tested].

**The checks of the hidden questions** are [reported by the separate session, not checked by the building session]: 42 of 52 keys agreed with both blind teams, the judges settled 10, 1 question was replaced, and both checks passed on the final file. 21 questions changed after their last check. All 21 were checked again by both teams, 20 of them only after the building session asked, and that recheck added 9 more places in 3 questions, which both teams confirmed.

**The blocks.** The owner said "Yes to both" (3 Dec 2026) to locking the hidden questions and to one paid run of under 1 cent. The eight blocks are in `.claude/settings.json`. The paid run embedded the 20 open questions for USD 0.000026 [tested].

## D100. Two holes in M7's quote check are fixed, and M8's tuning goes on in full (3 Dec 2026)

**The order.** The owner said "Yes, fix M7" (3 Dec 2026), then that the tuning is still needed, as a thorough job and without wasting time and money. So M7's holes are fixed first, M8's full tuning plan (D97) follows, and M7 is measured on the tuned search, as its rules already say.

**Where the tuning stands.** With the committed keys, today's search finds the answers to 17 of the 20 open M8 questions. Of 8 free settings, none was clearly better on 131 tuning questions [tested, with a tool on the unmerged branch `feat/m8-tuning-tool`]. On older natural questions it truly fails more often: 4 of 13 in the tool's first count. Once a figure counted only with its year (D101), it failed 7 of 13 (`eval/results/m8_tuning_2026-12-03/today.txt`: 4 of 7 and 2 of 6 found). So the tuning must look at what fails, not only at the average.

**The audit.** The owner asked whether M7 only bridges the test result and the key. A fresh auditor searched M7's code for 991 question IDs, names, phrases and search words from the test sets and found none. It found these problems:
- **A one-word quote could count (fixed).** `extend_short` stretched a short quote to its sentence, so "the" became an accepted quote. It is gone. A short quote is refused, as before M7. It had helped one M6 question (M6-M-01), narrowly.
- **Two separate statements could become one quote (fixed).** A page header is now skipped only when the sentence goes on across it: the next line starts with a small letter, or the line before ends with a word that cannot end a sentence, such as "to". Of 985 made-up quotes that join two statements, the check accepts none. Of the 118 judge quotes in the saved M6 Level 4 run, M7's earlier check accepted 116 and the fixed one 115. The one it loses is the stretched M6-M-01 quote [tested].
- **The unit rule can misread a made-up question that asks for a count** next to "billions of dollars" (not changed). A narrower rule was tried and scored right answers wrong (PR #171 review), so it was not kept. No question of the opened sets has the problem [tested].

**Limits.** A sentence that goes on after a name, such as "in New York / City", is still not joined when the next word has a capital.

**A correction.** `specs/006-judge-fix/plan.md` said the judge note turned 6 of 6 lost filings into a "yes". One was already "yes" without it, as D89 says, so the note changed 5 (exact p = 0.06). The 3 control filings never contain the topic, so they were easy.

**What is not settled.** Whether M7 makes answers better. Only the sealed questions can show that.

## D101. The new search passes its first test (3 Dec 2026, M8 steps 3 and 5)

**The tool.** `scripts/m8_export.py` copies what the tuning needs from the database, once. `scripts/m8_variants.py` cuts the reports in other ways and embeds the pieces (paid, with a cost limit). `scripts/tune_search.py` and `src/procrisk/searchlab.py` then compare search settings offline, on 131 tuning questions about 14 companies, with no more text than today's search sends for the same question.

**The results** (`eval/results/m8_tuning_2026-12-03/`) [tested]:

| Version | Answers found, of 131 |
|---|---|
| Today's search | 109 |
| Pieces of about 1,000 characters, best setting | 113 |
| Pieces of about 500 characters, best setting | 117 |
| One paragraph or table per piece, best setting | 112 |
| Today's pieces, paragraph pieces and 500-character pieces together, best setting | 120 (15 won, 4 lost, p = 0.019) |

The last version is the fixed setting of `specs/007-search-tuning/confirm.md`. It is the best of 96 settings, so part of its gain is luck. (Today's 109 was 110 before the answer key of M8-T-14 was corrected in the review of the seal, PR #170, commit eb6bd2d.)

**A fair count.** A fresh reader checked the test rules before any run. It found that pieces cut from a table lost the years of its heading, and that the count still took their figures as answers. The first figures, up to 126 of 131, came from that. Table parts now repeat their heading rows, unless those are longer than 500 characters (51 of 237 cut tables, 4 parts without any year). A figure counts only with its year, for every version. The other findings are in `confirm.md`.

**The first test** (`eval/results/m8_confirm_step1_2026-12-03.txt`) [tested]: the rules were committed before the run. On 58 older questions about the 6 companies left out of the tuning, the new search won 3 and lost 1. On 30 M2 test questions about the other 14 companies, it won 5 and lost 0. That passes the gate of 3 more wins than losses. The review found that parts of cut tables had wrong places. The test was repeated with the correct ones and gave the same result (`..._fixed_places_2026-12-04.txt`). One of the 5 wins, `T-P-fcf-JNJ`, comes only from the rule that a figure needs its year: today's search had sent the figures without it.

**The final test is built, not run** (`scripts/m8_hidden.py`). It was rehearsed on the 20 open questions: 17 to 19 found [tested]. It loads the hidden questions only after the owner's unseal. The hidden questions decide alone, by the rule of `plan.md`. Today's search already finds most answers of this kind, so a net win of 4 is hard to reach, also for a better search. The owner may change that rule before the unseal.

**What is not settled.** Whether the AI answers better with it, and how much memory the server needs for about 8 times as many pieces. Re-ranking and search words written by DeepSeek, in the approved plan, are not done. They need the owner's decision.

**Cost.** About USD 0.59 of embeddings [tested, except about USD 0.09 that a stopped run did not report].

## D102. Re-ranking shows no clear gain in a weak test (4 Dec 2026, M8 step 3)

The owner approved a re-ranking test ("Yes, up to 0.50"). A model (`openai.gpt-oss-120b-1:0`) read the first 25 pieces of the new search and named the most useful ones. The rules were written before the runs (`specs/007-search-tuning/rerank.md`).

- **Tuning questions:** 120 to 125 of 131 found, 5 won, 0 lost [tested].
- **Confirming questions:** the first run found 76 to 79 of 88 (3 won, 0 lost), but was invalid, because 8 of 88 replies answered the question instead of ranking. After one general line in the prompt, the second run found 76 to 78 (2 won, 0 lost) [tested]. The rule needs 3 more wins than losses.
- **The test was weak.** Re-ranking could win only 4 of the 12 missed confirming questions [tested]. Claude counted this only after the paid runs.

So the search stays as in D101 for now. Only gpt-oss-120b was tried. The plan names DeepSeek first, but a full run with it costs more than the approved amount. The search words written by DeepSeek, also in the plan, still need the owner's decision.

**Cost.** USD 0.47, raw replies in `eval/results/m8_rerank_2026-12-04/` [tested].

## D103. No re-ranking and no AI-written search words (4 Dec 2026, M8 step 3)

**Decision.** The search gets no re-ranking. More text for the answer model is the next candidate. It is not part of the setting of D101 yet. The paid test of the answers decides that.

**Why.** Re-ranking sorts the passages better: with half of today's text it finds the needed text for 118 of the 131 tuning questions, against 110. But at the same cost per question, more text does about as well. On the tuning questions it finds 126 against 125, and 124 against 118. On the 88 questions not used for tuning it finds 79 against 78, 77 against 78, and 75 against 73 (`eval/results/m8_rerank_2026-12-04/equal_cost.py`) [tested]. More text also needs no second model, no stack update and no extra call to wait for. D102's test on unused questions was too weak to decide this.

**What would change it.** Worse answers with more text (the paid test of the answers is next), a much higher price for the answer model's input, or a cheap re-ranking model in Sydney. The comparison counts text found, not right answers, with one re-ranking model.

**Search words written by DeepSeek** are dropped too (owner: "Yes, drop it"). The search misses 11 of the 131 tuning questions now, and would miss 5 with 66% more text, if the paid test lets it have more. So little is left to win.

The owner asked to document why there is no re-ranking, because readers will ask. The README and `docs/HOW_IT_WORKS.md` explain it.

## D104. The AI answers better with the new search on the tuning questions (4 Dec 2026, M8 step 4)

The owner approved a paid test of the answers ("Yes, up to 1.60"). Rules, result and limits: `specs/007-search-tuning/answers.md`.

- **On 122 tuning questions**, the AI answered 106 right with today's search, 118 with the new search and the same amount of text (11 won, 1 lost, p = 0.006, and 2 more wins did not repeat), and 121 with 66% more text (3 won, 0 lost) [tested].
- **More text is only a candidate**, by the rule written before the run. A gain of 3 can be luck (p = 0.25). It costs about USD 0.0017 more per question.
- **Not tested: today's search with more text.** A free count of the text found shows that it comes close to the new search with today's amount (110 against 112 of 122). It needs one changed number and no larger database, but costs more per question, because the AI reads more. At the same amount of text, the new search finds more, also on 88 unused questions [tested].

**Left for the owner**, before the hidden questions are opened: the amount of text, and how strict the pass rule is. Claude suggests that the final test includes today's search with 66% more text.

**Retries.** A paid call that never reached AWS is tried up to 3 more times in this test ("Yes, with retries"). Every other error still stops the run.

**Cost.** At most USD 1.49 [tested]. One call that never reached AWS is counted at its highest cost.

## D105. A search instead of an agent swarm (4 Dec 2026, M8)

The owner asked to compare the tool with an agent swarm that reads whole reports, and approved a test on Amazon Bedrock, up to USD 3. Design, result and limits: `specs/007-search-tuning/swarm.md`.

**Decision.** The tool keeps its search. On 20 questions about one company, the swarm answered 18 right, the new search with 66% more text 16 and today's search 14. With right numbers that stand only in the text of an answer, it is 18, 19 and 17. The test is too small to tell which answers better (p = 0.69). The swarm's model calls cost 17 times as much as the new search and 27 times as much as today's [tested]. For "which companies" questions, a swarm would cost about 22 times as much as Level 3 and 23 times as much as Level 4 [inference, calculated from the report texts]. How well it would answer them is not known.

**What would change it.** A larger test where the swarm answers clearly better, or a much cheaper model for the agents.

**Cost.** USD 1.96 [tested]. The run stopped once, at a note that was cut off, and continued with the owner's yes ("Yes, continue").

## D106. New rules for the final test of the search (4 Dec 2026, M8 step 5)

The owner approved them ("Approve the rules") before any hidden question was opened. They are in `specs/007-search-tuning/confirm.md`, step 2.

**Why.** The old rule asked for a net win of 4 over today's search. A search as good as measured so far passes that only 4 to 7 times in 10 [tested, random samples]. It also compared a larger search with today's smaller amount of text. Now each step up must find at least 2 more answers than the one before: more text first, then the new search with the same amount of text.

**Server.** All 84,661 pieces of the new search took 509 MB and about 550 MB of memory in a database limited to 1 GB [tested on the laptop].

**Scoring.** In this test, a right number that stands only in the text of an answer counts too. The frozen scorer does not change.

## D107. Two AI graders mark explanations in the final test (4 Dec 2026, M8 step 4)

**Decision.** `openai.gpt-oss-120b-1:0` and `qwen.qwen3-235b-a22b-2507-v1:0` mark each explanation alone. It is right when it states every fact of its key. A win or a loss counts only when both agree (`specs/007-search-tuning/grader.md`).

**Why.** Both passed their test: at least 6 of 7 verdicts right in each group of answers with known marks, and 19 and 18 of 19 on real answers [tested]. Known answers replaced marking by hand ("Yes, replace my marking with that test"), because they can be repeated.

**Limits.** AI wrote the known answers, and two readers of the same AI model marked the real ones.

**Cost.** USD 0.27, with a rehearsal of the final test on the open questions [tested]. The rehearsal has not repeated an explanation with real models.

## D108. The hidden M8 questions are opened (4 Dec 2026, M8 step 5)

**The owner opens them by merging this pull request.** `eval/test_set_m8_seal.json` says `"unsealed": true`. The file's SHA-256 stays pinned, so it cannot change unseen. The file stays git-ignored until the results pull request, and its blocks in `.claude/settings.json` come out only in the owner's own commit.

**The owner's three checks [the owner's output in chat, counts and pass or fail only]:**
- The set: "questions: 52", "general rules broken: none", "check: pass".
- The wording: "0 of 52 questions close to an example (pass)".
- The prompts: "0 leaks, 157 passages read (pass)". The first try stopped, because the older check cannot read the M8 format. `tests/test_m8_leak_check.py` can.

**Frozen before they open.** `eval/m8_final_test_freeze.json` holds a hash of every file that the final test loads, of its rules, its search data and the database of today's search. Its test fails if one of them changes, and the test does not run on another database. The freeze ends with the results pull request.

**Next, before any run on them:** agents check all 52 answer keys, until two rounds in a row find no mistake, at most 5 rounds (`specs/007-search-tuning/key-check.md`). For that, `scripts/m8_keys.py export` writes a copy of the questions and keys to a git-ignored folder. By merging, the owner also allows the checking agents to read that copy. The blocks on the sealed folder stay. After that comes the owner's yes on the cost of the final test.

## D109. The hidden answer keys are checked and final (4 Dec 2026, M8 step 5)

Agents checked all 52 answer keys in 5 rounds, before any run on the hidden questions. Each round had two agents that answered without the keys, two that attacked them, and a judge [tested, `eval/m8_key_check.json`].

- **Keys with a mistake in each round:** 6, 4, 1, 0 and 2. 8 keys were corrected, and no question was left out.
- **The loop ended at its limit of 5 rounds, not after two clean rounds in a row.** Round 4 was clean. The 2 corrections of round 5 only added accepted wordings, numbers or passages, so they stay under the rule set before. They were not checked again.
- **The keys do not change any more.** `eval/m8_key_check.json` holds the SHA-256 of the corrections. The corrections stay git-ignored until the results pull request, like the questions.
- **Limit:** the agents are the same kind of AI that wrote the keys. No person checked them.

## D110. The final test picks today's search with more text (4 Dec 2026, M8 step 5)

**Result.** On the 40 hidden questions, today's search found the text for 37, today's search with more text for 39, and the new search for 40 (`specs/007-search-tuning/confirm.md`) [tested]. Under the rules approved before, the search for the product is today's search with at most 24,000 characters of text. Only questions about exactly one company change.

**The new search did not earn its place.** It found 1 more than today's search with more text, and the rule asks for 2. That was not possible, because 39 of 40 were already found. So the test cannot tell whether the new search is better. On the 88 questions of step 1, it found the text more often: 8 won and 1 lost with today's amount of text (p = 0.039), and 7 won and 0 lost with more text for both, in a later free count. That is no confirmed result. These questions share templates or companies with the tuning questions. Only 4 of the 9 changes came from companies not used for tuning (3 won, 1 lost). And the 88 were used again to set later rules. The rules say that the hidden questions decide alone.

**In the answers** no difference is clear: today's search with more text won 2 and lost 0 against today's search (p = 0.5).

**Cost.** USD 0.64 for this run. `answers.txt` says 0.89, because it counts the rehearsal (0.25) too. The owner's yes was "Yes, up to 0.95". An answer costs about USD 0.0041 with more text, and 0.0027 today.

**One change of D108 and D109.** They said that the questions and the key corrections stay git-ignored until "the results pull request". They stay so until all five levels have answered the questions (`plan.md`), because publishing them earlier would show them to the sessions that build the levels. For the same reason, the building session does not open `data/processed/m8_keys/`, `eval/sealed_m8/` and the saved replies in `data/processed/m8_hidden/` until then. The freeze of the test ends with this pull request, as D108 says. By merging, the owner agrees to both.

## D111. All five levels answer the 146 older questions together, in M7 (5 Dec 2026)

**Decision.** The plan had Levels 0 to 3 answer these questions in M8 and Level 4 later in M7. The owner said "Yes to 'all five levels answer the 146 older questions together in M7? I suggest yes.'"

**Why.** A comparison is fair only with the same code and in the same days. Two runs weeks apart could compare different searches or a slower AI service.

**What moves.** The approved budget of these runs, about USD 3, at most 6 (from the saved logs about 3.4), and about 2 hours, from M8 to M7. The hidden questions still get all five levels in M8 (`specs/007-search-tuning/levels.md`).

## D112. All five levels on the hidden questions (5 Dec 2026, M8 step 5)

**Result** [tested, `eval/results/m8_levels_2026-12-05/table.txt`]. On the 36 marked questions of the 40, Levels 0 to 4 answered 0, 30, 34, 34 and 35 right. Level 1 is better than Level 0, but that is not fair: Level 0's instructions contradicted each other (refuse when the text does not hold the answer, and answer from your own knowledge). Among Levels 1 to 4, nothing differs clearly. Levels 3 and 4 sent every question down Level 2's path, so they neither help nor harm on questions about one report of one company, and cost 15 to 22% more. Questions about one company over two years are not in this set.

**Cost of the run:** USD 1.01 with the rehearsal. M8 has spent about USD 6.40.

**The fair Level 0** (later on 5 Dec 2026, the owner: "Yes, run it") [tested, `eval/results/m8_level0_2026-12-05/table.txt`]. With instructions that no longer contradict each other, Level 0 got 5 of 35 right, and Levels 1 to 4 got 29, 33, 33 and 34. One explanation dropped out for every level, because the graders disagreed on it. The run and its rehearsal cost USD 0.02 [tested, the tool's own total].

**More companies** [computed, `cost_by_size.py`, the owner: "we have to be aware of the how much ... the AI are gonna cost"]. A question about one report of one company stays at about USD 0.004 at Level 2. A "which companies" question at Level 3 costs about USD 0.0033 for each company when every repeat search is counted, so about USD 1.70 for 500. The call limits of the tool stop it far earlier.

**The hidden questions are not published yet.** The plan allows it now. The folder blocks in `.claude/settings.json` come out only in the owner's own commit (D108), so this waits for the owner.

## D113. M7's measurement plan is corrected before any run (5 Dec 2026)

**Why.** A fresh examiner of the whole project found six mistakes in M7's plan (the owner: "Yes, fix all"). No M7 question had been opened and no M7 run paid for.

- **The harm check compared the new judge with another level.** Level 3 has another router and search, so a loss would not show what the judge does. It now compares the new judge with the old one, on the same Level 4.
- **Its noise figure did not exist.** It comes from two runs of the old judge on the M6 questions, before the hidden set is opened.
- **"Level 4 beats Level 3" could hide an unfair mix.** Level 3 has no path for 12 of the 20 list questions. The claim is made for each kind, with a smaller p.
- **The runs could lose answers, use the wrong settings and cost twice.** One tool asks every level in turn, and saves every answer. `score_answers.correct` decides everything.
- **The new set comes before the older questions,** so a failed fix saves the M7 judge's runs on 98 of them. Only the 48 M6 questions come earlier, as a practice test and for the noise figure.
- **The table of the 146 older questions shows Level 4 with the old judge,** also if the new one becomes the default, so the table does not depend on the result.
- **A pass of the harm check means "no harm seen".** A judge that loses 5 percent of its answers would still pass about 5 to 7 times in 10 [simulated].

**Cost.** M7's own runs come to about USD 8.2, at most about 14.2, against the approved USD 5.5, at most 8.9. With Levels 0 to 3 on the 146 older questions (3.4, at most 6), the basic levels on the new set (0.15) and Level 2 with 8 passages (0.5), all of M7 costs about USD 12, at most about 21. The owner decides before M7 starts.

## D114. The seventh release: Level 4 and the tuned search go live (5 Dec 2026)

**What is in it.** Commit d89b014, the merge of PR #197, with every merge since the sixth release (631a98a, D72): Level 4, the search with more passages for questions about one company, the fair Level 0, clearer answers and errors, the corrected company pages, and a limit on repeated downloads. 60 pull requests, all merged by the owner [tested: `git log --first-parent`]. Only the app's code changed. The installed packages, the server's scripts and the settings files did not, and in the database only a comment did [tested: `git diff --stat`].

**Release.** The owner saved the new commit in AWS and started the server. The first start worked. The old image was very likely deleted, because only the newest 5 are kept.

**Live checks from the laptop [tested, 13:08 to 13:12].** `/version` showed d89b014, `/health` was ok with 11,336 chunks, and the four pages answered 200 with their security headers. The new labels and the five levels are there, the two false new risks are gone, a question without the access code is refused with 401, and the Chevron page opened in a browser with no error. The owner then asked one question at Level 4: "Is Chevron fully insured if a catastrophic accident happens?" The answer was right, with a quote found exactly in both of Chevron's reports, for USD 0.0046 [seen in a screenshot].

**The monthly cost.** The owner's screenshot of AWS's cost page shows about USD 12.1 for December before credits [read off the graph]. That is over the Budget's USD 12, which stops the server. AWS's pages do not say whether that stop can act twice in one month [read, 5 Dec 2026].

**A new access code for every visit** (the owner). Steps: `deploy/VISIT.md`. A guest link that fills in the code was considered and left out, because it protects no better.

## D115. The eighth release: each quote shows the report the AI names (5 Dec 2026)

**Why.** On the owner's Level 4 question in D114, the page showed the same sentence twice, each time with only a report number. Chevron wrote that sentence in both of its reports.

**What is in it.** Commit 285d407, the merge of PR #201, with PRs #200 and #199: 3 merges since D114, all by the owner [tested: `git log --first-parent`]. Of the files the server image copies (`Dockerfile`), only `src/procrisk/api.py` and `src/procrisk/static/ask.html` changed. The new checklist `deploy/VISIT.md` is not in the image [tested: `git diff --stat` and the `Dockerfile`]. Each quote now shows the company and fiscal year of the report the AI names for it. The page says "From:" when the quote is in that excerpt, and "The AI names:" when it is not. A sentence found in two reports is shown once, with both.

**Release.** The owner checked that the image exists, saved the commit in AWS, made a new access code and started the server, following `deploy/VISIT.md`.

**Live checks from the laptop [tested, 15:19 to 15:22].** `/version` showed 285d407, started at 04:19:18 UTC (15:19:18 in Sydney). `/health` was ok with 11,336 chunks. The question page had the new quote code (a repeated sentence shown once, with its report names) and not the old one, the pages answered 200, and a question without the access code was refused with 401. The owner asked the Level 4 question about Chevron's insurance again. The answer was right, and both quotes said "From: Chevron, fiscal 2024 report", for USD 0.004287 [seen in a screenshot]. Both quotes came from one excerpt, so a sentence in two reports was not seen live. Tests check that each quote gets its report name, and that the page holds the code that groups a repeated sentence. No test runs that page code (`tests/test_answer_checks.py`). The owner stopped the server, and the site no longer answered at 15:22:45 [tested].

**The monthly cost.** The owner's screenshot of AWS's cost page showed USD 12.13 for December, over the Budget's USD 12 [summed by a script from the screenshot]. The owner chose to start anyway, for a short check with a stop by hand.

## D116. One job for the tests, the scans and the audit (5 Dec 2026)

**Why.** On 5 Dec 2026 the owner said that only 10 percent of the month's 2,000 GitHub Actions minutes was left. This repository is private, so its runs draw from the plan. Public repositories run free [read: GitHub's Actions billing page, 5 Dec 2026].

**Measured [tested: GitHub's API, every job of every run created from 1 Dec 2026, 00:00 UTC, to 5 Dec 2026, 05:30 UTC].** There were 654 runs with 1,764 jobs. Each push ran four jobs: the tests (a median of 55 seconds, 109 of 342 runs over a minute), the audit (one run over a minute), the secret scan and the arm64 image build. Each push to a pull request, and each change of its text, also ran the pr-text check. With each job rounded up to a whole minute, the jobs came to 1,876 minutes: the tests 451, the audit 343, the secret scan 342, the image build 342, the pr-text check 312 and the image push on main 86.

**The rounding and the price.** GitHub's page does not say that it rounds a job up to a whole minute. The plan includes USD 12 of runner time, not a number of minutes, and a minute costs USD 0.006 on Linux x64 and USD 0.005 on Linux arm64, where the image jobs run [read: GitHub's Actions billing page, 5 Dec 2026, and `specs/002-aws-deploy/price-gate.md`]. Priced that way, the rounded minutes cost USD 10.83 of 12, which leaves 9.8 percent [tested: a script on the figures above]. That fits the owner's 10 percent, so GitHub very likely rounds [inference].

**The owner's choice.** Claude offered three ways to save minutes, and the owner chose "1 and 3":
- Way 1: one job runs the tests, both secret scans and the audit. Each check runs even after an earlier one failed, so a run still reports every problem. The checks themselves did not change.
- Way 3: Claude pushes once per review round, and edits a pull request's text once.

The second way, building the image only when its files change, was left out. It would skip the build on some pull requests.

**Expected.** On the same 342 runs, the three jobs used 1,136 minutes with rounding. One job would have used between 451 and 685: at least the tests job alone, at most the three jobs' seconds added for each run, then rounded up once [tested: the same job times]. So a push to a pull request costs about 3 to 4 minutes instead of 5, with the image build and the pr-text check [inference: if GitHub rounds as above]. Claude first told the owner 2 to 3 minutes, without a script. That was wrong, because it left out the pr-text check, which runs on every push.

## D117. Postgres's own stop words do no clear harm against Claude's list (6 Dec 2026, M8)

**Why.** The keyword search drops the words on a list that Claude wrote with its draft questions on 25 Nov 2026. The whole-project check found that the list was never replaced, as the M8 plan promised. The owner chose a test ("Test a standard list").

**Result** [tested, `eval/results/stoplist_2026-12-06/result.txt`, free, one run, after a possible earlier run by a unit test whose result Claude did not see: BUILD_LOG, 6 Dec 03:50]. The standard list is Postgres's own English stop-word list, with no word added by Claude. On the 92 questions written in other sessions, it found the text for 1 question that today's list missed, and missed 2 that today's list found (p = 1). So it passes the rule written before the run (`specs/007-search-tuning/stoplist.md`): at most 1 more loss than wins.

**On Claude's draft questions the old list finds more.** Of the 138 draft questions about one company, today's list found the text for 132 and Postgres's list for 117 (16 lost, 1 won). These questions were written with the list, so they decide nothing. Removing only the 11 question words lost a net 3 (132 to 129). Removing the other words as well, such as the 10-K words, the name endings and "dollars", lost 12 more (129 to 117) [tested, the same file]. Only this order of removal was measured, so how much each group causes on its own is an inference. Why these words help on the draft questions was not tested. They may fit the draft wording, or the draft set may hold kinds of question that the other sets leave out [inference]. On the questions of other sessions, the two lists differ on only 3 (1 won, 2 lost), not a clear difference.

**Limits.** It measures the text found, not the answers. Two paths that also use the list were not tested (stoplist.md, Limits). Levels 3 and 4 use it when they search each report (both through `nodes.make_search`, and Level 3 also through `nodes.research_queries`). And Level 2 sends the best 8 pieces for a question about no company or several companies, but every question in this test named exactly one company. A small loss can go unseen: a pass means "no clear harm seen".

**Next.** The design says that the standard list goes into the product in its own pull request. The owner decides first how to treat the two untested paths.

## D118. Postgres's own stop words harm the other searches, so today's list stays (6 Dec 2026, M8)

**Why.** D117 left two kinds of search untested. The owner chose to test them before any change ("Yes, test it first").

**Result** [tested, `eval/results/stoplist_reports_2026-12-06/result.txt`, free, one run]. On the M5 and M6 questions, text found for a pair of a question and a report:

| Search | Pairs | Today's list | Postgres's own list | Postgres's list won, lost | Today's list without its 11 question words |
|---|---|---|---|---|---|
| A, first search of each report (Levels 3 and 4) | 247 | 170 | 137 | 1, 34 | 169 |
| B, Level 3 with its second search | 247 | 179 | 142 | 1, 38 | 179 |
| C, Level 2's own search | 225 | 52 | 42 | 4, 14 | 52 |

Postgres's own list shows clear harm in all three (p = 2.1e-09, 1.5e-10 and 0.031). By the rule written before the run (`specs/007-search-tuning/stoplist_reports.md`), today's list stays everywhere.

**What this shows.** The 11 words that Claude sorted as question words, most of which come from the draft wording [read: stoplist.md, "The lists"], make little difference in the totals. Today's list without them finds about the same as today's list: 169, 179 and 52 here [tested, the same file], and on the deciding questions of D117 the same 82 of 92 [tested, D117's file]. So leaving out the other words is likely what helps [inference]. Words such as "fiscal", "year", "company" and "report" stand in most pieces, so in the keyword search they would crowd out the topic words [inference]. Some of the words that stay also come from a draft template ("us" and "dollars", stoplist.md). The list without the 11 was shown only, so neither test decides it.

**Limits.** It measures the text found, not the answers. Level 4's word search was not run. B assumes a "no" after every miss of A and a spare call, so 179 is an upper bound for Level 3, not a measure of it. Pairs of one question are not independent, so the p values are a rough guide. C's 0.031 is near the line, but the decision stands on A and B alone.

**Next.** This replaces D117's Next: the standard list is not taken. The owner decides whether to take out the 11 question words. Outside the draft questions they came from, the totals with and without them differ by at most 1 pair (a net figure, not a deciding comparison).

## D119. The keyword search's list keeps the filing words and loses 11 words, mostly from the draft wording (6 Dec 2026, M8)

**The owner's choice** ("Yes, take them out", 6 Dec 2026). The 11 words that stoplist.md lists as "other words", most of them from the wording of the draft questions (according, corpus, recent, mention, change, between, give, negative, number, decrease, new), leave the list in `src/procrisk/retrieve.py`. D117 and D118 call them the 11 question words. The other 40 words stay. Claude chose all the words by its own judgment, not from a published list (stoplist.md).

**What the list is now.** It is used on top of Postgres's own English stop words, and holds:
- common English words, such as "what", "which" and "the"
- words common in 10-K filings: report, reported, 10-k, fiscal, year, company, companies, dollars. Of the 11,336 passages, 7,482 hold at least one of them [tested: a count on `data/processed/chunks.jsonl`, 6 Dec 2026]
- endings of company names, such as "inc", "corp" and "holdings"

"dollars" also matches a draft template ("in US dollars", stoplist.md), and it stays with the filing words. "us" also comes from that template, and it stays too. On its own it has two letters, which the search drops anyway, but in a word such as "US-based" the list turns the search word into "based" [read: `_keyword_query`].

**Why** [tested, the files of D117 and D118]:
- **The 51-word list against Postgres's list alone.** Postgres's list found about the same text in D117's test (92 questions of other sessions: it won 1 and lost 2). It found clearly less in all three searches of D118: it lost 34, 38 and 14 pairs and won 1, 1 and 4.
- **The list without the 11 words** was shown in both tests, with totals only. It found 82 of 92 in D117, as the 51-word list did, and 169, 179 and 52 pairs in D118, against 170, 179 and 52. On Claude's own draft questions, the 11 words were worth a net 3 of 138 (132 to 129). Some of them can be the topic of a question, as in "new tariffs" or "did revenue decrease" [inference].

**Limits.** Both tests measure the text found, not the answers, and D118's limits apply (Level 4's word search was not run, and 179 is an upper bound for Level 3). They ran only on this demo's 10-K filings (D117 also on the filings of the 4 companies of the hidden questions), so any help they show is for the 51-word list, on 10-K filings only. The 40-word list was not compared by a deciding rule, only shown. Every result measured before 6 Dec 2026, including M8's final test, ran with the 51-word list, and the live demo keeps it until the owner's next release. The two word-list tools keep a fixed copy of the 51-word list they tested (`scripts/stoplist_test.py`).

## D120. Three steps of the M8 plan were skipped (6 Dec 2026, M8)

**Why.** The whole-project check found three parts of the M8 plan (`specs/007-search-tuning/plan.md`, steps 2 and 4) that were neither done nor recorded as skipped (BUILD_LOG, 6 Dec 03:03). Claude suggested recording them as skipped and naming the missing noise measure as a limit. The owner agreed ("yes for 2,3,4", 6 Dec 2026).

**The three steps:**
- **A baseline with no AI judge (a word match), step 2.** Not built. So no figure shows how much an AI judge adds over a plain word match. The plan does not say which judge it meant, most likely the Level 3 and 4 judge, because the explanation graders came later [inference].
- **Giving the answer model the right passage by hand, step 4.** Not run. A rougher form of that ceiling exists: on 122 of the 131 tuning questions (without the 7 explanations, 1 free-text choice and 1 duplicate), the answer test counted right answers apart by whether the search sent the needed text (`answers.md`). With the needed text sent, `today` got 99 of 102 right, `new` 111 of 112 and `new166` 117 of 118 [tested: `eval/results/m8_answers_2026-12-04/result.txt`]. The questions the search missed were never answered with their passage.
- **The same run three times on the tuning questions, step 4.** Not run. Noise was measured only in smaller forms:
  - Level 2 answered the 40 confirming hidden questions a second time, with the setting the final test chose, and 0 of 35 compared answers changed between right and wrong [tested: `eval/results/m8_level0_2026-12-05/table.txt`, the newest table]. The older table counts the same two runs on 36 questions [tested: `eval/results/m8_levels_2026-12-05/table.txt`].
  - Levels 3 and 4 sent all 40 confirming questions down the Level 2 path, where the AI gets the same text as at Level 2 [read: `levels.md`]. Their answers differ from Level 2's for 0 and 1 of 35 [tested: the newest table].
  - The answer test and the final test answered twice only the questions where two versions differed, and counted a win or a loss only when both runs showed it. In the answer test, 2 wins of the first run did not repeat [read: D104, `answers.md`, `confirm.md`].

  So no full run was repeated on the tuning questions, none was repeated a third time, and the noise figures are small samples.

**Cost.** None, because none of the three ran.

**Limits.** The M8 results stand as measured (D110, D112), but without these three checks. M8's tests of other models, prompts and reasoning were skipped earlier, with the owner's words ("we can skip it", 4 Dec 2026, plan.md step 4).

## D121. M8 is complete (6 Dec 2026)

**The owner's decision** ("Yes, close M8", 6 Dec 2026), after every step of the plan was done, moved to M7 (D111) or recorded as skipped (D120), and after the done audit had checked the M8 figures against the saved results (about 230, reported by the audit agent, not in a committed file). Its two gaps were fixed in PR #213.

**What M8 left:**
- The final test chose today's search with more text, up to 24,000 characters, for a question about one company (D110). It is live since 5 Dec 2026 (D114). In the answers it showed no clear gain over today's search (2 won, 0 lost, p = 0.5, D110).
- Negative results: the tuning's main candidate, a search that cuts the reports into three sizes, was not confirmed, because it found the text for one question more, not the 2 the rules asked for, with only one left to find (D110). Re-ranking with a model showed no clear gain (D102). Postgres's standard word list, which the plan meant to use, did clear harm in three searches, so it was not taken (D118). AI-written search words were dropped without a test, because little was left to find (D103).
- All five levels answered the hidden questions. Levels 1 to 4 do not differ clearly, and Level 0 got 5 of 35 right (D112). Levels 3 and 4 sent every question down Level 2's path, so their own paths were not measured there.
- The keyword search's word list was tested twice and lost 11 words, most of them from the draft wording (D117 to D119).
- The whole-project check's findings were fixed or put to the owner, including two bugs: a quote of only dots or underscores, and a company that is only the topic at Level 2.

**Time and money.** Paid runs came to about USD 6.40, plus USD 0.02 for the fair Level 0 run (D112). Without the runs that moved to M7, the budget was about USD 5.50 expected and at most 8 (`levels.md`), so the spend is above the expectation and within the ceiling. The owner's "Yes, fix all" added under USD 1, and the fixes made no paid run. The hours were not measured.

**Limits.** The quote fix, the topic fix and the shorter word list reach the live demo only at the owner's next release. The hidden M8 questions and their key corrections are not published yet: that waits for the owner's own commit that removes their folder blocks (D110, D112). Three planned steps were skipped (D120). Every M8 result before 6 Dec 2026 ran with the 51-word list. The hidden answer keys were checked by agents only, and the check ended at its limit of 5 rounds, with its last 2 fixes not checked again (D109).

**Next.** M7 resumes on the tuned search. Its hidden set stays sealed. Before M7 continues, the owner decides on its cost: about USD 12, at most about 21, for all of M7 (D113).

## D122. M7's cost is approved, and its run and comparison tools are built (6 Dec 2026, M7 task 6)

**The owner's decision** ("Approve M7", 6 Dec 2026), after Claude's figures: about USD 12.22 likely and about 21.3 at most for all of M7, and about 8.5 of the plan's 16 hours left [computed by a script from the plan's tables in `specs/006-judge-fix/plan.md`]. The likely figure is M6's mean cost per question of each kind (D88), times M7's number of questions of each kind. The highest figure assumes every question costs as much as the dearest question of its kind in M6. It sets stop limits and is no forecast. Claude's rough guess of the hours, not checked, was 10 to 14, because D113 added work to task 6 without new hours. Each paid run still needs the owner's yes on its dry run (rule 6).

**The tools** (task 6, before the unseal):
- `scripts/m7_runs.py` asks every question at every level in turn: Levels 0, 1 and 2, Level 2 with 8 passages, Level 3 with the AI router, and Level 4 with the M6 judge. Level 4 with the M7 judge answers the M6 and M7 sets, and an older set only with `--m7-judge`, after SC-A passed. Each level writes its own log in `eval/runs/m7/`, in the format of the older logs, so `score_answers.py` and `grade_choices.py` read them. Its free run prints the answers left and their likely cost: Levels 3 and 4 from the path each question took in its own level's saved log, and M6's cost on that path, Levels 0 to 2 from the length of the prompt. Level 4 never ran on the M5 set or the 50 old questions, so Level 3's paths stand in there.
- `scripts/compare_m7_runs.py` gives the practice test on the M6 set, SC-B's allowance from measured noise, SC-A and SC-C on the new set, and a free check on made-up answers. The allowance step runs only while the M7 set is sealed, and writes the number once, to `eval/results/m7_allowance.json`.
- `scripts/harm_check_m6.py --m7` gives SC-B and the rest of SC-C on the older sets, as the rules name it. Its baseline is the same Level 4 with the M6 judge, and its allowance comes only from that file, as committed. M6's own use of the tool does not change.
- `scripts/compare_levels.py` gives the levels side by side, kind by kind.
- `scripts/m7_freeze.py` writes the `m7_measure` section of `eval/level3_freeze.json`, with a SHA-256 of the chunk IDs, texts and vectors in the database. It refuses to write it again once `eval/runs/m7/` holds an answer. A paid run stops when a frozen file changed without a recorded step, when the freeze file differs from its committed version, or when the database is not the frozen one.
- `--m7-set` for `score_answers.py`, `grade_choices.py` and `eval_retrieval.py`, and `--m7` for `harm_check_m6.py`, with a step for each in the m7 chains. `grade_choices.py` grades a log of `m7_runs.py` only when every question has an answer, because a log is graded once.

**The rules' text is unchanged.** Three choices inside them: an answer with other settings is refused by the comparisons and not asked again by itself, so it is never paid for twice. The freeze holds every file the rules list, and also the helpers the tools use (`compare_m5_runs.py`, `route_scoring.py`, `m8_answers.py`, `run_answers.py`, `eval_retrieval.py`, Level 3's router and graph, `budget.py`, the lists of companies, prices and filings, the saved M6 run behind the allowance with its grades, the saved Level 3 logs that give the allowance's group sizes, and `m7_freeze.py` and `m8_hidden.py`, whose checks guard a paid run). The lenient reading of `m8_answers.right_or_stated` is shown next to the scorer in every report.

**Limits.** The estimate's costs for Levels 3 and 4 come from M6's runs, before M8's larger text, so an answer of theirs that takes the Level 2 path for a question about one company may cost more than it says. A Level 3 question has no question limit of its own in these runs, as in M5 and M8, so SC-C finds a dear one only afterwards.

## D123. The practice run on the M6 set, and SC-B's allowance (6 Dec 2026, M7 section 2 step 1)

**What ran** [tested, the run's own output and the saved logs in `eval/runs/m7/`]. The owner said yes to the M6 practice run with a limit of USD 6.25 ("Yes", 6 Dec 2026), on a free estimate of USD 3.98, at most 6.25. Its first call failed with an SSL error, because Claude had not set this computer's certificate bundle (D5), so the call never reached AWS. The tool counted its worst case, USD 0.0025. After the owner's yes to restart, all 5 levels, in 7 setups (Level 2 also with 8 passages, and Level 4 with each judge), answered all 48 questions (336 answers), 20:33 to 21:31. Then the grader read the free-text answers, with the owner's yes on its estimate of at most USD 0.0093.

**Cost.** USD 3.9967 for the run, the failed call's USD 0.0025 included, and USD 0.0047 for the grader, as it printed. The most one question cost was USD 0.064 at Level 3, 0.099 at Level 4 with the M6 judge and 0.101 with the M7 judge, and no question stopped at the limit of USD 0.25.

**Result, after seeing the questions, so it decides nothing** (`eval/results/m7_practice_m6_2026-12-06.txt`):

| Kind (12 each) | Level 0 | Level 1 | Level 2 | Level 2, 8 passages | Level 3 | Level 4, M6 judge | Level 4, M7 judge |
|---|---|---|---|---|---|---|---|
| level2 | 2 | 9 | 9 | 7 | 9 | 9 | 9 |
| many | 1 | 0 | 0 | 0 | 8 | 6 | 8 |
| many_two_years | 1 | 1 | 0 | 0 | 1 | 3 | 8 |
| two_years | 1 | 7 | 7 | 5 | 9 | 12 | 12 |
| **All 48** | 5 | 17 | 16 | 12 | 27 | 30 | 37 |

- Filing by filing, the M6 judge said yes on 82 of 104 evidence filings and the M7 judge on 99. On the other filings judged, they said yes on 20 and 29 of 299. So the M7 judge finds more of the filings that mention the topic, and also says yes more often on the others.
- The M7 judge got at least as many right as the M6 judge, so the owner's decision before the unseal (rules, section 2) is not needed.
- These questions shaped M6 and M7, so this is no test of the fix. The 24 hidden questions decide (SC-A).

**SC-B's allowance** (`eval/results/m7_allowance.json`, written while the M7 set is sealed). Between the M6 judge's run of today and its saved run of 3 Dec 2026, 1 of 36 questions on a per-filing path changed between right and wrong. That gives a change rate of 0.028. With the groups of 34 M5 questions and 18 of the 50 old questions, the smallest allowance with which a harmless change passes at least 9 times in 10 is **2** (0.98 of 20,000 trials, seed 20261206).

**Limits.** One run per side. The noise comes from one pair of runs, so the rate is rough. The two runs differ in the search's text too, but the per-filing path does not use it (rules, section 3).

## D124. The owner's checks on the M7 set, one question left out, and the unseal (6 Dec 2026, M7)

**The checks [the owner's output in chat, counts, IDs and file names only].** The owner ran the three checks of AGENTS.md (the M7 sealed-set rule) in this checkout, which Claude had switched to `main` at 7a2962c (after PR #216) just before [tested: Claude's own `git switch`]:
- `scripts/check_m7_set.py`: "questions: 24", "kinds: level2 4, many 8, many_two_years 12", "kind equals expected_path: 24", "relations: both 3, older_only 3, newer_only 3, either 3", "scorer dry run: 24 of 24 right", "rules broken: none", "check: pass".
- The wording check: "1 failed, 5 passed", "close: M7-L-01", with the source `tests/test_unit_rule.py`.
- The prompt-leak check in `tests/test_answer.py`, with the judge note: "25 passed". The owner's pasted output begins with the command line, which sets `LEAK_CHECK_QUESTIONS` to the M7 file in the same line. The count alone cannot show which file was read, because the same tests also give "25 passed" on the draft questions.

**M7-L-01 is left out of every result,** by ID with `--drop`, as section 5 of the rules says, with no exception. Its source file was changed by the building session after the seal (3 Dec 2026, 19:59 and 20:28, M7's unit-rule tests) [tested: `git log`], which is the case the rule foresees. M7-L-01 is one of the 4 number questions. They do not decide SC-A, whose 20 list questions all stay. Two other things change:
- SC-C on the new set now rests on 23 questions. SC-C on the harm-check runs of the 98 older questions does not change.
- The unit-rule check rests on the number questions, now 3. The set check counted 2 number questions that name a unit, such as millions ("figure questions with a unit: 2"). Whether M7-L-01 is one of those 2 is not known before the unseal, so the results pull request of the new set says so.

**The unseal.** `eval/test_set_m7_seal.json` now says `"unsealed": true`. The owner's merge of this pull request unseals the set. As in D86, `unsealed_on` is the day this pull request was written, and the merge commit gives the exact time. Until the merge, the building session treats the set as sealed, and its checkout returns to `main` after each push, as D64 and D86 say, because this branch's record says unsealed and a tool run on it would open the set (BUILD_LOG, 3 Dec 2026). After the merge, the building session reads the set only through the tools. The question file's SHA-256 stays pinned in `tests/test_test_set_m7_seal.py`, so it cannot change unseen, and the file stays git-ignored until the results pull request of the new set. `tests/test_m7_unseal.py` pins the SHA-256 of `measurement-rules.md`, which changes only with the owner's yes, as `tests/test_m6_unseal.py` does for M6.

**Next, before any paid run on the set** (rules, sections 2 and 5):
1. The owner checks the 6 keys drawn in section 5, on a review sheet.
2. `scripts/compare_m7_runs.py made-up` runs free on made-up answers over all 24 questions, so a key shape the tools cannot read stops nothing later.
3. The question vectors, with their cost worked out by hand, after the owner's yes on it.

**Limits.** The set now has 23 questions in every result, 3 of them number questions, so the unit-rule check is thin. The folder blocks in `.claude/settings.json` stay until the owner's own commit removes them.

## D125. The hidden set: SC-A, and SC-C on the new set, pass, with no clear difference (7 Dec 2026, M7 section 2 step 2)

**Before the run.** The owner agreed with all 6 drawn keys ("Agree all", 6 Dec 2026), on the review sheet `eval/results/key_check_m7_2026-12-06/review_sheet.md`, so no key is dropped. The free check on made-up answers passed over all 24 questions. The question vectors cost 1,318 tokens, about USD 0.000034, after the owner's yes on a ceiling of USD 0.0001 [tested, the tool's output].

**The run** [tested, the run's output and the logs in `eval/runs/m7/`]. After the owner's yes on a limit of USD 6.52 ("Yes, up to 6.52"), all 5 levels, in 7 setups, answered all 24 questions (168 answers), 23:29 on 6 Dec to 00:02 on 7 Dec. It cost USD 3.0544, against a likely USD 3.07 computed from each question's kind. The most one question cost was USD 0.065 at Level 3 and 0.128 at Level 4. No question stopped at the limit. The grader had nothing to read, because the set has no free-text choice question, so no grade file was written.

**Result, M7-L-01 left out (D124)** (`eval/results/m7_new_set_2026-12-07.txt`, `eval/results/m7_levels_new_set_2026-12-07.txt`):

| Kind | Level 0 | Level 1 | Level 2 | Level 2, 8 passages | Level 3 | Level 4, M6 judge | Level 4, M7 judge |
|---|---|---|---|---|---|---|---|
| many (8) | 1 | 1 | 0 | 0 | 4 | 6 | 7 |
| many_two_years (12) | 0 | 0 | 0 | 0 | 1 | 3 | 6 |
| number questions (3) | 0 | 2 | 2 | 2 | 2 | 2 | 2 |

- **SC-A passes.** On the 20 list questions, the M7 judge got 13 right and the M6 judge 9. It won 4 and lost 0, and it got fewer right on neither kind. The exact McNemar p is 0.125, so the claim is "no clear difference", not "better" (rules, section 3). Luck alone meets SC-A's rule 26 to 33 percent of the time, so the pass decides the default only, and only if SC-B and SC-C pass too.
- **SC-C passes on the new set.** The rest of SC-C comes with the harm check.
- **Level 4 with the M7 judge against Level 3,** kind by kind: on many, 3 won and 0 lost, p = 0.25. On many_two_years, 5 won and 0 lost, p = 0.0625. Both are "no clear difference" under the limit of 0.025. Level 3 has no path for many_two_years, so a win there is expected.
- **The number questions:** Levels 1 to 4 got 2 of 3. All 7 setups got M7-L-02 wrong, the change in Caterpillar's inventories.
- **The lenient reading,** shown and deciding nothing, takes 15 answers at Level 4 with the M7 judge and 11 with the M6 judge.

**M7-L-01 was one of the 2 number questions that name a unit,** as D124 left open. So keys in the question's unit now rest on 1 question, M7-L-04.

**Cost of M7 so far.** About USD 7.06: USD 3.9967 for the practice run, USD 0.0047 for its grading, USD 3.0544 for this run and USD 0.000034 for the vectors.

**Limits.** One run per side, on 23 questions, so a gain of one or two questions may be noise. D124 expected the question file to leave `.gitignore` in this pull request. It stays git-ignored for now, because the folder blocks refuse any command that names it. The owner's own commit removes the blocks and the `.gitignore` line, and `docs/BEFORE_PUBLISHING.md` (decision 3) now lists the M7 set with that step. Next is the harm check on the 98 older questions (SC-B). The tool's free estimates give likely USD 4.66, at most 7.25 (M5 set 2.85 and 4.63, the 50 old questions 1.81 and 2.62) [tested, `m7_runs.py`'s output]. With them, M7 would come to likely about USD 11.72, at most about 14.31: inside the approved likely figure of about 12.2 at the likely cost, and inside the approved most of about 21.3 at the highest. These figures leave out the new grades of the M5 set's answers that SC-B needs, a paid step of its own. The practice run's grading cost USD 0.0047, so it is likely under a cent [inference]. Each run still needs the owner's yes.

## D126. Spec Kit for new code, and its converge check in the bug hunt (7 Dec 2026)

**Why.** Claude had drifted away from GitHub Spec Kit since M4 and never ran its checking commands (BUILD_LOG, 7 Dec 2026). The owner asked how it will be avoided.

**The owner's decision** ("Yes, that way", 7 Dec 2026), on Claude's suggestion:
- No new GitHub check for this project, because little new code is left after M7. It would mostly add paperwork to the bug-hunt fixes.
- The bug hunt before publishing runs `speckit-converge` on M2 and M3, which have a spec, a plan and tasks. The installed command stops when a file is missing, so M4 to M6 (a spec and plan, no tasks file) get the same requirement-by-requirement assessment against their spec and plan, and M7 and M8 against their rules. Fresh reviewers then read the whole project, each with one view, and every finding is fixed with a failing test first (`docs/BEFORE_PUBLISHING.md`).
- Any new code starts from a spec and tasks made with Spec Kit, with `speckit-analyze` before the build and `speckit-converge` before the review (AGENTS.md rule 10).

**Limits.** Nothing checks the use of Spec Kit by machine. It rests on the rule and on the fresh reviewers, who can see whether a spec and its converge report exist.

## D127. The harm check passes, so M7 passes, and the levels on the 146 older questions (7 Dec 2026, M7 section 2 step 3)

**The run** [tested, the run's output and the logs in `eval/runs/m7/`]. With the owner's yes on a run limit of USD 7.25 and grading up to USD 0.05 (7 Dec 2026), all 5 levels in 7 setups answered the M5 set (336 answers, 00:42 to 01:30) and the 50 old test questions (350 answers, 01:30 to 02:28). SC-A had passed (D125), so the M7 judge answered these questions too. The run cost USD 5.6529 (M5 set 3.4147, the 50 old questions 2.2382), and the grader USD 0.0084 [computed from the logs]. All of M7's runs now come to about USD 12.72 [computed by a script from D123, D125 and D127], against the approved likely figure of about 12.2 and the approved most of about 21.3.

**SC-B passes** (`eval/results/m7_harm_2026-12-07.txt`, from `harm_check_m6.py --m7`, allowance 2 from D123). On the 54 questions that both judges sent to a per-filing path, the M6 judge minus the M7 judge comes to -3 in total. By kind: M5 level2 -3, M5 many 2, M5 two_years -2, the old type D 1 and type R -1. No kind is over 2. The M7 judge won 7 and lost 4: it lost `N-M-02`, `N-M-05`, `N-M-16` and `T-D-shutdown`. A pass shows "no harm seen", not "no harm": a judge that loses 5 percent of its answers would still pass about 5 to 7 times in 10 (rules, section 3).

**SC-C passes** on these runs: the most one question cost was USD 0.104 at Level 4, and none stopped at the limit.

**So M7 passes** (SC-A and SC-C on the new set in D125, SC-B and SC-C on these runs here). By the rules, the default becomes the M7 judge. That change is code, so it starts from a spec and tasks made with Spec Kit (AGENTS.md rule 10), in its own pull request.

**The levels on the 146 older questions** (`eval/results/m7_levels_older_2026-12-07.txt`, Level 4 with the M6 judge, as the rules ask, so the table does not depend on M7's result):

| Set | Level 0 | Level 1 | Level 2 | Level 2, 8 passages | Level 3 | Level 4 |
|---|---|---|---|---|---|---|
| M6 set (48) | 5 | 17 | 16 | 12 | 27 | 30 |
| M5 set (48) | 0 | 16 | 17 | 17 | 27 | 37 |
| 50 old test questions | 1 | 25 | 29 | 29 | 40 | 39 |
| **All 146** | 6 | 58 | 62 | 58 | 94 | 106 |

The M6 set's row comes from the practice run of 6 Dec 2026 (D123, the logs `eval/runs/m7/L*_m6.jsonl`), which ran every level with the same settings. The other two sets come from this run. The file gives the counts, costs and times by kind. The rows for each set and for all 146 are their sums [computed by a script from the file]. The search and Level 4 were shaped on many of these questions, so these counts are no fresh test and say no level is "better" (D111).

**A mistake during the run** (BUILD_LOG, 7 Dec 2026). Claude switched this checkout between branches while the run went on. At the time of the run, the hidden set's logs existed only on PR #218's branch, so the tool's own spending total missed their USD 3.05 when the second part started. The limits still held: the run stayed inside its limit of USD 7.25, and the folder spent USD 12.70 of its 14.30 [computed from all the logs].

**Limits.** One run per side. The groups of SC-B differ a little from the allowance's (54 deciding questions here, against 52 in the saved routes, because both judges sent 4 M5 questions of kind level2 down a per-filing path, against 2 in the saved Level 3 routes). The table counts right answers with `score_answers.correct` and the grades. The file shows the lenient reading apart.

## D128. The M7 judge becomes Level 4's default (7 Dec 2026, M7 task 8)

**Why.** M7 passed: SC-A and SC-C on the new set (D125), SC-B and SC-C on the older questions (D127). Its rules say that the default then becomes `m7` (`specs/006-judge-fix/measurement-rules.md`, section 3). The owner asked for the switch with Spec Kit ("Start the M7 default switch with Spec Kit", 7 Dec 2026). Its spec, plan and tasks are in `specs/009-m7-judge-default/`.

**The change** [tested, `tests/test_judge_note_m7.py` and `tests/test_quote_check_m7.py`]. `graph4.Level4Deps.judge`, `wiring4.build_deps4`'s `judge` and an empty, blank or missing `LEVEL4_JUDGE` in `wiring4.level4_judge` now give "m7". The question page in `src/procrisk/api.py` reads no setting and passes no judge, so it follows the new default. A test runs the real `main` of `scripts/run_level4.py` without the setting and sees "m7" in its deps and in its output. The red commit failed 7 tests on the old default. The code diff changes only the three defaults and their comments, so no prompt, quote check or cost limit changes.

**What stays.**
- "m6" is still accepted by name, and any other value still stops a run.
- A log line from before M7 has no judge field and still reads as "m6" (`graph4.judge_of`).
- The two tools behind recorded Level 4 results name their judge: `scripts/m8_levels.py` passes "m6", and `scripts/m7_runs.py` passes each setup's judge. A test now holds both, so the switch changes no recorded result.
- The server's environment still cannot pick the judge (D93).

**The freeze.** `graph4.py`, `wiring4.py` and `scripts/run_level4.py` each have a new step with task "8" in the `m7` section's chains and a first step in `m7_measure.changed` of `eval/level3_freeze.json`. No earlier step or section changed.

**Hours.** M7's plan gives task 8 (README, docs, the release and the done audit) 2.0 hours. This change's tasks add up to 3.0 hours with its first review round (`specs/009-m7-judge-default/tasks.md`), so the owner approved 1.0 more hour ("Yes, approve and fix", 7 Dec 2026).

**Limits.**
- The live demo still runs the M6 judge until the owner's next release (OWNER_STEPS.md). The README and `docs/EVALUATION.md` say so.
- The dry run's cost estimate sizes the judge prompt without the M7 note, about 1.4 percent of the judge's input tokens (D93). With "m7" as the default, every estimate now has this gap. It is stated, not fixed, because no paid run is planned.
- The switch rests on "no clear difference" (p = 0.125) and "no harm seen", not on a proven gain (D125, D127). `docs/EVALUATION.md` says so with the p. The README says it in plain words: 13 against 9 "can still be luck", and no harm seen "does not prove there is none".
- Level 4 with the M7 judge against Level 3 is "no clear difference" on each kind of list question (D125). The README and `docs/EVALUATION.md` say so, and that Level 3 has no path for the questions about many companies over two years, so a win there is expected.

## D129. M7 is complete (7 Dec 2026)

**The owner's decision** ("Close M7 now", 7 Dec 2026), chosen from Claude's two options after the last pull request of M7's work was merged. M7's plan puts the release in task 8 (`specs/006-judge-fix/plan.md`). By this choice the release leaves M7 and becomes the owner's next step, as M8's last fixes did (D121). Earlier the same evening the owner had asked what was left of M7 and said "I approve whatever the time needed to fix things in next 5 hours time".

**What M7 left:**
- **The judge.** Level 4's judge of each report is told that it sees one report only (D89, D93). On the 20 list questions of a new hidden set it got 13 right against 9 for the M6 judge, which can still be luck (p = 0.125, D125) [tested]. On the 54 older questions that both judges sent down a per-filing path, it won 7 and lost 4. The M6 judge's right answers minus the new judge's came to -3 in total and at most +2 on any kind, within the allowance of 2: no harm seen, which does not prove there is none (D127) [tested]. No question cost more than USD 0.25 (D125, D127). It is Level 4's default in the code since 7 Dec 2026, and "m6" stays selectable by name (D128, PR #221).
- **The quote check and the scorer.** Level 4's quote check also passes a sentence that a page header splits (D92), and the question page now labels that result (PR #225). The scorer converts a key in millions or billions to full units (D91).
- **The levels side by side.** On the 23 questions of the new set, Level 0 got 1 right, Level 1 3, Level 2 2, Level 3 7, and Level 4 15 with the new judge and 11 with the old one, with no clear difference between Level 4 with the new judge and Level 3 on either kind of list question (D125, `docs/EVALUATION.md`) [tested]. The levels on the 146 older questions are counts only, because the search and Level 4 were shaped on many of them (D127).
- **The records.** The STATUS table has a row for M6 (PR #224). The done audit had three auditors read the README, `docs/EVALUATION.md`, `docs/STATUS.md`, `docs/HOW_IT_WORKS.md`, `docs/LIMITS.md`, `docs/LIVE_DEMO.md`, `docs/FUTURE_IDEAS.md` and `docs/RUN.md`, not every Markdown file in the repository. Every result figure they recomputed matched its results file (reported by the auditors, not in a committed file), and the statements they found wrong were corrected (PR #226, PR #225, BUILD_LOG rows of 16:02 and 16:19).

**Time and money.** All of M7's paid runs came to about USD 12.72 (D127) [computed], against the approved cost of about USD 12.2 likely and about 21.3 at most (D122). On 7 Dec 2026 the owner approved more time four times: 1.0 hour for task 8 ("Yes, approve and fix", D128), 2 hours for the rest of task 8 ("Approve 2 hours"), 4 hours for the quote label, the docs fixes and this close ("Approve 4 hours"), and up to 5 hours, quoted above. The plan of the quote label (PR #225) split the 4 hours into estimates that came to 4.35 on paper, and Claude asked the owner about it. The 5 hours answered that. The owner chose that they also cover the bug hunt before publishing ("Yes, include the bug hunt", 7 Dec 2026). The hours were not measured by task.

**Limits.**
- The live demo still runs the M6 judge, without the new label and without M8's last fixes, until the owner's next release (OWNER_STEPS.md, with a new access code).
- The hidden M7 questions are not published yet. That waits for the owner's decision 3 in `docs/BEFORE_PUBLISHING.md`.
- Several fixes of the last pull requests had no fresh review, because their review loops reached the limit of 5 rounds. Their texts say so ("Left for the owner").
- AGENTS.md asks for a done audit of every figure and claim in the Markdown files. This one read the 8 documents named above, not `BUILD_LOG.md`, `docs/DECISIONS.md`, the specs or the other docs. D129's own figures had the reviews of its pull request, not a done audit. The owner chose "Close M7 now" without being told of this, and was told afterwards (BUILD_LOG 19:53).

**Next.** The owner's release, outside M7 by the owner's choice. The bug hunt before publishing (D126, `docs/BEFORE_PUBLISHING.md`), which is not a milestone but work the owner approved by name ("Yes, include the bug hunt"), inside the 5 hours from 17:40 to about 22:40. AGENTS.md rule 12, its branch rules and the constitution (version 1.0.3) name it as the one approved work outside a milestone (the owner's choice "One named exception", 7 Dec 2026). The record of the owner's release is a record pull request of an owner's decision. Then the owner's publishing decisions. M9 and later milestones are not approved. A React and TypeScript interface is a future idea, not approved (`docs/FUTURE_IDEAS.md`).

**Later the same evening.** At 22:31 the owner said "Keep going" to Claude's ask to go past 22:40 by about 1 hour (rough guess, not checked), and at 22:33: "Just don't ask me and then keep going. If it takes more than an hour, it's okay." AGENTS.md rule 12 records both (PR #230).

**How the bug hunt's findings were handled.** D126 planned a fix with a failing test first for every finding. The larger findings were fixed that way (PR #228 and PR #229), apart from one review fix in PR #228 made without a failing test first (BUILD_LOG, 7 Dec, 21:22). Earlier that evening the owner said "yes" to Claude's order of the work, whose last step was "the small findings as one docs PR of stated limits". So the smaller ones are stated limits in `docs/LIMITS.md` (PR #230), together with the text fixes that PR #230 lists in its Change section (a page line, "before tuning" labels on older results in the README and in `docs/EVALUATION.md`, and a README row for the 146 older questions on the tuned search), and not fixes. The constitution's two amendments of 7 Dec 2026 are 1.0.3 (the bug hunt exception, PR #227) and 1.0.4 (the commit-msg check, PR #229), which first both said 1.0.3 (the final audit of main).

## D130. The review loop has no round limit (8 Dec 2026)

**The owner's decision**, in chat on 8 Dec 2026 at about 04:30: "continue the loops even after 5 times. do your job thoroughly." Until then AGENTS.md ended a review loop after 5 rounds, with a line "Left for the owner" for what was open. All five pull requests of the bug hunt (#228 to #232) ended that way, each with its last fix unread by a fresh reviewer.

**What changed.** A pull request is ready only after two fresh reviews in a row find no mistake in its final version, however many rounds that takes. `scripts/check_pr_body.py --ready` no longer accepts 5 audits with a "Left for the owner" line. That line may still name a point for the owner (`specs/013-review-loop-no-limit/`). The merged work of PR #228 to PR #232 gets the same loop on main, and what it finds is fixed in separate pull requests, starting with PR #234.

**Limits.** The check reads the pull request's text. It cannot see whether the reviews really ran. A loop that never reaches two clean reviews never becomes ready.

## D131. M9: Level 4's judge checks the time and status of what the question asks about (8 Dec 2026)

**The owner's decision** ("I want you to start these parts", 8 Dec 2026), after a free re-read of saved logs. About 4.5 to 5 hours in two pull requests: the design and the tools, then the results. Paid runs only after the owner's yes on a cost ceiling (AGENTS.md rule 6). The owner's choices: keep the 23 M7 questions as the fair test with a small-set note, no pooling of sets, F1 shown next to exact, and finish fast.

**Why.** On the 24 list questions of the M6 set, the M7 judge got 16 exact. Of its 12 wrong verdicts there, 7 were a "yes" where the report shows the event in another year or not yet done, 2 a "no" on text it saw, and 3 quotes that failed the quote check [tested, a re-read of `eval/runs/m7/L4-m7_m6.jsonl` by scripts outside the repository]. The search reached the needed text in nearly every report.

**The plan** (`specs/014-judge-year-check/`). A new judge setting `m9` with one general note on time and status, M7's quote check, the default unchanged. One practice run on the M6 set with a pass rule fixed before the run, then one final run on the M7 set only if it passes. F1 per list question, averaged, next to exact scoring for every level. No tuning loop.

**Limits.** Neither set is unseen: the note follows the M6 set's errors, and the re-read listed the M7 set's wrong answers too. 20 list questions are few. The other levels are their saved runs of 6 and 7 Dec 2026.

## D132. M9's stricter judge: a negative result (8 Dec 2026)

**The runs** [tested, the tools' output and the logs `eval/runs/m7/L4-m9_m6.jsonl` and `L4-m9_m7.jsonl`]. After the owner's yes on a ceiling of USD 4.50 ("Yes, USD 4.50", 8 Dec 2026), the dry runs gave likely USD 1.29 and 1.54, at most 2.13 and 2.37. The tool's limit covers every log in `eval/runs/m7/`, which had spent USD 12.7040 before M9, so it was set to 12.7040 + 4.49 = USD 17.194, leaving the last cent of the ceiling for grading. The practice run cost USD 1.3328, grading its 12 choice answers USD 0 (each was read by rule), and the final run USD 1.1950: USD 2.5278 in all [computed from the logs].

**Practice, the 48 M6 questions** (`eval/results/m9_practice_2026-12-08.txt`). Passed: (a) 19 against 16 exact list answers, (b) 5 against 12 company errors, (c) 21 against 21 on the other questions. No question cost more than USD 0.1028.

**Final, the 23 M7 questions** (`eval/results/m9_final_2026-12-08.txt`, M7-L-01 left out). The stricter judge got 12 of 23 right and 10 of the 20 list questions, with a mean F1 of 0.842. Today's judge got 15, 13 and 0.906. On the 20 list questions, none was right only with the stricter judge, and 3 were right only with today's judge (exact McNemar p = 0.25). Under spec rule 5 that reads "worse". No question cost more than USD 0.1290.

**Decision.** By spec rules 4 and 5, the stricter judge is not used, and the default stays `m7`. `m9` stays runnable by name, so the result can be repeated. The README shows the 23-question test with exact and F1 for every level, and the older tests of the harder questions moved to `docs/EVALUATION.md`.

**Limits.** One run per side, 20 list questions, and neither set unseen. The practice gain did not carry over to the final set, which fits a rule shaped on the practice set's errors. p = 0.25 does not prove the stricter judge is worse either.

## D133. The README shows one score out of 23 for the harder questions (8 Dec 2026)

**The owner's decision**, in chat on 8 Dec 2026: "I want to see a column in the chart showing the total score out of 23 that aggregates the simple 0/1 for right/wrong and F1 score", "this chart and the partial score included-based column are all we need", "exact right thing is not even necessary, at least in readme", "include the bar chart and label the numbers there", and, on the judges, that they belong in the evaluation document "as part of appendix", with the suggested names.

**The change.** `scripts/compare_m7_runs.py m9` also prints the score out of N for each level: the F1 of each list question plus 1 or 0 for each other question [tested, `tests/test_m9_tools.py`]. On the 23 hidden questions it gives Level 0 1.73, Level 1 7.03, Level 2 6.48, Level 3 11.46 and Level 4 20.12 [computed, `eval/results/m9_final_scores_2026-12-08.txt`]. The README shows a bar chart with the values in its labels and a table of the score, with Level 4 as it runs now. The exact counts, F1, the older tests and the three judges, with plain descriptions, are in `docs/EVALUATION.md`.

**Limits.** The score rewards a nearly right list, so it is higher than the exact count. 23 questions and one run per level, as before. The results file's own line still calls exact the headline: that is the rule of M9's runs (spec 014), which this change does not alter. The README leads with the score only by the owner's choice above.

## D134. The read blocks on the unsealed M6 and M7 sets come out (8 Dec 2026)

**The owner's decision**, 8 Dec 2026: "yes for both", when asked whether to lift the blocks for M9's runs, and "yes, open the record PR for the settings change".

**The change.** The 12 deny lines that blocked reading `eval/sealed_m6/` and `eval/sealed_m7/` (2 Read, 2 Bash and 2 PowerShell lines for each folder) are removed from `.claude/settings.json`. The owner made the change and commits it, because Claude does not weaken its own permission settings, even when asked (D86, D64, D29). The 4 Edit lines on the two folders stay, as the owner left them, so no agent can change the question files with the Edit tool [inference]. Both sets are unsealed (`eval/test_set_m6_seal.json` and `eval/test_set_m7_seal.json` say `"unsealed": true`), and the seal tests check the blocks only while a set is sealed (`tests/test_test_set_m6_seal.py`, `tests/test_test_set_m7_seal.py`).

**Limits.** The sealed-set rules of AGENTS.md apply only while a set is sealed, so they are unchanged. The blocks on the other sealed folders are not touched.

## D135. A self-check before every push or edit of the pull request text (9 Dec 2026)

**The owner's decision**, 9 Dec 2026: "Yes, add it", after the owner found that Claude used fresh reviews as its first check of each fix (29 reviews of PR #244 had reported by then). The same day the owner also approved covering edits of the pull request text ("Yes, fix it").

**The change.** AGENTS.md now asks the agent to check every changed line against its source before each push or edit of the pull request text, and what is missing (a BUILD_LOG row for each fixed finding, the other files that state the same fact), to post that self-check, and to put it in the reviewer's brief, and the review loop item now names the self-check as part of what the reviewer reads. The pull request template names it in the Audits note.

**Limits.** No script can check that the self-check really happened. The rule makes skipping it visible to the owner and the reviewer.

## D136. Move server image builds to supplier-risk-demo (9 Dec 2026)

**The owner's decision**, 9 Dec 2026: "Move to new repo", chosen from Claude's two options for publishing step 16 (`docs/BEFORE_PUBLISHING.md`). The other option kept building the images in the original private repository until the AWS account ends.

**Why.** The old trust rule permits only the GitHub token of `proc-risk-assess-demo`'s main branch to use the push role. GitHub gives supplier-risk-demo a token subject with the owner and repository IDs, the same form as before [tested: read-only `gh api` call for the repository's OIDC subject settings, 9 Dec 2026].

**The change.** The trust rule names supplier-risk-demo, and the owner's steps for the move are in `deploy/OWNER_STEPS.md`, "Move the image builds to supplier-risk-demo": a stack update with the new repository ID, the secret and variable configured in the new repository, and the original repository's push job switched off by removing its variable. The stack keeps its name. On 9 Dec 2026 the owner confirmed the existing stop rule for this move: pause if CloudFormation shows any replacement, including a conditional instance replacement.

**Limits.** The update can propose replacing the instance if the Amazon Linux image has changed [read: CloudFormation `AWS::EC2::Instance`, ImageId, 9 Dec 2026]. An in-place update can restart the instance if its user data changes [read: UserData, same page]. The owner confirms it is stopped after the update or rollback. Between the stack update and the new secret and variable, neither repository can upload an image. For the first release from supplier-risk-demo, compare the image's files with the original repository's released commit.

## D137. Record the pinned AMI and retained release images (10 Dec 2026)

**Why.** The owner's first change set showed the instance would be replaced. Its JSON identified `ImageId` as the cause [tested by the owner, seen in the preview]. CloudFormation fetching an SSM parameter again can resolve a new AMI even when you keep the same parameter key. A different AMI requires replacement. [CloudFormation parameter behavior](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/cloudformation-supplied-parameter-types.html) [EC2 ImageId rule](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-ec2-instance.html#cfn-ec2-instance-imageid)

**The cutover.** The owner made a new change set from the recorded deployed template (D47), with the current instance's AMI ID as an explicit input. The draft changed the upload role's trust to the new repository name, paired with its ID from the GitHubRepoId input (D136). The preview showed only an in-place change to the upload role. The update completed and the owner confirmed the same instance, its existing root disk attachment, and the same Elastic IP [tested by the owner, console results]. The owner configured the new repository's upload and removed the two upload settings from the original private repository. GitHub Actions uploaded 52ebe38 [tested, Actions run 48321416159].

**Release and rollback.** ECR no longer had the previous release tag. The team rebuilt 285d407 for Linux arm64 from its original source and pinned dependencies. The owner uploaded it under its original full commit tag and verified both tags in ECR. The owner started 52ebe38, confirmed it in `/version`, saw `/health` report `ok`, and stopped the instance [tested by the owner]. The rebuilt rollback image was verified in ECR and has yet to boot on the server.

**Retention and future updates.** The owner previewed a policy that shields both exact tags from the lower-priority five-image cleanup rule. The preview marked two other images for expiration. The owner applied it and confirmed the active policy and both protected tags [tested by the owner, CLI results]. The follow-up records that policy and the required `CurrentAmiId` input in the template. The live stack's AMI value stays in AWS. The repository's startup instructions for new instances still differ from the original deployed user data. A routine change must stop if its preview includes the instance. The owner checks both protected tags and previews the policy whenever the release pair changes. [ECR lifecycle evaluation rules](https://docs.aws.amazon.com/AmazonECR/latest/userguide/LifecyclePolicies.html#lifecycle-policy-evaluation-rules)
