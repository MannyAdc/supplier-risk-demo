# Plan: tune the basic search first (M8)

Status: approved as M8 on 3 Dec 2026 ("Approve the plan", D97). The owner asked for the plan the same day ("we'll definitely pause M7 and plan the search tuning first"). M7 was paused, and its hidden set stayed sealed until the owner's checks of 6 Dec 2026 and the unseal (D124). M8 was completed on 6 Dec 2026 ("Yes, close M8", D121).

The owner's conditions (3 Dec 2026):
- Every model runs on AWS. No model runs on the owner's computer, because the finished demo must work without it.
- The search must work for financial reports in general. It must not be narrowed down to the test questions.
- Every level takes the same exams.

## The problem

Levels 3 and 4 were built on a search that was never tuned (an AI mistake, BUILD_LOG, 3 Dec 2026, 15:06).

- For questions about one company in natural wording, the top 8 passages hold all the key passages for 13 of 27 questions [tested, M5 and M6 sets]. For the old template questions it is 115 of 122 [audit].
- When the key passages were in the top 8, 17 of 18 answers were right. When they were not, 15 of 21 were wrong [tested, three saved runs. Two of them share 12 questions].
- A fresh audit of the whole project found more untested steps. They are in the steps below. Its figures are run again before they decide anything.

## How the search stays general

No AI model is trained here. The tuning picks a few settings, such as the chunk size, and nothing about a company, topic or question goes into them.

1. **General methods replace special rules.** The keyword search has an ignore list written around the old test questions. A standard method (BM25) replaces it, and DeepSeek can write the search words for any question. (Not kept: the final test kept today's search with the list, and the search words were dropped, D103 and D110. Of two later tests, the first found no clear harm from Postgres's own stop words (D117), and the second found clear harm in the searches of each report (D118), so the list stays. 11 of its words, most of them from the old question wording, were then taken out, D119.)
2. **Mixed questions.** Single facts, numbers, and questions that need understanding, such as why something changed or what the main risks are.
3. **Proof on companies not used for tuning.** See the next section.

## The questions

A separate session writes the new questions, as for M7. About a third need an explanation.

1. **Tuning:** 14 companies. About 20 new questions, the natural M5 and M6 questions about those 14, and the old draft questions about them. All choices, also the prompt and model tests of step 4, use only the tuning questions.
2. **Confirming:** 40 hidden questions on the other 6 companies: AMD, CAT, COST, GOOGL, INTC, XOM. They were drawn from the 20 tickers with seed 20261203, so nobody picked them.
3. **New companies:** about 12 hidden questions on 4 companies the project has never used: DIS, BMY, AXP and LRCX, drawn by seed 20261203 (D98). Their filings are put beside the existing 40 in a test database, because a small database makes search easier. A good result means "worked on 4 new companies", not "works for every report".

The hidden questions are locked like M7's set: the folder `eval/sealed_m8/`, a seal record with the file's SHA-256, a seal test, a reading ban in AGENTS.md, the folder blocks with the owner's own yes, and a check of all keys by agents (`key-check.md`, changed on 4 Dec 2026 from the owner's check of some keys). They are used once, after the settings are fixed.

## What is compared

**The measure.** The share of questions found. A question counts as found only when a passage for every one of its facts reaches the answer model. A question about one fact or number needs one passage, an explanation needs one for each of its 2 to 4 facts. Any passage with the fact counts, also one in the company's other filing.

**The same amount of text.** The new search sends no more text than the old search sends for the same question (about 14,300 characters on average [tested, three saved runs]). So no version wins by sending more text, and the old search is not cut. A larger amount is tested apart and reported with its cost.

| Setting | Values to try | Cost |
|---|---|---|
| Keyword search | now, BM25 | free |
| Joining the two searches | weights, candidates | free |
| Year filter | now, also years written without "fiscal" | free |
| Search words | the question itself, or words DeepSeek writes | a short DeepSeek call per question |
| Chunk size and overlap | about 500, 1,000, 2,000 characters, one paragraph or section at a time (AWS's advice for Titan V2 [read, 3 Dec 2026]), and small chunks that bring their surrounding text | about USD 0.11 for each new size |
| Text added before embedding | with and without the company line | about USD 0.11 |
| Re-ranking | none, DeepSeek, gpt-oss-120b, Qwen3 235B | about USD 0.0065 a question for 25 passages with DeepSeek, less with the others |

With many settings and few questions, some will win by luck. So the old value stays unless a new one wins at least 3 more tuning questions.

- **Embedding stays Titan V2.** DeepSeek V3.2 does not make embeddings [read, AWS model card, 3 Dec 2026]. The other text embedding models listed for Sydney or its global profile are Cohere's, billed through AWS Marketplace [read, model cards, 3 Dec 2026], which the Free plan may not allow.
- **Cheaper text models are compared too.** gpt-oss-120b and Qwen3 235B answered on the Free plan (D1, 24 Nov 2026). In Sydney their input tokens cost USD 0.15 and 0.23 per million, against 0.64 for DeepSeek [read, public price list, 3 Dec 2026]. The live server may call one answer model and one embedding model, so a second text model there needs a stack update by the owner.
- **Re-ranking starts with DeepSeek.** (Changed on 4 Dec 2026: it started with gpt-oss-120b, because a full run with DeepSeek costs more than the approved amount. See `rerank.md`.) AWS lists no re-ranking model for Sydney [read, 3 Dec 2026]. Tokyo has Amazon Rerank 1.0. The public price list shows USD 1 per 1,000 search units there [read, 3 Dec 2026. That this line is Amazon Rerank is an inference]. It would need new permissions on the account and the server, so it is a second choice.

## How answers are scored

- Facts, numbers and lists: `scripts/score_answers.py`, as for every set.
- Explanations: an AI grader marks which of the key facts the answer states. It does not know which version or level wrote the answer. It is used only if it passes a test on answers with known marks (changed on 4 Dec 2026, "Yes, replace my marking with that test", `grader.md`). Otherwise those questions are reported but decide nothing.

## Every level takes the same exams

The owner's decision of 3 Dec 2026 ("Yes, every level takes the same exams"). The first version of this plan and of M7's rules did not do this, an AI mistake (BUILD_LOG, 3 Dec 2026).

- Levels 0 to 4 all answer every question set that is reported: the new hidden questions of this plan, the 146 old questions and M7's 24 hidden questions.
- The same question IDs, answer keys, scorer, answer model and model settings for every level. Levels 2 to 4 use the tuned search. Level 1 keeps its 8 passages, so the table also shows Level 2 with 8 passages (`levels.md`).
- One table per question set, by question kind, with no overall winner. Beside each level stand its cost, its time and the number of model calls for a question, and what it adds to the system. The choice of a level is not only about the score (owner, 4 Dec 2026: "it's also about a cost and the architecture, like lead time"). On one-company fact questions, Levels 2 to 4 use the same path, so they cannot be ranked there. M7's set is mostly list questions, which suit Level 4.
- The 146 old questions are labelled "practice questions", because Level 4 and the search were shaped on many of them.
- **M8's new hidden questions** get all five levels, and their tables, in step 5 (`levels.md`, `scripts/m8_levels.py`). Level 4 runs with the M6 judge, today's default.
- **The 146 old questions** get all five levels in M7, in the same days and with the same code (changed on 5 Dec 2026 with the owner's yes, D111). The tables for the old questions are printed in M7, when all five levels have run. Their table shows Level 4 with the M6 judge (changed on 5 Dec 2026, D113).
- `scripts/compare_levels.py` will be built in M7, for the older questions and M7's. Like `scripts/m8_levels.py`, it must refuse to print a table if a level or a question is missing, or if the model, the search settings or the scorer differ.
- Results from before the tuning stay in the repository as history, labelled "before tuning". They decide nothing.

## When it passes

**These rules were replaced on 4 Dec 2026** ("Approve the rules"), before any hidden question was opened. The new ones are in `confirm.md`, step 2.

On the 40 confirming questions, old search against new search, at Level 2:

1. **The new settings become the default** if they win at least 4 more questions than they lose on the measure above, and lose at most 1 more answer than they win. Luck alone meets the first part 1 to 19 percent of the time, if 5 to 40 percent of the questions differ between old and new [computed].
2. **"Better" needs more than luck.** The README may say "better" only with an exact McNemar p below 0.05, for example 6 wins and 0 losses. Anything less is reported as "no clear difference". With 40 questions, a gain of 35 points would almost surely show, and a gain of 10 points would show only about 1 time in 5 [computed, if no question is lost].
3. If rule 1 fails, the old settings stay and the result is reported as negative.

The new-company result is reported next to it and decides nothing.

## Steps

| Step | Work | Hours |
|---|---|---|
| 1 | Write, check and lock the new questions (separate session) | 6.5 |
| 2 | A tuning script and `compare_levels.py` (moved to M7, D111) with tests, and a baseline with no AI judge (word match). The baseline was skipped (D120) | 3.5 |
| 3 | The free comparisons, then chunk sizes, search words and re-ranking | 4 |
| 4 | The explanation grader, and small paid tests on the tuning questions: give the answer model the right passage (how good can the answers get?), reasoning on and off, the cheaper models, 2 or 3 prompts, and the same run three times to measure noise. The tests of other models, prompts and reasoning were skipped on 4 Dec 2026 (the owner: "we can skip it. Given the score that you have, like 117 out of 118"). The right-passage test and the three runs were skipped too (D120) | 3.5 |
| 5 | Fix the settings, then confirm once on the hidden questions and the new companies | 2 |
| 6 | Put the settings in the product, with freeze records and docs | 3 |
| 7 | Levels 0 to 3 on the old questions: moved to M7 (D111) | 2 |
| 8 | M7's new pass rules (done with this plan) | 1 |
| | **Total** | **about 25.5**, of which 2 moved to M7 |

Paid runs: about USD 8.5, at most about 14 [inference, from the audit's estimates, saved logs and the public price list]: the tuning (4.5, at most 7), Levels 0 to 3 on the old questions (3, at most 6, moved to M7, D111), and the larger hidden set at all five levels with its grader (about 1). Each one needs the owner's yes on its dry-run cost. The AWS account stays on the Free plan, and no AWS resource is created.

## After it

M7 continues on the tuned search. Both sides of its comparison (the M6 and the M7 judge) then use the same search, so it still measures the judge only. The audit's points about the judge (a labelled test set for its prompt, and measured noise) are settled in M7 before its hidden set is opened.

## Not in this plan

Questions that compare figures across several companies have no working path at any level [audit]. They need a new feature, not tuning, so they stay a known limit for now.

## The owner's decisions

- "Approve the plan" (3 Dec 2026): about 17.5 hours and about USD 4.5, at most about 7.
- "Yes, every level takes the same exams" (3 Dec 2026): about USD 3 more, at most about 6.
- "Fix all 7" (3 Dec 2026), after a fresh check of the test design: about 8 more hours and about USD 1 more.
- The runs of Levels 0 to 3 on the 146 older questions moved to M7 (5 Dec 2026, D111), with about 2 hours and about USD 3, at most 6.
- "Yes, fix all" (5 Dec 2026), after the whole-project check: about 10 more hours and under USD 1, on Claude's rough guess, not checked (AGENTS.md rule 12).
