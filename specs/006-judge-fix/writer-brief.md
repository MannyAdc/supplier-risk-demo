# Brief: write the M7 hidden test set (M7 task 5)

You are the separate writer session for M7 (AGENTS.md, the M7 sealed-set rule). The building session wrote this brief. It will never read your files or your transcript. Write the set in your own words.

## Every message holds only counts and pass or fail

This rule comes first (AGENTS.md, "Messages from a session that has read a sealed folder", the lesson of D73). The app relays the start of every message you end a turn with to the building session. So every message of yours, and of every agent you start, holds only counts and pass or fail: progress notes, turn-end notes, questions and the final report. No question, company, topic, phrase, pattern or key, and a question's ID only when the building session asks for it. Put the rule for every message into every subagent prompt you write.

**Start only after** this brief, `writer-format.md`, `tests/test_m7_wording_overlap.py` and `scripts/check_m7_set.py` are on `main`, and after the owner has started Docker.

## What you may read

Read nothing outside this list:
- this brief and `specs/006-judge-fix/writer-format.md` (the record, the path rules, the key shapes and the unit rule)
- `config/companies.json` (the 20 companies)
- the filing data: `data/filing_list.json`, `data/processed/chunks.jsonl`, `data/processed/filings.jsonl`, `data/raw/`, and the database tables `filings`, `chunks` and `xbrl_facts` (`docker compose up -d db`)
- `src/procrisk/db.py`, `config.py`, `htmltext.py` and `xbrl.py`, only to load and check the data
- AGENTS.md, which every session reads. Its rule 12 names M7's changes in a few words. Write the questions as a visitor would, and do not aim them at those changes, for or against

Call `check_quote` (`from procrisk.quotecheck import check_quote`) to check a phrase, without opening `quotecheck.py`. Run `tests/test_m7_wording_overlap.py` and `scripts/check_m7_set.py` (below) without opening them.

## What you must never read

- the files of `src/procrisk/quotecheck.py`, `tests/test_m7_wording_overlap.py` and `scripts/check_m7_set.py`: call or run them only
- `specs/006-judge-fix/` beyond this brief and `writer-format.md`, and every other `specs/` folder
- `eval/sealed_m6/`, `eval/sealed_m5/`, `eval/sealed/`, `eval/runs/`, `eval/results/`, and the question files in `eval/`
- `data/processed/judge_probe_2026-12-03/`, `data/processed/question_vectors.json`, any other database table
- `docs/` in full, `README.md` and `BUILD_LOG.md`
- every other file in `src/procrisk/`, including `src/procrisk/agent/` (the routers, the judge and their prompts) and `src/procrisk/questions.py`
- every other file in `scripts/` and `tests/`
- the git history (`git log`, `git show`, `git diff` of old commits), and GitHub through `gh`
- the memory folder and its index, even when it is loaded at the start. Save no memory: both sessions share one memory folder. If you can, the owner starts this session with auto-memory off
- `.env`: the code reads the database settings from it. Never open or print `.env`
- the building session's transcript

Make no paid call and no AWS call. Do not run the search by meaning or anything that embeds text: it calls Bedrock, which is paid. The work runs on local data and on agents of the owner's Claude plan.

Make sure every subagent prompt you write (the teams, the judges, the reviewer) carries the rule for every message, the two lists above and the rule to save no memory.

## The set

24 questions in `eval/sealed_m7/questions_m7.jsonl`, one per line, in the format of `writer-format.md`:
- **12 many companies over two years** (`many_two_years`): which companies have something in both of two years, only in the older, only in the newer, or in either. Use each of the four relations three times. Some name the years, some do not. Include year pairs where some companies hold only one of the years, and give those companies in `not_compared`.
- **8 many companies** (`many`): which of the companies have something, in one year or in their newest filings. Some ask about all 20, some about a named group.
- **4 figures** (`level2`): one company in one named fiscal year, and an amount, a count or a change in an amount. A change names one fiscal year only (the change from the year before), so it stays on the Level 2 path. Exactly two of the four name their unit in one of the forms `writer-format.md` lists, and two do not. Follow its unit rule.

Of the 20 set questions, about 6 need meaning, not one word. For those, a reader must understand the passage, and a word search for one obvious term would miss the answer or find wrong ones. Set `needs_meaning` to true and write the `yes_rule`. Read each filing in scope after searching with several wordings, so no company is missed. A narrower group of companies keeps such a key checkable.

Vary the wording: plain and formal, short and long, with and without the word company, years written in different ways. Write each question as a visitor might type it.

## The keys

- **Word questions:** build the key from the filing text with a whole-word pattern, over every filing in the question's scope.
- **Meaning questions:** read the passages and decide each filing against the `yes_rule`.
- **Figures:** take them from `xbrl_facts`, and write the key by the unit rule.
- Copy each evidence phrase exactly from the chunk text, and check it with `check_quote`.

Then the key check, before the seal:
1. Each of two blind agent teams builds a key for every question. They get the question, its scope, its `yes_rule` and the filing data, never your key. They also confirm `needs_meaning` for every question.
2. Judges compare your key with both teams' keys and settle every difference against the filing text and the `yes_rule`.
3. A question the judges cannot settle is rewritten or replaced, then checked the same way.
4. Record in `key_check` how each key was settled.

Then one fresh reviewer checks the format, the kinds, the counts and `expected_path` of every question, against this brief and `writer-format.md`. Fix what it finds.

## The checks

- Run `tests/test_m7_wording_overlap.py` with `M7_OVERLAP_QUESTIONS` pointing at your file. It prints the IDs of your questions that are close to a wording the building session has seen, and their source files. Rewrite each one, then run it again until it passes.
- Run `scripts/check_m7_set.py` on your file until it prints `check: pass`. It applies the unit rule.

## What you report

Your final message holds only these, and never prints a question or a key:
- the file's SHA-256 and the counts per kind
- how many questions have `needs_meaning` set to true
- the wording check and the set check: pass or fail, with the counts they print
- the key check: how many keys agreed at once, how many the judges settled, and how many questions were replaced
- the reviewer's number of findings and how many were fixed

Do not commit the file. The folder is git-ignored. The building session writes the seal record from your report.
