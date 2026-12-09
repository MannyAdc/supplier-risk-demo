# M7 plan: fix the Level 4 judge, the quote check and the unit scoring, and measure on a new hidden set

**Status:** approved by the owner on 3 Dec 2026 ("Approve as suggested"), with the suggested choice for decisions 1 to 3 (AGENTS.md rule 12, D90). After the PR #160 review corrected the cost and closed design gaps, the owner said "fix all findings", and chose to keep the Level 3 context run ("Keep Level 3"), so the approved cost is about USD 5.5, at most about 8.9. Writing this plan made no paid call and changed nothing on AWS. After the corrections of 5 Dec 2026 (D113), the owner approved the cost of all of M7 on 6 Dec 2026: about USD 12.2, at most about 21.3, with a yes on each dry run (D122).

## 1. Problem

M6's Level 4 scored 28 of 48 on its hidden set, and failed SC-001 (D88). The search is no longer the problem: Level 4 left 0 of 98 evidence filings not retrieved [tested, D88]. The answers are lost after the search, in three places:

1. **The judge gets the wrong question on the new two-year path** [inference, supported by the D89 test]. It reads one filing but gets the whole question, with its two years and its relation ("mentioned it in the older report but dropped it from the newer one"). It said "yes" on 45 of 48 evidence filings on one-year questions, but on only 2 of 8 on "older year only" questions [tested, D88].
2. **The quote check refuses real quotes** [tested, D88]. One quote crossed a page break ("If\n22\nTable of Contents\nmajor disasters"). One was shorter than 25 characters ("China includes Taiwan.").
3. **The unit scoring contradicts the answer contract** [tested]. `answer.SYSTEM` asks for every amount "in full units (US dollars ... e.g. 45600000000 for $45,600 million)". The M6 keys follow the question's unit (9226 for "in millions"). So a reply that keeps the contract is scored wrong (M6-L-01, M6-L-02 at every level), and a reply that breaks it can be scored right (M6-L-10 at Levels 4 and 3).

## 2. Evidence, before any build

- **The judge.** The tiny test (USD 0.0457, D89): on the same chunks, a one-filing note turned 6 of 6 lost filings into a "yes" with an on-topic quote that passed the quote check. 3 of 3 control filings stayed "no". Without the note, a rerun stayed "no" on 5 of 6 [tested, a small sample]. So the note changed 5, not 6 (D100).
- **The quote check and the units.** A free script over the M6 logs (`data/processed/judge_probe_2026-12-03/fix_effects.py`, git-ignored until the fix pull requests) [tested]. Its rules were wider than the ones below. The fix pull requests implement the rules exactly as written here and run the script again with them:
  - Skipping the page lines lets the M6-M-03 quote pass. Extending a too-short quote to its sentence lets the M6-M-01 quote pass. Both questions missed only that one company, so both would likely be right, if nothing else in them changed [inference].
  - The two reworded quotes (M6-M-05, M6-B-09) still fail. That is correct: a quote must be the filing's own words.
  - The unit rule changes Level 4 by +2 and -1 (M6-L-01 and M6-L-02 right, M6-L-10 wrong because its 4.5 breaks the contract), Level 3 the same, and Level 2 by +3.

## 3. The changes

Each is general. None names a topic, company or question.

1. **A one-filing judge for Level 4.** On the per-filing paths, Level 4's judge gets the question plus the note tested in D89: "You see one filing only. Decide only whether this filing mentions what the question is about. Do not judge conditions about other years, other filings or other companies: the tool checks those itself." `graph4.py` builds that text itself, so `nodes.py` does not change for this. Code already applies the two-year relation (`assemble4`).
2. **A quote check for Level 4,** as a new function in `quotecheck.py` beside the old one, which does not change:
   - A match may skip a page header: a line that is only "Table of Contents", and a line of 1 to 3 digits directly next to it. Nothing else is skipped.
   - A too-short quote: when the model's quote is under 25 characters but sits in the cited chunk, the tool extends it to its sentence in that chunk and checks the sentence. The quote shown is still the filing's own words. (Removed on 3 Dec 2026, D100: it made a one-word quote count. A short quote is refused, as before M7.)
   - `nodes.judge_filing` and `assemble._recheck` get an optional check parameter. Its default is the old function, so Levels 0 to 3, the API's Level 2 path, the profiles and every earlier result keep exactly the old behaviour. A test proves that a Level 3 trace does not change.
3. **The unit rule in the scorer.** When a number question says "millions of dollars" or "billions of dollars" (or "in millions" or "in billions"), its key is converted to full units before the comparison, as `answer.SYSTEM` asks. A key already in full units under such a question stops the scorer, because scaling it again would score every right reply wrong (D91). M6's results are re-reported under it, labelled, next to the frozen ones.

**The baseline and the freeze.**
- `LEVEL4_JUDGE` selects both the judge note and the quote check: `m6` is M6's judge and quote check, and `m7` is the new one. The default stays `m6` until M7 passes.
- `quotecheck.py`, `nodes.py` and `assemble.py` are in the M2 and M5 freezes, and `graph4.py` in the M6 freeze. They change only by an added function or an optional parameter whose default keeps the old result. A new `m7` section in `eval/level3_freeze.json` records the new hashes and the reason. The M2, M5 and M6 sections are not rewritten. Their tests are updated to say the files changed in M7 and why.
- The live demo, its Level 4 choice and the profile pages change only if M7 passes, at the release.

## 4. How it is measured (the owner's choice "B")

The rules below are fixed before the new set is written, as in M5 and M6.

- **A new hidden set** of 24 questions: 12 many_two_years, 8 many and 4 number questions. A number question that names millions or billions of dollars has its key in that unit, and any other number key is in full units, so the number questions check the unit rule. A separate session writes it in `eval/sealed_m7/` and never sees this plan's changes or the M6 misses. It is sealed before any run, with the same seal, wording-check and leak-check steps as M6. Before that session starts, AGENTS.md gets a "While the M7 test set is sealed" paragraph that names the folder, the seal test and the wording check, as M6 had.
- **The runs** on the new set, back to back: M6 Level 4 (`LEVEL4_JUDGE=m6`) and M7 Level 4 (`m7`). Level 3 as context (decision 4).
- **The 48 M6 questions:** M7 Level 4 once, reported as "after seeing the questions", next to the frozen 28 of 48. It decides nothing. It runs before the unseal, as a practice test of the judge (D113).
- **One scorer** for every side of every comparison: `score_answers.py` with the unit rule. Baseline logs are scored again with it, and their frozen figures are shown next to the new ones.
- **The criteria**
  - **SC-A, the fix:** on the 20 many and many_two_years questions of the new set, M7 Level 4 answers more right than M6 Level 4, and gets fewer right on neither kind. The 4 number questions take the Level 2 path, which the fix does not touch. They are reported, and they check the unit rule. The exact McNemar p is printed and does not decide the default. (Changed on 3 Dec 2026, before the unseal: a claim that M7 is better needs an exact McNemar p below 0.05, see `measurement-rules.md`.)
  - **SC-B, no harm:** (Changed on 5 Dec 2026, before the unseal, with the owner's "Yes, fix all": the baseline is the same Level 4 with the M6 judge, because a comparison with Level 3 cannot show what the judge does. See `measurement-rules.md`.) M7 Level 4 on the M5 set and on the 50 old questions loses no answer on any kind against their baselines, as M6's SC-003 asked. (Changed on 3 Dec 2026, before the unseal, with the owner's "Fix all 7": `measurement-rules.md` now holds the rule. The baseline is Level 3 on the tuned search, and the allowance comes from measured noise.)
  - **SC-C, cost:** no question over USD 0.25.
- **"M7 passes"** means SC-A, SC-B and SC-C all pass. Then the default becomes `m7`, and the README says so with the figures.
- **If one fails**, the result is reported as negative, the default stays `m6`, and no new level is started:
  - SC-A fails: the fix did not help on fresh questions.
  - SC-B fails: the fix harms another set. Each loss is listed.
  - SC-C fails: the run shows which question passed the limit.
- **Run noise.** One run per side. In M5, the two Level 3 runs gave the same result on all 18 questions that kept their route (D70), but that is weak evidence. A gain of one or two questions may be noise, and the report says so next to the result.

## 5. Tasks and hours

| # | Task | Hours |
|---|---|---|
| 1 | The unit rule in the scorer, with tests. Re-report M6 under it | 1.0 |
| 2 | The Level 4 quote check, with tests, the Level 3 trace test and the freeze record | 2.0 |
| 3 | The one-filing judge behind `LEVEL4_JUDGE`, with tests | 1.0 |
| 4 | Measurement rules, the writer brief (with the unit rule for number keys, and a set check before the seal that refuses a full-unit key under a unit question) and the M7 sealed-set paragraph in AGENTS.md, before the set | 1.0 |
| 5 | The separate session writes and seals the set. The owner's checks. The folder blocks with the owner's yes | 2.5 |
| 6 | Dry runs, the runs, grading, comparison | 2.0 |
| 7 | The harm check | 1.0 |
| 8 | README and docs (with the STATUS table's missing M6 row), the release (the owner's steps), the done audit | 2.0 |
| | Review fixes | 1.5 |
| | **Total** | **14.0** |
| | Moved from M8, outside the total: `scripts/compare_levels.py`, and Levels 0 to 3 on the 146 older questions (D111) | 2.0 |

**Pull requests:** about 6, each one engineered change or one owner's decision: tasks 1, 2 and 3 (the fixes), 4 and 5 (the rules, then the seal record), 6 and 7 (the results), and 8 (docs and release). M6 stage 2 had 19.

## 6. Cost

Estimates from M6's real costs per kind of question (D88), for M7's own new runs only. Not included, because already spent: M6's development run (USD 0.2641, D84), M6's three runs with grading and vectors (about USD 2.33, D88) and the tiny judge test (USD 0.0457, D89). Each paid run still needs the owner's yes on its dry-run cost, or on ceilings given before the dry runs (rule 6, D88).

M6's cost per question, by kind [computed from the T11 logs]:

| Kind | Level 4 mean | Level 4 highest | Level 3 mean |
|---|---|---|---|
| many_two_years | 0.0640 | 0.0990 | 0.0295 |
| many | 0.0317 | 0.0603 | 0.0342 |
| level2 path (numbers) | 0.0040 | 0.0055 | 0.0038 |

| Run | Likely (USD) | High (USD) | How the figures are built |
|---|---|---|---|
| M6 and M7 Level 4 on the new 24 | 2.1 | 3.4 | 12 × 0.064 + 8 × 0.0317 + 4 × 0.004 = 1.04 per run, twice. High: each kind at its highest |
| Level 3 on the new 24 (decision 4) | 0.64 | 1.5 | 12 × 0.0295 + 8 × 0.0342 + 4 × 0.0038. High: every question at Level 3's highest, 0.064 |
| Both judges on the 146 older questions (the M7 judge on 98 of them only if SC-A passes) | 5.4 | 9.3 | Level 4's mean and highest cost per path in M6: 1.3 plus 1.4, twice. High: 2.1 plus 2.5, twice |
| Question vectors and the grader | under 0.05 | under 0.05 | M6: 0.00006 and 0.0012 |
| **Approved on 3 Dec 2026**, before the corrections | **about 5.5** | **about 8.9** | |
| The rows above, with the corrections of 5 Dec 2026 | 8.2 | 14.2 | More than approved, so the owner decides before M7 starts (D113) |
| **All of M7**, with the three rows below | **about 12** | **about 21** | 8.2 + 3.4 + 0.15 + 0.5, and 14.2 + 6 + 0.3 + 0.8 |
| Levels 0 to 3 on the 146 older questions, outside the totals above | 3.4 | 6 | Moved from M8 with its approved budget (D111). From the saved logs |
| Level 2 with 8 passages on all 170 questions, outside the totals above | 0.5 | 0.8 | 170 × 0.0027, and × 0.0047 |
| Levels 0 to 2 on the new 24, outside the totals above | 0.15 | 0.3 | Added on 3 Dec 2026 ("Yes, every level takes the same exams"), from the saved logs |

The old scripts stop every run at USD 3.00, the new tool has its own limit, and every question stops at USD 0.25. No new AWS resource. The models stay the named settings (rule 5).

## 7. Decisions for the owner

1. **M6's T12 and T13.** Chosen: skip M6's T12, because M7's harm check measures the version that would replace it, which saves about USD 1.4. Close M6 with a short T13 in the README, including the failed SC-001.
2. **The size of the new set.** Chosen: 24 questions. 48 with the same mix would cost about USD 2.7 more and take about 1 hour more.
3. **The unit rule for old results.** Chosen: apply it from now on, and re-report M6 under it, labelled, next to the frozen figures.
4. **The Level 3 context run on the new set.** Chosen: keep it, for about USD 0.64. It decides nothing, but it shows how hard the new set is, it gives the only fresh comparison with the live default, and it re-tests M6's SC-002 on new questions. Dropping it saves about USD 0.64.

## 8. Limits

- The tiny test had 9 filings and one model. The real effect on whole questions is unknown until the runs. A list needs every filing right.
- 20 deciding questions give little statistical power. A small gain may be noise, and a real one may not show.
- The reworded quotes stay failures, by design.
- The new set is written by an agent, as before. The only human check is the owner's review of drawn keys.
