# The check of the hidden answer keys (M8 step 5)

Written before the hidden questions are opened. Agents check all 52 keys, in a loop ("Yes, I want the agent to check", 4 Dec 2026). It replaces the owner's check of some keys (`plan.md`).

## When

After the owner opens the questions and before any run of the final test, also the free one. So no result can influence a key. `scripts/m8_hidden.py` refuses to run before this check is finished and its record is in git.

## What an agent may read and write

| Agent | Reads | Writes |
|---|---|---|
| Answer 1 and 2 | `round_N/answer/questions_1.jsonl` or `questions_2.jsonl` | `round_N/answer/answers_1.jsonl` or `answers_2.jsonl` |
| Attack 1 and 2 | `round_N/keys/keys_1.jsonl` or `keys_2.jsonl` | `round_N/keys/attacks_1.jsonl` or `attacks_2.jsonl` |
| Judge | everything in `round_N/` | `round_N/draft.json` |

The folders are in `data/processed/m8_keys/`. Every agent also reads the reports in `filings/` there, and this file and `writer-format.md`. It reads no other file, no code, no search result and no earlier round.

The answer and attack files have one JSON line with the `id` of each question, also when an attack finds nothing. A round does not end while a line is missing.

**Every message, also the final one, holds only question IDs, counts and pass or fail.** The session that started the agents does not open the folder until all five levels have answered the questions (changed on 4 Dec 2026, D110).

## One round

`scripts/m8_keys.py export N` makes the folder of round N. The agents run on the Claude subscription, and each one is new.

1. **Answer.** Two agents answer one half of the questions each, from the reports alone, with the passages they used.
2. **Attack.** Two agents try to prove the keys wrong: a wrong answer, another fair reading of the question, a missing accepted answer, or a passage that does not hold its fact. They also look for other passages that hold the same fact.
3. **Judge.** One agent compares the answers with the keys, and checks every difference and every attack in the reports. It writes `draft.json` when it is done, and runs `scripts/m8_keys.py check` until the form passes. Only that ends the round. It is told nothing about the search versions.

A missing passage counts as a mistake, because it could make a search look worse than it is. A question with two fair readings is left out.

**The form of `draft.json`:** `{}` when no key has a mistake. Otherwise one entry for each question ID with a mistake, for example `{"M8-C-01": {"needs": [[...]]}, "M8-C-02": null}`.

- An entry holds only the fields that change, from `answer`, `alternatives` and `needs`, each **in full**: the old passages, wordings and numbers too, not only the new ones.
- A part of the key that is wrong (an answer, a fact's sentence, a wording, a number or a passage) is removed or replaced by leaving it out and adding `"drops": true` to the entry.
- `null` leaves the question out, for every search version.

## The loop

- A new round follows until **two rounds in a row find no mistake**, at most 5 rounds. A round in which any agent stopped early starts again, with a new `export` and new agents.
- A correction never changes the question. The next round reads the corrected keys.
- After 5 rounds without two clean ones in a row, a question whose key was wrong in the fifth is left out, unless the correction only added accepted wordings, numbers or passages.
- If more than 8 of the 40 deciding questions are left out, the final test does not run, and today's search stays. This is reported.
- `scripts/m8_keys.py finish` writes `eval/m8_key_check.json` once, with a SHA-256 of the corrections. It is committed before the first run. After that no key changes. A mistake found later is reported next to the result.

## Limits

The agents are the same kind of AI that wrote the keys, so they can share a mistake. No person checks the keys.
