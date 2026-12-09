# Brief: write the M6 hidden test set (M6 task T1)

You are the separate writer session for M6 (AGENTS.md, the M6 sealed-set rule). The building session wrote this brief. It will never read your files or your transcript. Write the set in your own words.

**Start only after** `tests/test_m6_wording_overlap.py` is on `main` (task T1, part 2), and after the owner has started Docker.

## What you may read

Read nothing outside this list:
- this brief and `specs/005-level3-search/writer-format.md` (the record, the path rules and the key shapes)
- `config/companies.json` (the 20 companies)
- the filing data: `data/filing_list.json`, `data/processed/chunks.jsonl`, `data/processed/filings.jsonl`, `data/raw/`, and the database tables `filings`, `chunks` and `xbrl_facts` (`docker compose up -d db`)
- `src/procrisk/db.py`, `config.py`, `htmltext.py`, `quotecheck.py` and `xbrl.py`, only to load and check the data
- AGENTS.md, which every session reads

## What you must never read

- `specs/005-level3-search/data-model.md`, `research.md`, `plan.md`, `spec.md`, `analysis.md` and the `analysis/` folder, `price-check.md`
- anything in `specs/004-ai-router/` or other `specs/` folders
- `docs/` in full, including `docs/EVALUATION.md` and `docs/DECISIONS.md` (D69 to D71 describe the M5 misses), `README.md` and `BUILD_LOG.md`
- `eval/sealed_m5/`, `eval/sealed/`, `eval/runs/`, `eval/results/`, and the question files in `eval/`
- every other file in `src/procrisk/`, including `src/procrisk/agent/` (the router and its prompt) and `src/procrisk/questions.py` (old question templates)
- `data/processed/question_vectors.json`, any other database table, and `tests/`
- the git history (`git log`, `git show`, `git diff` of old commits), and GitHub through `gh` (pull requests, issues and their comments)
- the memory folder and its index, even when it is loaded at the start. Save no memory: both sessions share one memory folder. If you can, the owner starts this session with auto-memory off
- `.env`: the code reads the database settings from it. Never open or print `.env`
- the building session's transcript

Make no paid call and no AWS call. Do not run the search by meaning or anything that embeds text: it calls Bedrock, which is paid. The work runs on local data and on agents of the owner's Claude plan.

Make sure every subagent prompt you write (the teams, the judges, the reviewer) carries the two lists above and the rule to save no memory.

## The set

48 questions, 12 of each kind, in `eval/sealed_m6/questions_m6.jsonl`, one per line, in the format of `writer-format.md`.

- **Many companies** (`many`): which of the companies have something, in one year or in their newest filings. Some ask about all 20, some about a named group.
- **One company over two years** (`two_years`): one company, two fiscal years. Some name the years, some do not.
- **Many companies over two years** (`many_two_years`): which companies have something in both of two years, only in the older, only in the newer, or in either. Use each of the four relations at least twice. Some name the years, some do not. Include year pairs where some companies hold only one of the years, and give those companies in `not_compared`.
- **The Level 2 path** (`level2`): one company in one named year, a figure, one passage, a ratio, a change in a number, and many-company questions over three or more years, about how many years, or about a change in an amount.

Of the 48, about 16 need meaning, not one word, spread over the four kinds. For those, a reader must understand the passage. A word search for one obvious term would miss the answer or find wrong ones. Set `needs_meaning` to true and write the `yes_rule`. For a meaning question over many companies, read each filing in scope after searching with several wordings, so no company is missed. A narrower group of companies keeps such a key checkable.

Vary the wording: plain and formal, short and long, with and without the word company, years written in different ways. Write each question as a visitor might type it.

## The keys

- **Word questions:** build the key from the filing text with a whole-word pattern, over every filing in the question's scope, as `writer-format.md` says.
- **Meaning questions:** read the passages and decide each filing against the `yes_rule`.
- **Figures:** take them from `xbrl_facts`, in the unit the question asks for.
- Copy each evidence phrase exactly from the chunk text, and check it with `quotecheck.py`.

Then the key check, before the seal:
1. Each of two blind agent teams builds a key for every question. They get the question, its scope, its `yes_rule` and the filing data, never your key. They also confirm `needs_meaning` for every question.
2. Judges compare your key with both teams' keys and settle every difference against the filing text and the `yes_rule`.
3. A question the judges cannot settle is rewritten or replaced, then checked the same way.
4. Record in `key_check` how each key was settled.

Then one fresh reviewer checks the format, the kinds, the counts and `expected_path` of every question, against this brief and `writer-format.md`. Fix what it finds.

## The wording check

Run `tests/test_m6_wording_overlap.py` with `M6_OVERLAP_QUESTIONS` pointing at your file. It prints the IDs of your questions that are close to a wording the building session has seen, here in your own transcript only. Rewrite each one, then run it again until it passes.

## What you report

Your final message holds only these, and never prints a question or a key:
- the file's SHA-256 and the counts per kind
- how many questions have `needs_meaning` set to true
- the wording check: pass or fail, with the count of close matches
- the key check: how many keys agreed at once, how many the judges settled, and how many questions were replaced
- the reviewer's number of findings and how many were fixed

Do not commit the file. The folder is git-ignored. The building session writes the seal record from your report.
