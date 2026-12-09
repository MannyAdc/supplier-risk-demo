# The grader for explanation answers (M8 step 4)

Written before any grader call. The check on answers with known marks was chosen on 4 Dec 2026 ("Yes, replace my marking with that test"), because it can be repeated. A fresh reader checked a first version and found five essential flaws. This version fixes them.

## Why

About a third of the M8 questions ask for an explanation, such as "Why did it fall?". A word search cannot mark them. The final test (`confirm.md`) counts them only after the graders pass their own test. Otherwise they are shown and decide nothing.

## What it does

Each explanation has a key of 2 to 4 facts, in one short sentence each. For one answer, a grader gets the question, the facts and the text of the answer. It never gets the passages, the name of the search version, or the number of the run. It says for each fact whether the answer states it.

A fact that lists several things is stated only when the answer gives all of them, or a word that covers all. Things after "such as" are examples and are not needed.

Two models from other families than the answer model (`deepseek.v3.2`) mark every answer, each alone: `openai.gpt-oss-120b-1:0` and `qwen.qwen3-235b-a22b-2507-v1:0`. Temperature 0, one attempt, the first error stops a run. Up to 2,000 tokens for a reply. Identical answers are marked once. A refused or malformed answer is wrong without a call. A grader reply that cannot be read is undecided, not "not stated".

**The same rule for right and wrong is used for every search version.** An answer is right when it states every fact, or at least half of them. The choice is made on real answers to the 7 open questions, before any hidden question is opened. It is the rule where some answers pass and some fail, because a rule that gives all or none tells nothing. If both do, it is the one whose share of right answers is nearer to half, and "every" when they are equally near. (This last sentence was added after the real answers were read, but before they were marked and before any grader call.)

## The test with known marks

`eval/explain_check.jsonl` holds answers written on purpose, for the 7 open explanation questions (`eval/questions_m8_tune.jsonl`). No hidden question is used. For each question there are 5 answers: every fact in other words, every fact in a longer answer, one fact missing, one fact wrong (a wrong number or the opposite), and a vague or partial answer. That is 35 answers. They are written before any grader call. A fresh reader who had not seen the marks set all 90 of them alone, and all 90 were the same. The reader called 3 answers debatable, and these were reworded before any grader call.

Real answers come on top: the 7 open questions answered by the three search versions of `confirm.md` (a rehearsal of the final test). Two fresh readers mark them blind, and settle their differences.

## When the graders pass

**Both models** must pass, each on its own:

- at least 6 of the 7 verdicts are right in each of the 5 groups, so a grader that always says yes, or misses many wrong facts, cannot pass
- at least 9 of 10 verdicts are right on the real answers

A prompt that is changed after a result needs new check answers. There is no other second try.

## Result (4 Dec 2026)

**Both models pass** [tested, `eval/results/m8_grader_2026-12-04/`]. "Right" means every fact: 11 of the 19 different real answers state every fact, and 15 state at least half. The two readers gave the same marks for all 19.

| Verdicts right | full | long | missing | wrong | vague | real |
|---|---|---|---|---|---|---|
| `openai.gpt-oss-120b-1:0` | 6 of 7 | 7 of 7 | 7 of 7 | 7 of 7 | 7 of 7 | 19 of 19 |
| `qwen.qwen3-235b-a22b-2507-v1:0` | 7 of 7 | 7 of 7 | 7 of 7 | 7 of 7 | 7 of 7 | 18 of 19 |

With "at least half", the second model would have failed (17 of 19 real answers). The rule was chosen before any grader call.

## In the final test

Answers are asked first, then graded, then the repeats are chosen, then graded. A win or a loss counts only when both models agree on both answers. More than 5% undecided replies, or a disagreement on more than 2 of 10 verdicts of the 40 deciding questions, and explanations decide nothing. Both shares are counted once, on the different answers of the first run. The results of the explanations are shown either way.

No result of the answers is printed before every answer and every mark is there, so nobody can choose anything after seeing a part of it. The text found (rule 1) is known before, and its rule is fixed. If a call fails, the run stops, and the next run (with the owner's yes) asks only for what is missing. If a model cannot be reached within a week, the test decides nothing, and today's search stays.

## Cost

The rehearsal on the 20 open questions cost USD 0.251, with its graders, and the grader test USD 0.014 [tested]. The owner said "Yes, up to 0.50". The graders cost about USD 0.02 in the final test [inference].

## Limits

- The 35 answers are written by AI. The real answers are marked by AI readers, not by people.
- 54 answers can show a clearly bad grader, not a small fault. Many of the 19 real answers are nearly the same text, so they are worth less than 19 separate checks.
- The two readers are the same AI model, so their agreement is weak proof.
- In the rehearsal, no explanation was asked and graded a second time with real models. Only tests with fake models cover that.
