# Implementation Plan: The review loop has no round limit

**Branch**: `fix/no-round-limit` | **Date**: 2026-12-08 | **Spec**: [spec.md](spec.md)

## Summary

Remove the 5-audit exit from `audit_problems` in `scripts/check_pr_body.py`, and say the same in AGENTS.md, the pull request template and the checker's text. No paid call, no AWS change.

## Technical Context

**Language/Version**: Python 3.13 (`.venv`)

**Testing**: pytest, with the throwaway repository fixture of `tests/test_check_pr_body.py`

## Constitution Check

- **I to III**: no answer, level or retrieval change. Red then green, then the review loop. Pass.
- **IV. Cost and Account Safety**: no paid call, no AWS change. Pass.
- **V. Sources and Honest Records**: AGENTS.md records the owner's words with the date. Pass.

## Design

1. `audit_problems`: drop `MAX_AUDITS` and the branch that accepts 5 audits with a `LEFT` line. `LEFT` stays in the allowed line forms (FR-002).
2. `AUDITS_HELP` and the module docstring: the last two audits must find 0 mistakes in the final version, however many rounds that takes.
3. AGENTS.md: the review loop item says the loop runs until two reviews in a row find no mistake, with no limit on rounds, and quotes the owner's words of 8 Dec 2026. "The check" drops "After 5 audits without that, a line "Left for the owner: ..." says what is open".
4. `.github/pull_request_template.md`: the Audits comment drops the 5-audit sentence.
5. Tests: the 5-audit test is turned round (it now expects a failure), and the AGENTS.md wording tests check the new phrase.
6. docs/DECISIONS.md: a short D130 records the owner's decision, as the record of this change.

## Project Structure

```text
scripts/check_pr_body.py            # no 5-audit exit
tests/test_check_pr_body.py         # the turned-round test, the wording needle
tests/test_m8_set_rules.py          # the wording needle
AGENTS.md                           # the loop rule and "The check"
.github/pull_request_template.md    # the Audits comment
docs/DECISIONS.md                   # D130
```

## Hours

That the bug hunt's time covers this change is Claude's reading, left for the owner to confirm, as in the spec. Claude's rough guess, not checked: about 1 hour with the review loop. The task lines add up to 1.2 hours (rough guesses, not checked).
