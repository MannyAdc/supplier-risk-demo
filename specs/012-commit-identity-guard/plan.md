# Implementation Plan: No personal address or name in a commit's identity or message

**Branch**: `fix/commit-identity-guard` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)

## Summary

`scripts/check_secrets.py` gets three modes: `--identity`, `--message FILE` and `--last-commit`. The pre-commit hook runs the first. A new `.githooks/commit-msg` runs the second and the first. `docs/BEFORE_PUBLISHING.md` runs the third on the public copy. No paid call, no AWS change.

## Technical Context

**Language/Version**: Python 3.13 (`.venv`) and POSIX sh for the hooks

**Primary Dependencies**: git (`git var GIT_AUTHOR_IDENT`, `git var GIT_COMMITTER_IDENT`)

**Testing**: pytest, with a throwaway git repository as in `tests/test_check_secrets.py`

**Constraints**: nothing printed but the kind of finding (FR-004). Names in the identity are not checked against the deny list, only for addresses (spec, Edge Cases).

## Constitution Check

- **I to III**: no answer, level or retrieval change; red then green, then the review loop. Pass.
- **IV. Cost and Account Safety**: no paid call, no AWS change. Pass.
- **V. Sources and Honest Records**: AGENTS.md says what the hooks check. Pass.

## Design

1. `email_allowed(address)`: the existing rule, moved out of `scan_text` so both use it.
2. `identity_problems(root)`: for the author and the committer, `git var` gives "Name <address> timestamp time zone"; the address between the angle brackets is checked; the result is a list such as `["author email address"]`.
3. `message_problems(text, names)`: `scan_text` over every line, because git keeps "#" lines in a message given with `-m` or `-F` (changed after the first review).
4. `last_commit_problems(root, names)`: the addresses of HEAD (`git log -1 --format=%ae` and `%ce`) and its message (`%B`), for a folder without the hooks, such as the public copy (added after the first review).
5. `main`: `--identity` prints "check_secrets: commit <kind> is not allowed. Use the GitHub noreply address." for each problem and fails; `--message FILE` and `--last-commit` print the kind only and fail on a finding.
6. `.githooks/pre-commit` runs `check_secrets.py --identity` after `--staged`. `.githooks/commit-msg` runs `check_secrets.py --message "$1"` and `--identity`, with the same Python lookup, because a merge runs commit-msg but not pre-commit.
7. AGENTS.md ("Commit author", and the list of local guards) names the checks and the commands that run neither hook (cherry-pick, revert, am and most rebases), `docs/BEFORE_PUBLISHING.md` step 9 runs `--last-commit` on the copy, and the README's tech row and the constitution name the commit-msg hook (second review).
8. `message_problems` scans every line, git's own editor-mode lines included, so it fails closed. The exceptions tried after the third and fourth reviews are removed, because they let kept text through (fifth review). `identity_problems` and `last_commit_problems` also check any address written in the author and committer names (fifth review).
9. After the final audit of main (7 Dec 2026): `names_file(root)` returns the list in `root`, or else the one in the main checkout (the parent of `git rev-parse --git-common-dir`); `main` prints "check_secrets: no names list found, names were not checked." when there is none (FR-007). `scan_text` matches names in the text with all whitespace collapsed to one space, and reports the line where the name starts (FR-008). `scan_text(..., allow_pragma=False)` for messages (FR-009). A missing message file and a failed `git var` print one plain line and fail (FR-011). Tests run `.githooks/commit-msg` and `.githooks/pre-commit` with `sh` in a throwaway repository, with a stand-in Python that runs the real script (FR-010).
10. After the continued review of main (8 Dec 2026), rebuilt after the nineteenth review: `cleaned_messages(data, root)` returns the message as written, `git stripspace --strip-comments` with git's own setting, and one more per character `auto` may pick when `core.commentChar` or `core.commentString` is `auto`, run in `root` so git config and `git -c` settings apply. `message_problems(message, names, root)` scans each reading with the rules for files and reports every finding in the message as written, then the first of a kind that only a cleaned message shows. `decode_message` reads bytes as git stores them. `main` refuses a commit whose `i18n.commitEncoding` (`commit_encoding`) is not "utf-8" or "utf8" (without case), is empty or cannot be read, one whose message `git stripspace` cannot clean, and one whose names list cannot be read or is not UTF-8, each with its own plain line. `.githooks/commit-msg` sets `MSYS_NO_PATHCONV=1`, so Git for Windows' sh does not rewrite ordinary git settings from the environment before the check reads them, and it refuses a `HOME` that `cygpath -w` maps into the Git for Windows folder, an empty `HOME` (or one whose last folder is named "="), and one `cygpath` cannot read, because MSYS always rewrites `HOME`. A `HOME` set outside Git Bash to another MSYS path still differs (a known limit). `_git`, which makes the `git config` calls, runs git without `GIT_CONFIG`, which would make `git config` read another file than `git commit`. `git stripspace` does not read it. The hand-made comment candidates, trimming and commit encoding readings of rounds 1 to 19 are removed (FR-012).

## Project Structure

```text
scripts/check_secrets.py       # three modes
.githooks/pre-commit           # runs --identity
.githooks/commit-msg           # new, runs --message and --identity
tests/test_check_secrets.py    # new tests
AGENTS.md                      # names the checks
docs/BEFORE_PUBLISHING.md      # step 9 runs --last-commit
README.md                      # the tech row names the commit-msg hook
.specify/memory/constitution.md  # the local guards name the commit-msg hook
```

## Hours

Part of the owner's 5 hours of 7 Dec 2026. Claude's rough guess, not checked: about 1 hour with the review loop for Phases 1 to 4. Phases 5 to 10 (the review fixes of PR #229, 7 Dec 2026, inside those 5 hours) add 1.1 hours by their task lines (rough guesses, not checked). Phases 11 to 17 add about 10.5 hours by their task lines (rough guess, not checked). AGENTS.md rule 12 records the owner's words of 22:31 and 22:33 ("Keep going", and "Just don't ask me and then keep going. If it takes more than an hour, it's okay") as given to finish PR #229 and PR #230. That they also cover these phases, which fix what the audit run on the owner's later question found, is Claude's reading, left for the owner to confirm (PR #232).
