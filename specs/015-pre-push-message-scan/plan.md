# Implementation Plan: Scan the stored commits before a push

**Branch**: `feat/pre-push-message-scan` | **Date**: 2026-12-08 | **Spec**: [spec.md](spec.md)

## Summary

A new `--push` mode of `scripts/check_secrets.py` reads the pre-push hook's input, lists the commits the push would send that the destination does not have, and checks each one's stored message and identity with the rules of `--last-commit`. `.githooks/pre-push` runs it after its own refusals. No paid call, no AWS change.

## Technical Context

**Language/Version**: Python 3.13 (`.venv`), POSIX sh for the hook

**Testing**: pytest, with throwaway repositories and a bare remote. The hook tests run the real hook with `sh` and skip when `sh` is not on PATH, as today.

**Probe** [tested, git 2.49.0, 8 Dec 2026]: `git rev-list <sha> --not --remotes` lists only the commits no remote ref has, so a branch that merged main lists its own commits and the merge commit, not main's. With two push URLs, git runs the pre-push hook once for each, with that URL as `$2`. `git ls-remote <url>` lists the destination's refs, and `rev-list --ignore-missing` skips a sha that is not in the repository. `git log --encoding=UTF-8 --format=%B` shows a commit stored with `i18n.commitEncoding=latin1` in UTF-8. A remote sha that is not in the repository makes `rev-list` fail with "bad object" (exit 128). The first and last of these findings belong to the first design, which read tracking refs. The check now asks the push URL with `ls-remote` and runs `rev-list --ignore-missing`, so a missing remote sha no longer fails.

## Constitution Check

- **I to III**: no answer, level or retrieval change. Red then green, then the review loop. Pass.
- **IV. Cost and Account Safety**: no paid call, no AWS change. Pass.
- **V. Sources and Honest Records**: the probe above is recorded, and the limits are named in the spec. Pass.

## Design

1. `commit_problems(root, rev, names)`: the kinds of problem in one stored commit. It first reads the raw commit with `git --no-replace-objects cat-file commit` and refuses an `encoding` header other than UTF-8 and a NUL byte anywhere in it. It checks every author and committer line for addresses and keys, and scans every other header line with the rules for files, without the test-dummy exemption. Those header lines and the message are also scanned for names as one text, so a name split between them is found. It then reads the author's and committer's addresses (`%ae`, `%ce`, which ignore `.mailmap`; the raw lines already hold the name fields) and the message (`%B`) with `git --no-replace-objects log -1 --no-show-signature --encoding=UTF-8`, so a replace ref, a signature setting or a log encoding setting cannot change what is read. The message goes through `decode_message`, as in `--message`, and is scanned with `scan_text(..., allow_pragma=False, by_line_feed=True)`. `last_commit_problems(root, names)` becomes `commit_problems(root, "HEAD", names)`, so `--last-commit` gains the same fixed read.
2. `push_commits(root, lines, url)`: the input comes as UTF-8 bytes, and the fields of each line are split only at ASCII spaces and read from the right, and a line with fewer than 4 fields raises. `git ls-remote <url>` lists what the destination has; `url` is the push URL git gives the hook as `$2`, and git runs the hook once for each push URL. For each line with a local sha that is not all zeros, `git --no-replace-objects rev-list --ignore-missing --stdin` reads the local sha and `^<sha>` for each listed sha and the remote sha (through stdin, because GitHub lists hundreds of refs). The commits are kept in order, without repeats. Any git error is raised. This replaced a first design that read the remote's tracking refs, which PR #244's first review showed can differ from the destination (a fetch refspec of another remote can write there).
3. `main`, `--push`: reads the input lines, calls `push_commits` and `commit_problems` for each commit, and prints "check_secrets: commit <short id>: <kind> is not allowed." per problem. Exit 1 if any. A git error, git missing or a line it cannot read prints "check_secrets: the commits of this push could not be read, so the push was not checked." and exits 1. A names list that cannot be read prints its own plain line and exits 1. The names notice is the same as in the other modes.
4. `.githooks/pre-push`: reads its input once into a variable, keeps the loop that refuses main and deletions, and then, when no refusal happened, finds Python as `.githooks/commit-msg` does and runs `check_secrets.py --push "$2"` with the same input, so the check asks the URL of this push. Its own loop also reads each line from the right. A refusal names the hook ("pre-push: refused, see check_secrets findings above.").
5. Docs: AGENTS.md (the `pre-push` guard item, the commit author item and the note on commits that skip the hooks), `docs/RUN.md`, the constitution's list of local guards (version 1.0.5), the script's docstring, and spec 012's Edge Cases (also its list of the modes that print the names notice) (the known limit is now caught before a push, not when the commit is made).
6. Tests: `tests/test_check_secrets.py` for the mode, `tests/test_prepush_hook.py` rebuilt on a throwaway repository with a configured bare remote whose trunk holds a bad commit, because the hook now reads real commits and passes the URL of this push.

## Project Structure

```text
scripts/check_secrets.py           # commit_problems, push_commits, --push
.githooks/pre-push                  # runs --push after its refusals
tests/test_check_secrets.py         # the mode
tests/test_prepush_hook.py          # the real hook on a throwaway repository
AGENTS.md                           # the guard list and the commit author item
specs/012-commit-identity-guard/spec.md   # the Edge Case on the known limit
```

## Hours

Claude's rough guess, not checked: about 2 to 3 hours with the review loop, as in the spec. The task lines add up to 6.4 hours (rough guesses, not checked).
