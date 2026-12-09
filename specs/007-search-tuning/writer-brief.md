# Brief: write the new M8 questions (M8 step 1)

You are a separate writer session (AGENTS.md, the M8 sealed-set rule). The building session wrote this brief. It will never read your hidden file or your transcript. Write every question in your own words.

## Every message holds only counts and pass or fail

This rule comes first (AGENTS.md, "Messages from a session that has read a sealed folder"). The app relays the start of every message you end a turn with to the building session. So every message of yours, and of every agent you start, holds only counts and pass or fail: progress notes, turn-end notes, questions and the final report. No question, company, topic, phrase or key, and a question's ID only when the building session asks for it. Put this rule into every subagent prompt you write.

**Start only after** this brief, `writer-format.md`, `scripts/check_m8_set.py` and `scripts/check_m8_wording.py` are on `main`. You need no database and no Docker.

## What you may read

Read nothing outside this list:
- this brief and `specs/007-search-tuning/writer-format.md`
- `config/companies.json` and `config/m8_new_companies.json`
- the filing texts: `data/processed/filings.jsonl`, `data/processed/m8_new/filings.jsonl` and `data/filing_list.json`
- AGENTS.md, which every session reads. Write the questions as a visitor would, and do not aim them at anything it says about this project

Call `passages.problem(phrase)` and `passages.count(text, phrase)` (`from procrisk import passages`) to check a phrase. Run `scripts/check_m8_set.py` and `scripts/check_m8_wording.py` without opening them.

## What you must never read

- the files of `passages.py`, `check_m8_set.py` and `check_m8_wording.py`: call or run them only
- every other file in `specs/`, `src/`, `scripts/` and `tests/`, `docs/`, `README.md` and `BUILD_LOG.md`
- every question set: `eval/sealed/`, `eval/sealed_m5/`, `eval/sealed_m6/`, `eval/sealed_m7/`, and the question files in `eval/`
- `eval/runs/`, `eval/results/`, and any other database or data folder
- the git history, and GitHub through `gh`
- the memory folder and its index, even when it is loaded at the start. Save no memory
- `.env`. Never open or print it
- the building session's transcript

Make no paid call and no AWS call. Use nothing that embeds text. The work runs on local files and on agents of the owner's Claude plan. Put both lists and the no-memory rule into every subagent prompt.

## The questions

Write 72 in the format of `writer-format.md`: 52 hidden ones (groups C and N) and 20 open ones (group T, `eval/questions_m8_tune.jsonl`).

- Each names one company and is about one filing. Write what a visitor might type: short and long, plain and formal, with and without the words "fiscal year" or "10-K", some years written "2025", some "fiscal 2025", some "the latest report".
- Cover the whole filing, not only its first pages: business, risk factors, management's discussion, and the notes.
- For `explain` questions, choose something the filing really explains, not something it only names.
- **Every place.** For each key, search both filings of the company for every place that gives the answer, and give a phrase for each one. A missed place would mark a good search as a failure.
- Write the open questions (group T) first. The wording check then compares the hidden ones with them too, so no hidden question repeats an open one with another company.
- Do not ask about figures of several companies, and do not ask for advice.

## The key check, before the seal

1. Each of two blind agent teams answers every hidden question from the filing text, with its phrases. They get the question, its company and year, never your key.
2. Judges compare your key with both teams' answers and settle every difference in the filing text. They also add every place that one team found and you missed.
3. A question the judges cannot settle is replaced and checked the same way. So is every question that changes after its last check.
4. One fresh reviewer checks the 20 open questions against this brief and `writer-format.md`.

## The checks

Run these on the final files:
- `scripts/check_m8_set.py hidden eval/sealed_m8/questions_m8.jsonl`, and `tune eval/questions_m8_tune.jsonl`, until both print `check: pass`
- `scripts/check_m8_wording.py`, with `M8_OVERLAP_QUESTIONS` pointing at the hidden file, until it prints 0 close. Rewrite close questions

## What you report

Your final message holds only: the hidden file's SHA-256, the counts per group and kind, the results of the three checks on the final files, how many keys agreed at once, how many the judges settled, how many places the teams added, how many questions were replaced, and the reviewer's findings found and fixed.

Do not commit anything. The building session commits the open file and writes the seal record from your report.
