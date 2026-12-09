# Test: a standard list of ignored words for the keyword search

Written on 6 Dec 2026, before any run of this test. The rule below is not changed after the run. Five design checks by fresh readers found 5, 2, 1, 5 and 3 mistakes. The third changed which list decides. This version fixes them all. The fixes of the fifth check had no further check, because the review loop stops after 5 rounds (AGENTS.md). A unit test may have run the real test once by mistake, into a temporary folder, before those last fixes (BUILD_LOG, 6 Dec 03:50). Claude saw only the last line of that test's report, so no result, and the later fixes did not touch the rule.

## Why

The keyword half of today's search removes the words on a list before it searches (`_STOP` in `src/procrisk/retrieve.py`). Claude wrote that list on 25 Nov 2026, in the same commit as its draft test questions, and took words from their wording. The M8 plan promised to replace it (`plan.md`, "How the search stays general"). The final test kept today's search, so the list stayed, and no file said so (whole-project check, 5 Dec 2026). The owner chose to test a standard list ("Test a standard list", 6 Dec 2026).

## The lists

Today's list has 51 words [tested: counted by a script]. Claude sorted them into four kinds by its own judgment, not by a published list:

- 25 common English words, such as "what", "the" and "of". Postgres's own English search drops 22 of them anyway.
- 7 endings of company names: inc, corp, co, com, ltd, plc, holdings.
- 8 words that every 10-K uses: report, reported, 10-k, fiscal, year, company, companies, dollars.
- 11 other words: according, corpus, recent, mention, change, between, give, negative, number, decrease, new. Most of them come from the wording of the draft questions.

A third design check found that "us" and "dollars" also come from one draft template ("in US dollars", in 51 of the 148 draft questions). So a list made from today's list by Claude's sorting is not a standard list.

**The standard list** is Postgres's own English stop-word list, which the search uses anyway. Claude adds no word to it. This is the list that decides. The other rules that pick the search words stay the same for both lists: words of one or two letters, words that start with a digit, years and the company's names are still left out.

**Today's list without the 11 words** is also shown. It decides nothing.

## What runs

Today's live search, as `src/procrisk/search_text.py` does it since D114: Level 2 in Postgres. A question about exactly one company gets pieces in rank order up to 24,000 characters. Every other question gets the best 8 pieces. It runs once with each list. The same questions, answer keys, settings, database and saved question vectors are used for both. Only the list differs.

The tool is `scripts/stoplist_test.py`. It uses the throwaway database schema of `scripts/m8_hidden.py`, which also holds the 4 new companies of the hidden questions, and it sets the list only while it runs.

**Noise.** The search gives the same result on every run: the vector search is exact, and ties are broken by the piece's ID in both lists and in the merge. So one run of each list is enough.

**What counts as found** is the rule of the final test (`confirm.md`): every fact of the question is in the text sent. Questions with the same answer passages count once, within each set: the M8 questions with `hidden_m8.once`, and the older questions with `m8_confirm.one_per_key`.

## The questions

| Group | Questions | Decides? |
|---|---|---|
| Written in other sessions, in their own words | the 52 hidden M8 questions, the 20 open M8 questions, and the M5 and M6 questions about one company (any company), of the Level 2 kind, with a key. They were written in December, after the list | yes |
| Written by Claude, from its templates | the draft questions about one company, with a key | no, shown |
| The M2 test questions | about one company, with a key. Written by a separate session from Claude's question types | no, shown |

The draft questions show whether the old list was fitted to them. They cannot decide, because the list was written with them.

**How many can differ.** Of the 40 deciding questions that are not hidden, all 40 send other words to Postgres with the standard list, and 12 with today's list without the 11 words [tested: by a script]. Postgres then drops its own stop words, and other words do not always change the text found. Of the 52 hidden questions, today's search with more text already found 50 (`eval/results/m8_final_2026-12-04/text_found.txt`). So on them the standard list can win at most 2, but lose up to 50 [inference: this holds if every hidden question names exactly one company, so that it gets the larger text as in the final test. The result counts how many do].

The standard list also lets common 10-K words such as "fiscal", "year", "company" and "report" into the search words of every question. They stand in most pieces, so the ranking can change for many questions [inference]. The test measures whether that harms the text found.

All these questions were used before (in tuning, in step 1 or in the final test). So this is not a fresh test. It only chooses between the two lists.

## The rule

**The standard list replaces the old one if, on the deciding questions, it loses at most 1 more than it wins.** Otherwise the old list stays, and the docs say that it was shaped by the old questions and is still in use.

- **Why this rule.** It uses the same limit as rule 2 of the final test (`confirm.md`), which the owner approved for answers. Here it is used on the text found. The owner's condition for M8 is a search that stays general (D97), so the standard list does not have to be better. It only must not do clear harm.
- **Luck.** If both lists are equally good, luck alone makes the standard list fail the rule 12.5 to about 46 percent of the time, for 2 to 92 changed questions [tested: exact binomial, by a script]. It comes near 50 percent when many questions change. It is lower when the number of changed questions is odd, because a fail then needs 3 more losses than wins. A fail therefore does not prove harm. It keeps the old list for now.
- **What a pass does not show.** With few changed questions, a small loss can go unseen. A pass means "no clear harm seen".

If the standard list passes, it goes into the product in its own pull request, with a failing test first and a freeze record. It reaches the live demo only at the owner's next release.

## Cost

Free. No model is called: the question vectors are saved, and the database runs on this computer. The tool stops if a question vector is missing, because making one would pay.

## Result (6 Dec 2026, added after the run)

[tested, `eval/results/stoplist_2026-12-06/result.txt`] On the 92 deciding questions, the standard list won 1 and lost 2 (p = 1). The rule passes, so the standard list is chosen. It was not taken: the two untested paths were then tested, and there it showed clear harm (D118). The product keeps today's list. All 52 hidden questions got the larger text. On the draft questions, today's list found 132 of 138 and the standard list 117. Details and limits: D117. (Added later: the owner then took the 11 words out of the product's list, D119. This tool keeps the 51-word list it tested.)

## Limits

- It measures the text found, not the answers.
- Levels 3 and 4 also use the list, in the search words for each report (both through `nodes.make_search`, and Level 3 also through `nodes.research_queries`; this pointer was corrected after the run). That path is not tested here: questions over two years, "which companies" questions, and any one-company question that the AI router does not send down Level 2's path. On the 40 hidden questions, the router sent every question down Level 2's path (D112). That was what it did on that set, not a rule. A later test measured this path (`stoplist_reports.md`, D118; added after the run).
- Level 2 sends the best 8 pieces for a question about no company or several companies. Every question in the result named exactly one company, so that path is not tested either (added after the run).
- The result prints counts only. It is saved in one fixed place, `eval/results/stoplist_2026-12-06/result.txt`. The tool refuses to run when any stop-list result folder already holds a file, so the test runs once.
