# Feature Specification: No personal address or name in a commit's identity or message

**Feature Branch**: `fix/commit-identity-guard`

**Created**: 2026-12-07

**Status**: Draft

**Input**: The bug hunt before publishing (docs/DECISIONS.md D126), 7 Dec 2026, code and security view, finding 3. The owner's yes: "Yes, include the bug hunt" (7 Dec 2026).

## Background

AGENTS.md rule 2 says no personal address may appear in "any file, commit, log", and commits use the owner's GitHub noreply address. The checks before a commit scan the staged files only (`scripts/check_secrets.py --staged` and gitleaks). Nothing checks the commit's author and committer addresses or its message. Today this holds only because of the local git setup. The public copy is uploaded from a new folder as one commit (`docs/BEFORE_PUBLISHING.md`, step 11). If that folder's git setup carries a personal address, or the message names a person, nothing refuses it, and it becomes public.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A commit with a personal address is refused (Priority: P1)

The owner or an agent commits with a git setup whose author or committer address is personal. The commit is refused before it is made, and the refusal says which address kind failed without printing the address.

**Why this priority**: a personal address in a public commit cannot be taken back.

**Independent Test**: in a throwaway repository with a personal-looking address, the identity check finds it. With a reserved test address or a GitHub noreply address, it finds nothing.

**Acceptance Scenarios**:

1. **Given** an author address that is not allowed, **When** the check runs, **Then** it reports "author email address" and fails.
2. **Given** a committer address that is not allowed, **When** the check runs, **Then** it reports "committer email address" and fails.
3. **Given** a GitHub noreply address or a reserved test address, **When** the check runs, **Then** it passes.

---

### User Story 2 - A commit message with personal data is refused (Priority: P1)

A commit message holds a personal address or a name from the local deny list. The commit is refused, as a file holding them would be.

**Why this priority**: the message is published with the commit, like its files.

**Independent Test**: a message file with a personal-looking address fails the check. One with only the Claude co-author line passes.

**Acceptance Scenarios**:

1. **Given** a message with a personal-looking address, **When** the message check runs, **Then** it fails.
2. **Given** a message with a name from the deny list, **When** the message check runs, **Then** it fails.
3. **Given** a message whose only address is `noreply@anthropic.com`, **When** the message check runs, **Then** it passes.
4. **Given** a message line that starts with "#", **When** the message check runs, **Then** that line is scanned too, because git keeps such lines in a message given with `-m` or `-F` (changed after the first review).

---

### Edge Cases

- The identity check reads the address, and any address written in the name, but does not check the name against the deny list, so a name on the deny list that is also the owner's GitHub user name cannot block every commit (fifth review).
- A machine without the hooks turned on gets neither check (AGENTS.md: the owner turns on `core.hooksPath`).
- The names list is git-ignored. A linked worktree reads the main checkout's list. A machine with no list anywhere checks no names, and every mode that reads the list (`--staged`, `--all`, `--message`, `--last-commit` and, since spec 015, `--push`) says so in one line (FR-007).
- In editor mode, commit-msg gets the message before git strips its template, and every line is scanned, git's own lines too. So an editor commit can be refused for git's lines: the "# Author:" line when the author name is on the deny list, the branch name or a staged or untracked path that holds a deny-listed name or an address, or with `git commit -v` the staged diff. Such a commit then needs `-m` or `-F`. This fails closed on purpose: the exceptions tried in the third and fourth reviews let text through that git keeps, for example with `-F`, a cleanup of whitespace or verbatim, or an editor without `-v` (fifth review).
- A comment-stripping reading can join two lines that git keeps, when the commit uses another cleanup mode, so a name can be refused although the stored message does not hold it whole. This false refusal fails closed (FR-012).
- Git for Windows runs hooks in an MSYS sh, which rewrites an environment value that starts with "/" before Python sees it, so a comment setting from `GIT_CONFIG_COUNT` and `GIT_CONFIG_VALUE_n`, or a `GIT_CONFIG_GLOBAL` path, reached the check changed and a name split by a "/" line got through. `.githooks/commit-msg` sets `MSYS_NO_PATHCONV=1`, so ordinary values reach the check unchanged (PR #235, twenty-seventh review). MSYS still always rewrites `HOME`, `PATH`, `TMP`, `TEMP`, `TMPDIR`, `SHELL` and `LD_LIBRARY_PATH`. Git reads its settings only through `HOME`, and in a hook git puts its own folder first in `PATH`, so the check runs the same git. A `HOME` set outside Git Bash to a path from the drive root reaches the check as a folder inside the Git for Windows folder, so the hook refuses a `HOME` that `cygpath -w` maps into that folder, also a Windows `HOME` inside it, which sh shows the same way. A Windows `HOME` outside it, also one under the temp folder or a UNC path, maps to itself and passes. An empty `HOME` makes git read the drive root's config while sh hands the check a folder named "=", so it is refused, also a `HOME` whose last folder is really named "=", which sh shows the same way, and so is a `HOME` that `cygpath` cannot read. A `HOME` set outside Git Bash to another MSYS path, such as "/c/...", "/tmp/..." or "/proc/cygdrive/c/...", still differs, a known limit (PR #235, thirtieth to thirty-fourth reviews). The owner chose to stop patching these Windows cases ("hand it over", 8 Dec 2026). `.githooks/pre-push` now checks the stored commits before a push (`specs/015-pre-push-message-scan`), so such a commit is caught before it leaves the computer, though not when it is made.
- The `GIT_CONFIG` environment variable changes only the `git config` command, which then reads only the file it names, while `git commit` keeps the repository's settings. So the check missed `auto` and the commit encoding when it was set. The check's `git config` calls now run without it, and `git stripspace` does not read it (PR #235, twenty-eighth and twenty-ninth reviews).
- Commands other than `git commit` and `git merge`, such as `git cherry-pick`, `git revert`, `git am` and most rebases, run neither hook, so the commits they make are not checked when they are made (since spec 015, `.githooks/pre-push` checks their messages, header lines and addresses, not their files, before a push). A reword in `git rebase -i` runs both hooks (fourth review). `--last-commit` checks a commit after it is made (FR-006).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: `scripts/check_secrets.py --identity` MUST check the author and committer addresses that git would use, and any address written in their names, with the same email rule as files, and fail if one is not allowed.
- **FR-002**: `scripts/check_secrets.py --message FILE` MUST check every line of a commit message with the same email and name rules as files, git's own editor-mode lines included (Edge Cases).
- **FR-003**: The pre-commit hook MUST run the identity check. A new `commit-msg` hook MUST run the message check and the identity check, because a merge runs commit-msg but not pre-commit.
- **FR-004**: The checks MUST NOT print the address, the name or the text they found, only its kind.
- **FR-005**: The tests of new behaviour for FR-001 to FR-012 MUST fail first, in a commit with test files only. Tests added later for behaviour that already works may come with other changes.
- **FR-006**: `scripts/check_secrets.py --last-commit` MUST check the commit already made at HEAD (its addresses and its message), for a folder without the hooks, and `docs/BEFORE_PUBLISHING.md` MUST run it on the public copy (added after the first review).
- **FR-007**: The names list MUST also be found from a linked worktree, which has no git-ignored files of its own: from the main checkout's `config/names_denylist.txt`. A mode that finds no names list MUST say so, without failing (added after the final audit of main, 7 Dec 2026).
- **FR-008**: A deny-listed name MUST be found when whitespace splits it, such as a line break, two spaces or a tab, in a commit message and in a file, because both use the same scan (final audit).
- **FR-009**: The test-dummy exemption (`pragma: allowlist secret`) MUST NOT apply to a commit message (final audit).
- **FR-010**: Tests MUST run the real `.githooks/commit-msg` and the identity step of `.githooks/pre-commit`, so that they fail when a hook stops refusing (final audit).
- **FR-011**: A missing message file, an identity git cannot give, or a names list that cannot be read or is not UTF-8 (`--message`, PR #235, twenty-fifth and twenty-sixth reviews) MUST give a plain message and fail, not a Python traceback (final audit).
- **FR-012**: A deny-listed name or a disallowed address MUST also be found in a commit message when the cleanup git does after commit-msg joins it. The message check asks git itself for the cleaned message with `git stripspace`, so the comment strings, `core.commentChar`, `core.commentString` and the trimming are git's own. Because the hook cannot know which cleanup mode the commit uses, it scans the message as written and git's comment-stripping cleanup (git's whitespace-only cleanup only trims line ends and blank lines, which the scan ignores in a UTF-8 message), and when `core.commentChar` or `core.commentString` reads `auto` (without case) also one comment-stripping cleanup for each character `auto` may pick ("# ; @ ! $ % ^ & | :"). The comment-stripping cleanup with git's own setting always runs, so the key set last wins, as in git. Every finding in the message as written is reported, then the first of a kind that only a cleaned message shows. Bytes that are not valid UTF-8 are read as git stores them when `i18n.commitEncoding` is not set or is "utf-8" or "utf8" (without case). A commit whose `i18n.commitEncoding` is set to anything else, an empty value included, or cannot be read is refused, because the check reads only UTF-8 messages (PR #235, rebuilt on `git stripspace` after the nineteenth review). If `git stripspace` cannot run, the commit is refused with a plain message (FR-011).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A personal-looking author or committer address fails the identity check, and the two allowed kinds pass.
- **SC-002**: A personal-looking address or a deny-listed name in a message fails the message check, and a message with only the co-author line passes.
- **SC-003**: No model call, no cost, no AWS change. The full test suite passes.
- **SC-004**: `--last-commit` fails on a commit whose author address, committer address or message is not allowed, and passes on one with only allowed addresses.
- **SC-005**: In a linked worktree, a message with a deny-listed name is refused. A name split by a line break, two spaces or a tab is refused, and so is one split by a comment line that git strips (FR-012). A commit whose `i18n.commitEncoding` is not UTF-8 is refused with a plain message (FR-012). An address on a line ending in the test-dummy exemption is refused in a message. When the message step or the identity step of commit-msg, or the staged scan or the identity step of pre-commit, stops refusing, a test fails. Pre-commit's gitleaks step, its red-commit question and its test run are stand-ins in these tests.

## Assumptions

- The email rule is the one `check_secrets.py` already uses for files (reserved test domains, GitHub noreply addresses, `noreply@anthropic.com`).
- The owner's checkout already has `core.hooksPath` set, so the new hook works there at once.
