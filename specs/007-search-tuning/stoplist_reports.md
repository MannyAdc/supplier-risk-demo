# Test: the standard list in the other searches that use it

Written on 6 Dec 2026, before any run of this test. The rule below is not changed after the run. Four design checks found 7, 2, 2 and 1 mistakes. The second changed the rule, because the first rule would fail by luck most of the time. The fourth put the one-company questions back into the searches of each report. This version fixes them all. A fifth design check, on commit 5462960 before the run, found no mistake. The loop stopped there, after 5 rounds, without two clean checks in a row (AGENTS.md). (These two sentences were recorded after the run.)

## Why

The first test (`stoplist.md`, D117) found no clear harm from Postgres's own stop-word list in the search that answers a question about one company. Other searches use today's list too, and were not tested. The owner chose to test them before any change ("Yes, test it first", 6 Dec 2026). A change to the list changes all of them at once, because they share one function (`retrieve._keyword_query`). So each search that gives an answer must pass here. The search page (`POST /search`, which shows pieces and gives no answer) is not tested, see Limits.

## The lists

The same as in the first test: today's list, and the standard list (Postgres's own English stop words, with `_keyword_query`'s other rules unchanged). Today's list without its 11 question words is shown only.

## The three searches

For each list, with the same database, settings and saved question vectors:

- **A. The first search of each report (Levels 3 and 4).** `nodes.make_search`: Level 2's search limited to one report, the best 8 pieces, with the question as asked. Both levels start each report with it.
- **B. Level 3's second search of a report.** It runs when the AI's first verdict on a report is "no" or "unclear". The tool copies `nodes.research_filing`: the queries of `nodes.research_queries` in order, each a keyword search of that report (8 pieces), skipping pieces the first search showed, and stopping at the first query that finds new pieces. Because the verdict comes from a model, the tool runs it for every report that A missed, as if the AI said "no". A report counts as found in B when A or this second search finds it.
- **C. Level 2's own search** (`search_text.level2_text`, as on the live demo): up to 24,000 characters for a question about exactly one company, the best 8 pieces otherwise. The result says how many questions take each path.

Level 4 also runs an exact search for words the AI chooses, and adds up to 4 hits that the first search did not show (`graph4.first_term_chunks`). Those words come from a model, so the tool does not run that search. A measures Level 3's first look exactly, and Level 4's only in part: a miss in A may be covered by Level 4's word search.

**Noise.** The searches give the same result on every run (exact vector search, ties broken by the piece's ID). One run of each list is enough.

## What counts as found

A report counts as found when a piece of that report, from any Item, holds the key's evidence:

- a key with a pattern: a piece that matches the pattern
- a key without a pattern, for a question that needs no judgement of meaning and has a `mention_pattern`: a piece that matches that pattern
- any other key without a pattern: a piece that holds the key's phrase. A table row also needs its fiscal year in the piece, as in `searchlab.found`

The Item of a key is not required, because the AI accepts a mention in any Item. Each report counts once per question.

## The questions

Every M5 and M6 hidden question with a key, in A and B. The router may send any of them down a path that searches each report, also a one-company question that names two years. Separate sessions wrote these sets in December, after the list. C leaves out the one-company questions of the Level 2 kind, because the first test measured them on that search.

Questions whose answer is "neither" are left out: their key passages sit in reports that do not mention the topic (D88), so "found" has no meaning for them. The result counts the questions and pairs it used.

That gives 89 questions and 247 pairs in A and B, and 69 questions and 225 pairs in C. Every question vector is saved [tested: counted by the tool's own functions, with no database].

The unit is a pair of a question and a report. Pairs of one question are not independent, so the luck figure below is a rough guide.

## The rule

**The standard list passes unless it shows clear harm in any of A, B and C. Clear harm in a search means that it loses at least 2 more pairs than it wins, with an exact McNemar p below 0.05.** If it passes, one product change switches every level to the standard list. If it shows clear harm in one search, today's list stays everywhere, and the docs say which search failed.

- **Why not the first test's limit.** The first test used "at most 1 more loss than wins" on one search. On three searches with up to 247 pairs, that limit would fail by luck alone up to about 72 to 85 percent of the time [tested: exact binomial, by a script, for a search that moves with another and for three independent searches]. A rule that fails by luck most of the time decides nothing.
- **Luck.** If both lists are equally good, luck alone shows clear harm in one search at most 2.5 percent of the time, for 2 to 247 changed pairs [tested: exact binomial, by a script]. In any of the three, at most about 7 percent [inference: three searches, counted as if independent].
- **What it lets through.** Real harm can pass, and more of it when more pairs change. The largest net loss that still passes [tested: exact binomial, by a script]:

| Changed pairs | 5 | 10 | 20 | 32 | 50 | 100 | 225 |
|---|---|---|---|---|---|---|---|
| Largest net loss that passes | 5 | 6 | 8 | 12 | 14 | 20 | 29 |

  With fewer than 6 changed pairs, a search cannot fail at all. Then a pass means "too few changes to judge", and the result says so. In every case a pass means only "no clear harm seen" in the text found. It does not test the AI's verdicts or the answers.

## Cost

Free. No model is called: the question vectors are saved, and the database runs on this computer. The tool stops if a question vector is missing.

## Result (6 Dec 2026, added after the run)

[tested, `eval/results/stoplist_reports_2026-12-06/result.txt`] Postgres's own list showed clear harm in A (1 won, 34 lost), B (1 won, 38 lost) and C (4 won, 14 lost). Today's list stays everywhere. Today's list without its 11 question words found about as much as today's list (shown only). Details: D118. (Added later: the owner then took the 11 words out of the product's list, and the other 40 stay, D119. This tool keeps the 51-word list it tested.)

## Limits

- It measures the text found, not the AI's verdicts or the answers.
- B assumes a "no" after every miss of A. The real Level 3 runs B only after such a verdict, and only when a call is spare.
- Level 4's word search is not run, as said above.
- The search page (`POST /search`) sends the best 8 pieces for every question, also one about one company. Neither test measures that for one-company questions. The first test measured the 24,000-character text, whose first pieces are the same ranking. The page gives no answer.
- The result prints counts only. It is saved in one fixed place, `eval/results/stoplist_reports_2026-12-06/result.txt`. The tool refuses to run when that folder already holds a file.
