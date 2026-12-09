# Future ideas

Ideas the owner chose to keep for later. None of them is approved. Each needs its own milestone approval, a cost estimate the owner says yes to, and a measurement that shows it helps (constitution, Principle II).

## A research loop for Level 3

**Recorded:** 1 Dec 2026. The owner chose "Router only" for M5 and asked to keep this as a future enhancement idea. It is not approved.

**What exists today.** When Level 3 judges a filing "no" or "unclear", it searches that filing once more and judges again (`src/procrisk/agent/nodes.py`, `research_filing`, and `src/procrisk/agent/graph.py`). The new search words come from code, not from the AI model, and there is only one extra round. It stays inside the call caps per question.

**The idea.** The AI model reads what the first search found and writes its own new search words. It then decides whether to search that filing again, up to a fixed number of rounds. This is the fuller kind of agentic RAG: the model looks at the evidence and decides how to search next. M5's AI router decides only the first step.

**Why it could help.** Some misses on the per-filing path come from searches that did not find the right passage. On the test set, Level 3 answered "neither" for the Johnson & Johnson talc question on the two-year path, against the key "both". The judge said "no" for both filings, each after the one code-made re-search, although the talc passage is in Item 1A of both filings (`docs/DECISIONS.md` D32; the cause is [inference] there). A model that sees what the search missed may find better words than fixed code.

**Estimate [inference].**
- About 4 to 6 hours on top of the AI router, including tests, a new freeze record and the measurement.
- About USD 0.002 per extra call that writes search words, because it reads the passages found, like a judge call (USD 0.3236 for the 160 type D calls on the test set, `docs/DECISIONS.md` D32). So up to about USD 0.04 more on a "which companies" question that re-searches 20 filings. The USD 0.25 cap per question still applies.
- About USD 0.5 to 1 more for the paid test runs, each with the owner's yes.
- No new AWS resource and no extra console time beyond the usual release.

**How it would be measured.** Run Level 3 on the same hidden test set with the loop switched on and off, and compare correct answers, cost and time per question. Keep the loop only if it improves the answers, and report the result either way.

## Automatic ingest on AWS

**Recorded:** 3 Dec 2026, at the owner's request. It is not approved.

**What exists today.** Answering questions runs on AWS without the owner's laptop: one server runs the database and the API, and Bedrock runs the models (`deploy/compose.aws.yml`). Taking in new filings does not. The steps in `docs/LIMITS.md` ("Data freshness") run on the laptop, and the database reaches the server as a dump uploaded by hand (`deploy/restore_db.sh` loads it only into an empty database). Most steps are scripts, with tests for the library code they use. Some are checks by Claude and the owner's review of flagged themes.

**The idea.** Run those steps on AWS on a schedule, add new filings to the server's database, and alert the people who need it. The design points:
- A scheduled job on AWS, for example EventBridge starting a container task [inference], in place of a dump restored by hand.
- The SEC offers no webhooks as far as known, only feeds and index files read on a schedule [inference, from memory, as D40 says]. Read the official EDGAR page before building. Keep the declared User-Agent, and stay under the SEC limit of 10 requests per second (AGENTS.md rule 3).
- The Claude theme and role checks and the owner's review cannot run unattended as they are. Each needs an automatic replacement with its own measurement, or a hold step that waits for a person before the new data goes live.
- A server that runs on a schedule or all the time costs more than today's one, which the owner switches on by hand. Every new resource is priced on the official AWS page before it is created (AGENTS.md rule 4).
- The account's Free plan ends on 15 Apr 2027, and the account then closes (`docs/LIVE_DEMO.md`). AGENTS.md rule 4 forbids an upgrade. So an ingest on this account could run for at most about 4.5 months. A longer life needs a new account decision by the owner.
- Code assumes the 40 filings, for example the answer "outside the 40 filings in this demo" (`src/procrisk/agent/assemble.py`). The test sets and their answer keys are built on them too. New filings need new keys, or the old scores stop being comparable.
- Cost caps and a dry run for the paid embedding and profile calls, as each run has today.

**A narrower idea (D40).** A scheduled new-filing check with a change analysis and a signed alert to another system. D40 called it a possible Milestone 5, a name now used by the AI router (D72). It would sit on top of the automatic ingest.

**Estimate.** Not made. A milestone plan would make it, with a price check first.

## A larger test of the search

**Recorded:** 4 Dec 2026, at the owner's request. It is not approved.

**What exists today.** Three versions of the search were tested on 40 hidden questions ([the search test](EVALUATION.md#search-test-4-dec-2026)). The standard search with more passages found the needed text for 39 and was chosen. The multi-size search found 40, so only one question separates them. That is too few to say which is better.

**The idea.** Write more new questions about one company, also harder ones, and compare the two searches on them again.

**How many questions** [computed, `eval/results/m8_final_2026-12-04/questions_needed.py`]. This is for an 80% chance that a real difference shows, if the better search never misses a text that the other one finds. If it sometimes does, more are needed:

- about 100, if the multi-size search finds the text for 8 more in 100, as on the 88 older questions.
- about 300, if it finds 1 more in 40, as on the hidden questions.

**What it costs [inference].** The answers of both searches cost about USD 1 for 100 questions, and about USD 2.50 for 300. Most of the work is writing the questions and checking their answer keys. If the multi-size search wins, it also needs a larger database and a faster keyword search.

## A React and TypeScript interface

**Recorded:** 7 Dec 2026, at the owner's request. It is not approved. The owner chose to keep the plain pages for now, and to build this interface later in this same repository, not as a separate project, possibly after the release ("Maybe I will work on it like after the release").

**What exists today.** Four plain web pages with a little JavaScript and no build step: the first page, the question page, the company list and a company page, 1,172 lines in all [tested, `wc -l src/procrisk/static/*.html`, 7 Dec 2026, after PR #225 added one]. The owner chose a minimal page in M3 (`specs/002-aws-deploy/research.md`, R10, the owner's "Q1 A"). The pages only show things. The question page sends the question to the server at `/ask`, and the company pages read `/profiles.json` (`src/procrisk/api.py`). The search, the levels, the quote check and the cost limits all run on the server.

**Why the plain pages stay for now.** These are Claude's reasons, given in chat on 7 Dec 2026, which the owner accepted for now.
- What the project shows is behind the page: the search, the quote check and the measured levels. A React page would not make the answers better.
- React and TypeScript bring a second set of tools: Node.js, many downloaded packages, a build step, and scans for known flaws in those packages. Each can break, needs updating and uses GitHub's paid minutes.
- Fewer packages means less outside code in a visitor's browser.
- AGENTS.md rule 9 asks for the simpler retrieval level first, and the next only after a measured failure. Applying the same idea to the pages is Claude's reasoning [inference]. No measured problem needs more than the plain pages.

**The idea.** Build the new pages in their own folder of this repository, for example `web/`. Serve them first at a separate address, for example `/new/`, next to the plain pages. When they do everything the plain pages do and their tests pass, the server sends them at the old addresses, so old links still work. Going back is a small change, and the plain pages stay in git history. The new pages call the same `/ask` and `/profiles.json`. What `/ask` sends back should not change for them, so the measured results stay valid and both sets of pages can run side by side.

**Choices and rough hours** (Claude's rough guesses, not checked, 7 Dec 2026):
- Full React, TypeScript and Vite, with the Spec Kit spec, plan and tasks and a price check, the tool setup, the build in the server image and in GitHub's checks, tests written red first, the security work (the page rules the server sends to browsers, and a check that no secret ends up in the built files), the review loop, the docs and the release: about 17 to 29 hours. Rebuilding the pages alone is about 6 to 10 of them.
- TypeScript without React: the pages' scripts move into `.ts` files that the TypeScript compiler turns into plain JavaScript. The pages look the same. About 8 to 12 hours.
- Type checks only: the JavaScript stays, with type notes in comments that the TypeScript compiler checks in the tests. Nothing is built, and the server image does not change. About 3 to 5 hours.

**What it would need.**
- This file's header asks every idea for a measurement that shows it helps. This one cannot meet that: it changes how the pages look, not the answers, so no score can show it helps. The owner asked to keep it anyway. What can be checked instead is that both sets of pages show the same thing for the same replies from `/ask` and `/profiles.json`, in tests written red first.
- A milestone the owner approves, with a Spec Kit stage 1 first (spec, plan and price check), which gives a firm figure in place of these guesses.
- No new AWS resource, if the current server sends the pages. Any other way of serving them is priced on the official AWS page first (AGENTS.md rule 4).
- The account's Free plan ends on 15 Apr 2027 (`docs/LIVE_DEMO.md`), so the live demo can show it only until then.
