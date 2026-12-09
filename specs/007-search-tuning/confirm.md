# How the new search is confirmed (M8 step 5)

Written before any run on the confirming questions, so no rule can follow the result. A fresh reader checked a first version and found five essential flaws. This version fixes them (D101).

## The setting, fixed

Chosen on the tuning questions only (3 Dec 2026, 14 companies, 131 questions):

- The search looks at three ways to cut the reports at once: today's pieces (about 2,000 characters), one paragraph or table per piece (version `tables`, which keeps a table with its years), and pieces of about 500 characters (`p500`).
- Meaning search counted twice, BM25 keyword search once, 200 candidates from each list, merged by rank. Company and fiscal year filters as today.
- A piece is skipped when half or more of its text is already sent. The same amount of text as today's search sends for each question.

It is not changed after this file is committed.

## What counts as found

A question is found when a piece with every one of its facts reaches the answer model. A table figure counts only when its year is in the same piece, for the old and the new search alike. Questions that share the same answer passages are counted as one, so a shared key cannot count twice.

## Step 1: companies and questions not used for tuning (now)

Today's real search (Level 2, in Postgres) against the fixed setting:

| Group | Questions | Companies |
|---|---|---|
| A | old questions about AMD, CAT, COST, GOOGL, INTC and XOM | not used for tuning |
| D | M2 test questions about one of the other 14 companies | used for tuning, but not these questions |

**The gate.** The hidden questions are opened only if the new search wins at least 3 more questions than it loses on A and D together, and does not lose more than it wins on A. Otherwise the result is reported as negative, today's search stays, and the hidden questions stay sealed.

Group A holds templates also used in tuning, with another company. So A and D together can show that the gain is not only fitted to the tuning companies, but not more than that.

## Step 2: the hidden questions (only if step 1 passes)

**Approved by the owner on 4 Dec 2026** ("Approve the rules"), before any hidden question was opened. It replaces the earlier approved rule (a net win of 4 over today's search), which a search as good as measured so far passes only 4 to 7 times in 10 (`eval/results/m8_final_rules_2026-12-04/`). A fresh reader checked a first version of this proposal and found five essential flaws. This version fixes them.

The 40 hidden questions about the same 6 companies and the 12 about 4 new companies run once, with the owner's yes to unseal them and to the cost. Their answer keys are checked first (`key-check.md`). The hidden questions decide alone. The result of step 1 is shown next to them and decides nothing (PR #172 review).

| Name | Search | Text for the answer model |
|---|---|---|
| `today` | today's live search | 8 pieces, about 14,500 characters |
| `today24` | today's live search | at most 24,000 characters |
| `new24` | the fixed setting above | at most 24,000 characters |

One fixed limit is what the product would use. It finds the same as "66% more than today" (79 and 72 of 88, `fixed_limit.py`) [tested].

1. **Each step up must earn its place.** Counted on the 40 hidden questions about the 6 companies, as text that holds the answer, wins minus losses:
   - `new24` is chosen if it finds at least 2 more than `today24`.
   - If not, `today24` is chosen if it finds at least 2 more than `today`.
   - If not, today's search stays.
2. **No large harm to the answers.** Against `today`, and for `new24` also against `today24`, the answers of the chosen search may lose at most 1 more than they win. Answers that differ run twice, and count only if both runs agree. If `new24` fails, `today24` is tried in the same way. This check sees only large harm: 27 of the 40 questions have an answer the scorer can mark, and the 13 explanations count only if the AI grader passes its own test first (`plan.md`). It passed on 4 Dec 2026 (`grader.md`).
3. **The README may say "better"** about one comparison only, the answers of the chosen search against `today`, and only with an exact McNemar p below 0.05. Otherwise it says "no clear difference". A negative result is reported.
4. **What changes in the product:** only questions about exactly one company, at every level that uses that path. The per-filing searches of Levels 3 and 4, and questions without a company, keep today's search until their own tests.
5. **Before the questions are opened**, all of this is built, tested and rehearsed on the open questions: the three versions, the answer run with its repeats, and a scorer rule for a right number that stands only in the text. The scorer missed that in 3 of 20 questions of the swarm test (`swarm.md`).

The 12 questions about new companies are shown next to it and decide nothing. All five levels answer the hidden questions after that, as planned (`plan.md`).

**What rule 1 can do** [tested, 4,000 random samples of 40 questions, `rule_power.py`]: if `new24` is really as much better than `today24` as measured so far, it passes about 60 to 85% of the time. The lower figure is for the 20 open questions, the higher for the 88 of step 1, whose older templates are easier to win. If the two are equal, it passes about 13 to 20% of the time. If it is worse, it almost never passes.

**Cost:** about USD 0.80, at most 1.20, for the answers of three versions on 52 questions with repeats, and a few cents for the question vectors. It needs its own yes.

## Result of step 2 (4 Dec 2026)

**The search for the product is `today24`:** today's search, with at most 24,000 characters of text [tested, `eval/results/m8_final_2026-12-04/`].

| 40 deciding questions | `today` | `today24` | `new24` |
|---|---|---|---|
| Text found | 37 | 39 | 40 |
| Right answers, facts and numbers (27) | 24 | 26 | 27 |
| Right explanations (11 that both graders agree on) | 9 | 9 | 9 |
| Average cost of an answer (`cost_per_answer.txt`) | USD 0.0027 | USD 0.0041 | USD 0.0043 |

- **Rule 1:** `today24` finds 2 more than `today` (p = 0.5), the least that the rule asks for. `new24` finds only 1 more than `today24`, so it did not earn its place.
- **Rule 2:** in the answers, `today24` won 2 and lost 0 against `today`.
- **Rule 3:** no clear difference in the answers (p = 0.5).
- **The 12 questions about new companies** decide nothing: text found 11, 11 and 12.

**The results on the 88 questions not used for tuning, shown next to it, decide nothing** [tested]:

- **Step 1,** with today's amount of text: today's search found 69, the new search 76 (8 won, 1 lost, `eval/results/m8_confirm_step1_fixed_places_2026-12-04.txt`).
- **Later, with 66% more text for both:** 72 and 79 (7 won, 0 lost, `eval/results/m8_final_rules_2026-12-04/rule_power.txt`). This is closest to `today24` against `new24`.

**What this does not show:**

- **Whether the new search is better.** `today24` already found 39 of 40, so `new24` could find at most 1 more. Rule 1 asked for 2, so it could not be met. The 88 questions point to the new search, but they share templates or companies with the tuning questions, so that is no confirmed result (D110). The rules say that the hidden questions decide alone.
- **Whether `today24` is better than `today`.** It sends all of today's pieces and more, so it cannot lose on the text found [inference, from the code]. It costs about half more for each answer.

## What was still open before the hidden questions were opened (settled)

The approved plan also names re-ranking and search words written by DeepSeek (`plan.md`, step 3). Re-ranking is left out: at the same cost, more text finds the needed text about as often (`rerank.md`, D103). The search words are dropped (owner, 4 Dec 2026: "Yes, drop it").

**More text** is part of the rules above. The setting sends the same amount of text as today's search, and finds 120 of the 131 tuning questions. With 66% more text it finds 126. In the paid test of the answers it passed its rule (`answers.md`, D104).

## Does it fit the server?

The mix needs about 8 times as many pieces. All 84,661 pieces of the 40 reports take 509 MB in Postgres. With 1 GB of memory the database used about 550 MB. A search in one company takes about 0.1 seconds for the meaning search and 0.4 for the keyword search (the longest 1.1 and 3.1). Without a company name, the meaning search takes about 0.5 seconds (`server_fit.py`) [tested on the laptop, not on the server]. Only the database was measured, not the app and the keyword search in Python on the same server, so it should fit a 2 GB server [inference]. The keyword search runs in Python today, and for questions without a company it must be replaced by the database's own (step 6 of `plan.md`). That applied only to the new search. The final test kept today's search (D110), so this point lapsed.

## Limits

- The setting is the best of 96 tried on the tuning questions (D101), so part of its gain there is luck. Only the runs above can show how much.
- How often luck alone passes the gate of step 1 was not worked out before the run, as AGENTS.md rule 9 asks. The gate only decided whether the hidden questions were opened. It passed, and the hidden questions then decided alone, so this changed no result.
- Step 1 ran on 3 Dec 2026 with wrong places for parts of cut tables, and was repeated on 4 Dec 2026 with the correct ones. Both results are kept (`eval/results/m8_confirm_step1_2026-12-03.txt` and `..._fixed_places_2026-12-04.txt`). The setting did not change.
- The text is found or not. Whether the AI answers correctly with it is a paid test of its own.
