# supplier-risk-demo

> [!WARNING]
> **A demonstration of AI tool development only.** This demo shows how an AI tool that reads company filings is built. It is not an investment analysis and not a real service. Its content was written by AI models and can be wrong. It has had no outside professional review. It is not investment advice, not a credit rating and not a recommendation to buy, sell or hold any security. Do not use it for an investment, credit or procurement decision. Read the companies' own filings, and ask a qualified adviser.

**An AI tool that reads companies' SEC 10-K filings. Each quote it shows is checked against the filing, or marked "not checked" or "too short to check".**

It shows how a company's purchasing team could check a supplier's finances and risks. It reads the supplier's 10-K, its yearly report to the US market regulator. The code's own name, procrisk, is short for procurement risk assessment. It covers 20 large US companies. It is a project by its author, made to show how an AI tool is built and checked. It never recommends trades, and it has no regular users. Words like 10-K, XBRL and "retrieval level" are explained in the [Glossary](#glossary).

![A 16-second clip of the demo: a table that compares 20 companies, Chevron's page with one risk and its checked quote, and a question with its answer and the quote from the report.](docs/images/demo.gif)

*The demo in 16 seconds. It replays a saved real answer.*

## In one minute

- **Company pages.** One page for each of 20 companies. It shows five financial ratios and the main risks, with quotes and their quote-check results. It also shows the risks added or removed, found by comparing the risk headings with the year before.
- **The question tool.** It answers questions in five ways, called levels: no search, a search by meaning, hybrid search, and two kinds of agentic RAG, where an AI model picks a search path. Levels 1 to 4 use RAG (retrieval-augmented generation, see the [Glossary](#glossary)).
- **The main results.** With a search, the AI answered 29 to 34 of 35 hidden questions right. Without one, it answered 5. The search of Levels 2 to 4 was set on these questions. On 23 harder hidden questions, mostly "which companies" questions, Levels 3 and 4 scored 11.5 and 20.1 of 23, and Level 2 6.5, with part credit for nearly right lists. Older tests, some from before the search was tuned, are in docs/EVALUATION.md. [All findings in one table](docs/EVALUATION.md#the-findings-in-short).
- **How sure.** The test sets are small, with one run each. AI wrote the questions and the answer keys. Other AI agents checked the keys. The author checked 8 keys in each of two older sets (1 Dec and 3 Dec), 6 keys of the 7 Dec set, and none of the 5 Dec test.
- **What it costs.** About USD 7.75 to 8.15 a month with about 20 hours on and 100 questions (an estimate from the price list and early test runs). Most of it pays for the fixed IP address and the disk, even while the server is off. Questions at Levels 3 and 4 now cost more than the estimate assumed: 100 of them add about USD 1 a month at Level 3, and about USD 2 at Level 4. An answer about one report costs USD 0.003 to 0.005 at Levels 1 to 4. [More on cost](docs/LIVE_DEMO.md).

## Disclaimer

The warning at the top of this page applies to all of it. Also:
- The risk themes, the quotes, and the named suppliers and customers were written once by an AI model (DeepSeek V3.2). Scripts checked that each quote is in the filing. Another AI model (Claude) checked the themes and the supplier and customer roles. Then the author read every flagged theme and all themes of one company. They can still be wrong.
- Answers on the question page are written by an AI model (DeepSeek V3.2) when you ask. Only the quote check runs on them.
- The quote check proves a quote is in the filing. It does not prove that the quote supports the theme or the answer.
- The financial ratios are computed by this demo's code from the figures the companies reported for two fiscal years. They are not current.

Every page of the demo shows the same disclaimer at the top.

## For visitors: try the live demo

> [!IMPORTANT]
> **The live demo is switched off most of the time, so the link often does not load.**
>
> The live demo: **https://riskfilings-analysis-demo.yatabuild.com**
>
> It runs only when the author switches it on, from time to time. To see it running, open an issue in this repository titled "Demo request" and say which days are good for you, and your time zone. The author can reply in the issue with a time when it will be on. Issues are public, so do not post an email address or other personal data there.

The company pages are free to open. On the question page, you ask about one of the 20 companies (listed in [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md)), for example "How many employees did Apple have?", and pick a retrieval level. The page shows:
- the answer, taken from the company's own 10-K (at Level 0 from the AI model's memory)
- each quote, with its quote-check result
- the company and fiscal year of the report the AI names for each quote (not at Level 0)
- at Levels 3 and 4, the route the question took and that an AI model picked it, with a note when the model's choice was not used and the question took the Level 2 path
- what the question cost in model calls

Asking a question needs an access code. To ask the author for one, open an issue in this repository titled "Access code request", and say how you would like to be contacted. You can ask for both in one issue. Issues are public, so do not post an email address or other personal data there. Share only what you are happy to show publicly, such as a LinkedIn profile. The author never posts the code in an issue.

<!-- Note for the author: when the demo ends for good, replace the callout box and the paragraphs above with this text: "The live demo has ended. The results, the recorded answers and the code stay in this repository. docs/EVALUATION.md shows what it measured." -->

## Find your path

| I want to | Go to |
|---|---|
| see the company pages | the live demo (when it is on), or the clip above |
| ask a question | the live demo's question page, with an access code |
| read what was found, and how it was measured | [docs/EVALUATION.md](docs/EVALUATION.md). It starts with all findings in one table. |
| see how it is built, or run it | [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md), the tech stack below, [docs/RUN.md](docs/RUN.md) |

## The five retrieval levels

The question tool answers from 40 long reports (the 10-K filings). It can answer in five ways, called levels.

| Level | In plain words | Why it was added |
|---|---|---|
| 0 | The tool answers from the AI model's memory, without opening any report. It answered 5 of 35 hidden questions right, against 29 to 34 with a search (Levels 1 to 4). Mostly it refuses to answer, and sometimes it gives a wrong answer. An earlier test on 50 questions does not count, because its instructions contradicted each other. | As a starting point without the reports. |
| 1 | The tool finds the few passages closest in meaning to the question. The AI model then answers from them. | The simplest way to answer from the reports themselves. |
| 2 | The same, but it also looks for passages with the keywords of the question. If the question names a company or a fiscal year, it looks only there. This is called hybrid search. The keyword part leaves out common English words, words common in 10-K filings such as "fiscal" and "company", and endings of company names such as "inc". So the topic words count for more. Claude chose these words. In two tests, an earlier, longer version of this list found the right passage as often as Postgres's standard word list alone, or more often. The current list found about the same as that version (details in `docs/LIMITS.md`). | Planned from the start: searching by meaning alone can miss specific names and terms. |
| 3 | First, an AI model reads the question to decide what kind of question it is. It picks one of three paths: many companies, one company over two years, or the Level 2 way. Code checks every company and year it names against the filings. On the first two paths, the tool searches each report on its own, an AI model judges the passages found in each one, and code puts the answer together. There is no path for many companies across two years. Such a question goes the Level 2 way. But if the model picks the many-companies path and names at most one year the reports hold, it searches one year of each company. | Level 2 failed on "which companies" and two-year questions. It brings back only the top few passages, so it saw only a few companies, or only one of the two years. At first, fixed rules picked the path. They matched only a few wordings, so an AI model replaced them. |
| 4 | Like Level 3, but the AI model also chooses words to look for in each report. It adds a path for questions about many companies over two years. Since 7 Dec 2026, the AI model that judges each report is told that it sees one report only. So it judges only whether that report mentions the topic, and code checks the years and companies. It reaches the live demo at its next update. | Level 3 often missed a mention that a report holds. On 48 hidden questions of four kinds, before the search was tuned, Level 4 got 28 right and Level 3 got 25, a difference that can be luck. The judge was changed because it often refused a report for a condition about another year or another company. On 20 new hidden questions about many companies, Level 4 then got 13 right against 9 before, which can still be luck. On the 54 older questions where both versions judged each report, it won 7 and lost 4. So no harm was seen, which does not prove there is none. |

Levels 0 to 2 were planned from the start. Level 3 was added only after Level 2 failed on two kinds of question in a measured test. Levels 0 to 3 answered the same 50 test questions, and the results for these 50 questions below show how many each level got right.

## Results

Every test here used hidden questions, with one run each. [All results and limits](docs/EVALUATION.md).

**Questions about one report (5 Dec 2026).** All five levels answered the same 40 questions, each about one company and one of its reports. The right answers count the 35 that could be marked for every level. The cost and the time count all 40. The amount of text that Levels 2 to 4 send was chosen on these questions, so their rows are not a fresh test of it. All five levels are on the live demo since 5 Dec 2026. The row with 8 passages is the search before that day.

| Level | Right answers | Cost of one answer | Typical time |
|---|---|---|---|
| 0 | 5 of 35 | USD 0.0003 | 1.6 seconds |
| 1 | 29 of 35 | USD 0.0026 | 3.6 seconds |
| 2, with 8 passages | 31 of 35 | USD 0.0027 | not measured |
| 2 | 33 of 35 | USD 0.0041 | 3.8 seconds |
| 3 | 33 of 35 | USD 0.0047 | 4.7 seconds |
| 4 | 34 of 35 | USD 0.0050 | 5.2 seconds |

Without a search, the AI got only 5 right. Its time comes from a later run. There is no clear difference between Levels 1 to 4 here. Levels 3 and 4 cost a little more than Level 2, and take about a second longer. They were built for other questions, below. [This test in full](docs/EVALUATION.md#all-five-levels-on-the-same-questions-5-dec-2026).

**Harder questions.** Levels 3 and 4 were built for questions over many reports, such as "which companies mention a term?" and questions about two years. On 6 and 7 Dec 2026, every level answered the same 23 hidden questions, with the same answer keys, scoring and AI model. 20 ask for a list of companies, and 3 for a number. The score gives part credit for a list that is nearly right (from 0 to 1 for each list, by F1) and 1 or 0 for each number, so the most is 23. The levels are explained in the table above.

```mermaid
---
config:
  xyChart:
    showDataLabel: true
---
xychart-beta
  title "Score out of 23 on 23 hidden questions"
  x-axis ["Level 0", "Level 1", "Level 2", "Level 3", "Level 4"]
  y-axis "Score" 0 --> 23
  bar [1.73, 7.03, 6.48, 11.46, 20.12]
```

| Level | Score out of 23 |
|---|---|
| Level 0 (no search) | 1.7 |
| Level 1 | 7.0 |
| Level 2 (hybrid search: meaning and keywords) | 6.5 |
| Level 3 | 11.5 |
| Level 4 | 20.1 |

23 questions are few, and each level answered once. Level 4 did far better than Levels 0 to 2. Against Level 3, the gap can still be luck: by the statistical rule set before the test, it was not clear on either kind of list, companies that mention a topic, or companies that mention it over two years. The score is higher than a count of exactly right answers, because it gives part credit. Exact counts: [this test in full](docs/EVALUATION.md#a-stricter-judge-8-dec-2026). Older tests, some from before the search was tuned: [older tests](docs/EVALUATION.md#older-tests-of-the-harder-questions). The judges tried for Level 4: [appendix](docs/EVALUATION.md#appendix-the-judges-of-level-4).

**Company pages.** 848 of 948 quotes were found in the filings. The 96 risk-theme quotes that were not found are shown, but never counted as checked. Claude judged 295 of 303 risk themes fair. Only the 23 of 69 named suppliers and customers whose role Claude confirmed are shown. [The checks](docs/EVALUATION.md#the-company-profiles).

**What more companies would cost.** A question about one report (Level 2) stays at about USD 0.004 at any size, because the tool looks only at that company. A "which companies" question (Level 3) searches every company's report one by one, so it grows to about USD 1.70 for 500 companies. These figures are calculated, not tested. [The full table](docs/EVALUATION.md#what-more-companies-would-cost).

## How it works

```mermaid
flowchart LR
  A["SEC EDGAR<br/>40 filings, 20 companies"] --> B["Split into sections<br/>and chunks"]
  B --> C[("Postgres + pgvector<br/>text, vectors, figures")]
  C --> D["Financial ratios<br/>code only"]
  C --> E["Risk themes<br/>DeepSeek V3.2, once"]
  C --> F["Questions<br/>Levels 0 to 4"]
  C --> K["Risk changes<br/>code only"] --> I
  E --> G{"Quote check<br/>+ Claude check"}
  F --> H{"Quote check"}
  D --> I["Company pages<br/>free, no model call"]
  G --> I
  H --> J["Question page<br/>access code"]
```

Ratios come from code, not from a model. Text that a model writes is shown with its quote-check result. At Level 0 the model has no report to quote, so its answers usually have no quote. Details: [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md).

**How the search was chosen.** The search picks the passages of a report that the AI reads before it answers. Three versions were tested on 40 hidden questions about one company:

| | Standard search, 8 passages (until 5 Dec 2026) | Standard search, more passages (live now) | Multi-size search, more passages |
|---|---|---|---|
| Needed text found, of 40 hidden questions | 37 | 39 | 40 |
| Facts and numbers answered right, of 27 | 24 | 26 | 27 |
| Explanations answered right, of 11 | 9 | 9 | 9 |
| Cost of one answer | USD 0.0027 | USD 0.0041 | USD 0.0043 |
| Time to search | about 0.02 seconds | about 0.02 seconds | about 0.5 seconds |
| Size of the database | about 220 MB | about 220 MB | about 510 MB |

The standard search looks for passages by meaning and by keywords. The multi-size search does the same, but it also cuts each report into smaller passages, so it searches the same text in three sizes. Its time and size come from an early version that nobody has sped up, so they are rough.

- **Why the one in the middle?** It misses less text than the earlier search and needs no new parts. An answer costs about half more. The answers themselves show no clear difference, because 40 questions are few. It is used only for questions about exactly one company, on the live demo since 5 Dec 2026.
- **What is still open.** This test cannot show whether the multi-size search is better: only one was left to find. On 88 older questions it found the text for 79, against 72 for the chosen search. [A larger test](docs/FUTURE_IDEAS.md#a-larger-test-of-the-search) with about 100 to about 300 new questions could show whether it is worth building.

**Why there is no re-ranking.** With re-ranking, a second AI model puts the most useful passages first. It was tested with the multi-size search and left out. It does sort the passages better. But one re-ranking call costs about as much as giving the answer model two thirds more text, and that extra text did about as well: the needed text was found for 126 of the 131 questions used for tuning, against 125 with re-ranking. With the extra text, the AI answered 121 of 122 of these questions right, against 118 without it. A difference this small can be luck. [The numbers, the limits and when to test it again](docs/HOW_IT_WORKS.md#why-the-search-has-no-re-ranking).

**Why not an agent swarm?** A swarm of AI agents could read whole reports instead of searching them. Both were tested on the same 20 questions about one company, with the same AI model:

| | Right answers, of 20 | Also counting a right number the scoring script missed | Cost per question |
|---|---|---|---|
| Standard search, 8 passages (until 5 Dec 2026) | 14 | 17 | USD 0.003 |
| Multi-size search, more passages | 16 | 19 | USD 0.005 |
| Agent swarm | 18 | 18 | USD 0.080 |

The differences in right answers can be luck. The difference in cost is large. For "which companies" questions, a swarm would cost about 22 times as much as Level 3 (calculated, not run, so nobody knows how well it would answer). [How it was tested](specs/007-search-tuning/swarm.md).

## Tech stack

| Part | What it uses |
|---|---|
| Language | Python 3.13 |
| Data | SEC EDGAR filings and XBRL figures (the `companyfacts` API), public data only |
| Storage and search | PostgreSQL 18 with pgvector and full-text search, in Docker Compose |
| Models | Amazon Bedrock: DeepSeek V3.2 (answers and risk themes) and Titan Text Embeddings V2 in Sydney, Nova 2 Lite (a second model, for comparison) on a global profile, and gpt-oss-120b and Qwen3 235B in Sydney (two AI graders that marked the explanations in the 4 Dec and 5 Dec tests: a mark counts only when both agree) |
| Levels 3 and 4 steps | LangGraph (an AI model (DeepSeek V3.2) picks a path and code checks it, then a search and a model judgement for each filing, with a second search after a "no" or "unclear" while spare calls are left, and code builds the answer). Level 4 also has the model choose words to look for in each filing, and its second search runs only when the model chose some. This is the project's agentic RAG |
| Coding and checking | Claude (Anthropic), through Claude Code: it wrote the code and, as separate checker agents, read the risk themes, the supplier and customer roles and the ratio inputs. Not run on Amazon Bedrock |
| API and pages | FastAPI. Static HTML, CSS and JavaScript with inline SVG charts and a strict Content-Security-Policy |
| Hosting | AWS: one EC2 t4g.small (arm64), Caddy for HTTPS, one CloudFormation template, ECR, Parameter Store, Route 53, Budgets |
| Checks | pytest, GitHub Actions (tests, pip-audit, secret scan, arm64 image build, pull request text and commits), pre-commit, commit-msg and pre-push hooks |
| Process | a written spec or plan before each stage after the first (most made with GitHub Spec Kit), a failing test before each change of behaviour (one exception, logged in `docs/BUILD_LOG_ROWS.md`), a fresh review of every pull request (in a loop since 4 Dec 2026), decisions in `docs/DECISIONS.md` |

## Data and updates

The data was pulled from the SEC by scripts that were run by hand:
- the filings and their figures, through the SEC's data API (`data.sec.gov`) and its EDGAR archive, on 24 and 25 Nov 2026
- the company sector codes, on 30 Nov 2026

The company pages were made on 29 Nov 2026 and checked on 29 and 30 Nov 2026.

**Nothing updates by itself.** No job checks the SEC for new filings. Adding a newer filing means running every step again by hand, including two paid AI steps. The full list of steps is in [docs/LIMITS.md](docs/LIMITS.md).

The 40 filings are fixed on purpose. The test sets and their answer keys are built on them, so a fixed set keeps every measurement comparable. No paid embedding or profile run, and no server running on a schedule, adds to the bill. Most of the ingest is scripts, with tests for the library code they use, run by hand. Some steps are checks by Claude and by the author. A real business system would check for new filings on a schedule, run the same steps on its own (with cost limits and the same checks), and alert the people who need it. That is a possible next step. Automatic ingest on AWS is recorded as a future milestone idea in [docs/FUTURE_IDEAS.md](docs/FUTURE_IDEAS.md). It is not built.

## Limits

- One laptop or one small server, with 40 filings: the last two 10-Ks of each of 20 companies. The largest test used 48 filings, of 24 companies.
- The test questions and their answers (the keys) were written by AI. Separate agents checked all 48 keys of the natural-wording set and found none wrong, and the author checked 8 of the 48 keys. The author also checked 8 keys of the 3 Dec set and 6 keys of the 7 Dec set. Agents corrected 8 of the 52 keys of the 5 Dec set about one company, and no person checked those. Each result comes from one run. AI-written text can be wrong, even after the checks. An AI model picks Level 3's path. On the hidden questions in natural wording, it picked the right path for 43 of 48, and Level 3 answered 27 of 48 correctly, before the search was tuned. Most wrong answers missed a mention that the filing holds. Level 3 has no path for many companies across two years. In the 3 Dec test, 8 of 12 such questions went down the many-companies path for one year, and 4 the Level 2 way. The old fixed rules stay in the code as the measured baseline. They match only a few wordings: "Which companies mention tariffs?" reached the per-filing search, but "Which firms mention tariffs?" went the Level 2 way.
- Risk changes: JPMorgan Chase (JPM) is not compared, because it rewrote most of its risk headings (19 of 20 companies compared).
- The live demo is off most of the time, with no monitoring other than the Budget alerts and no backup other than a kept copy of its database.
- Three security reviews cover the question tool ([docs/security/review-1.md](docs/security/review-1.md), 26 Nov 2026), the AWS setup ([docs/security/review-2.md](docs/security/review-2.md), 27 Nov 2026) and the company pages ([docs/security/review-3.md](docs/security/review-3.md), 30 Nov 2026). Each was done by one fresh AI reviewer.

The full list: [docs/LIMITS.md](docs/LIMITS.md).

## Status

- Done: the question tool with five retrieval levels, the live demo on AWS, the company pages (live since 30 Nov 2026), the AI model that picks Level 3's path (measured on 48 hidden questions, live since 2 Dec 2026), and the tuning of the basic search, with all five levels measured on the same hidden questions (its chosen search live since 5 Dec 2026, its last fixes not live yet). Also done: a fix of Level 4's main mistake, its judge of each report, measured on new hidden questions (not live yet).
- Open: one test of the demo's first page with a new reader. The fixes not live yet reach the live demo at its next update. Every part and its state: [docs/STATUS.md](docs/STATUS.md).
- Next idea, beyond this demo: an automatic check that refuses any code change without its written spec and a check of the code against it, so spec-driven work is enforced, not only asked for.

## Run the tests (Windows PowerShell)

```powershell
copy .env.example .env      # then fill in your own values
docker compose up -d db
python -m venv .venv
.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.lock
.venv\Scripts\python.exe -m pip install --require-hashes -r requirements-dev.lock
.venv\Scripts\python.exe -m pytest -q
```

The tests need Docker for the database tests (they skip without it), but not AWS: model calls are replaced by fakes. Running the pipeline or the API needs an AWS profile with Bedrock access: see [docs/RUN.md](docs/RUN.md).

## Repository layout

```text
src/procrisk/      library and API; static/ holds the story page, the overview, the company page and the question page, and the profiles.json they read
scripts/           one script per pipeline step
tests/             tests for every module
eval/              question sets and results
deploy/            the CloudFormation template, Caddy, boot scripts and the author's AWS steps
docs/              decisions, checks, status, evaluation and the other details
specs/             the written spec or plan of each stage after the first (most made with GitHub Spec Kit)
```

## Glossary

- **SEC**: the US government body that oversees stock markets. Listed companies must file reports with it.
- **EDGAR**: the SEC's free public archive of company filings.
- **10-K**: the yearly report a US-listed company files with the SEC.
- **Item 1A (the risk section)**: the part of a 10-K where the company lists what could hurt its business.
- **XBRL**: the machine-readable version of the numbers in a filing.
- **Fiscal year**: a company's accounting year. It may end in a month other than December.
- **Chunk and vector**: each filing is cut into pieces of about 2,000 characters (chunks). Each chunk gets a list of numbers (a vector) that lets the tool search by meaning.
- **RAG (retrieval-augmented generation)**: the tool first finds passages in the filings (retrieval). Then a model writes the answer from those passages (generation). Levels 1 to 4 use it. **Agentic RAG** is RAG where an AI model decides part of the process. Here, at Level 3, an AI model picks the search path for each question, and code checks its choice. It does not plan several searches or decide when it has read enough. Those steps are fixed in code. For "which companies" and two-year questions, a model judges the passages of each filing, and code builds the final answer from those judgements. **Hybrid search** is what Level 2 uses. Hybrid RAG is another name for it. It runs two searches: one by meaning (with vectors) and one by keywords. A simple formula (reciprocal rank fusion) merges the two ranked lists into one. Meaning search finds passages that use other words. Keyword search finds exact terms.
- **Risk theme**: a short summary, written by an AI model, of a group of related risks in the risk section.
- **Quote check**: a script that confirms a quote appears in the filing, word for word or after typographic clean-up. Weaker matches also pass, and the question page marks them as weaker. It does not confirm that the quote supports the claim.
- **Retrieval level**: how the question tool finds text before it answers. Level 0: no search. Level 1: search by meaning. Level 2: hybrid search, that is, search by meaning and by keywords, with company and year filters. Level 3: an AI model picks a path from the question (agentic RAG). For "which companies" and two-year questions, it searches each filing and a model judges each one. Other questions take the Level 2 path. A question about many companies across two years goes the Level 2 way, or searches one year of each company. Level 4: like Level 3, and the AI model also chooses words to look for in each report.
- **Test set**: 50 questions with known answers, written by a separate AI session before any Level 3 prompt existed and kept hidden while Level 3 was built. The hidden set of 48 questions in natural wording was made the same way, before the AI model's instructions existed.

## License

The code and the project's own text are under the MIT License: see [LICENSE](LICENSE). The quotes in the data come from the companies' public SEC filings and are not covered by this license.

## Read more

| Page | What it holds |
|---|---|
| [docs/STATUS.md](docs/STATUS.md) | every part and its state |
| [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | the pipeline, the quote check, the data and the models |
| [docs/EVALUATION.md](docs/EVALUATION.md) | how the questions were made, and every result |
| [docs/LIVE_DEMO.md](docs/LIVE_DEMO.md) | the AWS setup, the cost and the first three times the server ran |
| [docs/RUN.md](docs/RUN.md) | how to run it yourself |
| [docs/LIMITS.md](docs/LIMITS.md) | the full list of limits |
| [docs/DECISIONS.md](docs/DECISIONS.md) | every decision, with its sources |
| [docs/checks/](docs/checks/) | the checks of the ratios, risk headings, risk themes and named suppliers and customers |
| [docs/BUILD_HISTORY.md](docs/BUILD_HISTORY.md) | every merged pull request, one short entry each, by milestone |
| [BUILD_LOG.md](BUILD_LOG.md) | what went wrong in each milestone, how it was caught and what changed, and the overruled suggestions |

**About this repository's history.** This project was built in a private working repository. Its build records contained configuration details that should not be public, so the original commits and pull requests are not published here. The build history is published instead as a summarised log, written from those records: [docs/BUILD_HISTORY.md](docs/BUILD_HISTORY.md) for what was built, and [BUILD_LOG.md](BUILD_LOG.md) for what went wrong, how it was caught and what changed.
