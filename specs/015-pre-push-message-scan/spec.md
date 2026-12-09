# Feature Specification: Scan the stored commits before a push

**Feature Branch**: `feat/pre-push-message-scan`

**Created**: 2026-12-08

**Status**: Draft

**Input**: The owner's words in chat, 8 Dec 2026: "Yes, start it" (to Claude's question "Start the pre-push check PR after you merge #239?"), after the owner stopped PR #235's review loop ("it is enough", then "hand it over").

## Background

The commit-msg hook checks a commit message before git stores it, so it has to predict what git will store: git's comment cleanup and the settings git reads. On Windows, Git for Windows runs hooks through an MSYS shell that rewrites some environment values, so the hook's view can differ from git's. PR #235 closed three such routes and left a known limit in spec 012's Edge Cases: a `HOME` set outside Git Bash to an MSYS path, such as "/c/...", "/tmp/..." or "/proc/cygdrive/c/...", can let a deny-listed name or a personal address into a stored commit message. Instead of predicting, a check before a push can read what git really stored.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A push with a bad stored commit is refused (Priority: P1)

Before a push, the pre-push hook reads every commit the push would send that the destination does not already have. For each one it checks the stored message and the author's and committer's addresses (also an address written in the name field) with the rules of `--last-commit`. If any commit has a problem, the push is refused with one plain line per problem, naming the commit by its short ID and the kind of problem, never the text.

**Why this priority**: it closes the known limit of spec 012 without predicting git, because it reads the stored result.

**Independent Test**: in a throwaway repository, a commit made with `--no-verify` whose message holds a deny-listed name, or whose author address is personal, makes the real pre-push hook refuse with the commit's short ID and the kind of problem.

**Acceptance Scenarios**:

1. **Given** a commit the destination does not have, whose stored message holds a deny-listed name (also split by a line break), a disallowed address or a key, **When** the hook runs for a push of it, **Then** it refuses and names the commit and the kind.
2. **Given** such a commit whose author or committer address, or an address in the name field, is not allowed, **When** the hook runs, **Then** it refuses and names the commit and "author" or "committer".
3. **Given** a commit stored with an `i18n.commitEncoding` other than UTF-8, with a NUL byte anywhere in it, with a key or a disallowed address in any header line (a second author line, an extra parent line, a signature's comment, a merged tag, a tool's own header), or with a deny-listed name in any header line other than the author and committer lines or split between such a line and the message, **When** the hook runs, **Then** it refuses the commit, as the commit-msg hook refuses such an encoding, because git does not convert every encoding (UTF-7), reads a message or a header line only up to a NUL byte (UTF-16), and shows only one author and one committer. A name in a message git converts is still named.

### User Story 2 - A clean push still passes (Priority: P1)

A push of clean commits passes: a new branch, an update of a branch, and a branch with merges of main.

**Why this priority**: the check must not stop normal work.

**Independent Test**: in a throwaway repository with a remote, the real hook passes a new branch, an update and a branch that merged main, all with clean commits, and refuses a push to main and a branch deletion as before.

**Acceptance Scenarios**:

1. **Given** clean commits, **When** the hook runs for a new branch or an update, **Then** it passes.
2. **Given** a branch that merged main, **When** the hook runs, **Then** the commits that came from main and are already at the destination are not scanned again.
3. **Given** a push to main or a branch deletion, **When** the hook runs, **Then** it refuses as before.

### Edge Cases

- If git cannot read the destination's refs (it cannot be reached) or the commits, the push is refused with a plain line, so the check fails closed. A commit the destination has that is not in the local repository is skipped: the check then reads more commits, never fewer.
- No names list found: the check prints the same notice as the other modes and still checks addresses and keys.
- The check reads only stored data with fixed output settings, so the comment settings, `HOME` and the MSYS shell do not change what it reads. One exception: the hook's shell rewrites a local push URL written as a POSIX path (such as "/tmp/remote.git") before Python sees it, so a push to such a local folder started outside Git Bash may be checked against another folder or refused. A GitHub URL is not changed.
- A refused commit stays in the local branch. The owner rewrites or removes it before the next push. The check does not change any commit.
- A pushed annotated tag's own message and its tagger's address are not checked, only the commits the push sends. The `mergetag` header that a merge of a signed tag stores is checked, like every header line.
- A tool's own header without personal data, such as Jujutsu's `change-id`, passes.
- The check asks the destination what it has (`git ls-remote` on the URL git pushes to, one network call per push URL), so remote-tracking refs, fetch refspecs, push URLs and remote names do not change what it skips. git runs the hook once for each push URL. A push URL that an `insteadOf` rule would rewrite for `ls-remote`, so that it would list another place such as a mirror, is refused. So is every push of a common setup that fetches over https and pushes over ssh with an `insteadOf` and a `pushInsteadOf` rule, because `ls-remote` turns the ssh push URL back into the https one [tested, git 2.49.0, 9 Dec 2026].
- A push to an empty destination, such as a new repository, checks the whole history. That takes long (15 minutes for about 1,700 commits of this repository [tested by PR #244's first review]) and fails closed if an old commit has a problem. GitHub's own merge address (`noreply@github.com`) is allowed, so its merge commits pass.
- Notes, tags that point at a tree or a blob, and the files of a commit made without the pre-commit hook are not checked.
- In a linked worktree without its own `.venv`, the hook falls back to `python3` and refuses the push when that does not work, as the commit-msg hook does.
- Pushes that do not run this checkout's hooks are not covered: the GitHub website, `--no-verify`, or a checkout where the owner has not turned the hooks on.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: `scripts/check_secrets.py --push URL` reads the lines git gives the pre-push hook ("<local ref> <local sha> <remote ref> <remote sha>") from its input as UTF-8 bytes, with the fields split only at ASCII spaces and read from the right, because a source such as "feat@{0 seconds ago}" holds spaces and a branch name may hold other white space. A line with fewer than 4 fields is refused. For each line whose local sha is not all zeros, it checks every commit reachable from the local sha that is not reachable from the remote sha (when that is not all zeros) or from any ref that `git ls-remote URL` lists, URL being the push URL git gives the hook. A commit fetched from elsewhere is checked when the destination does not have it.
- **FR-002**: For each such commit it applies the checks of `--last-commit`: the author's and committer's addresses (also an address written in the name field; the names list is not applied to the name fields, as in spec 012), and the stored message with the rules for files, without the test-dummy exemption. The message is read in UTF-8. A commit stored with an encoding other than UTF-8 or with a NUL byte anywhere in it is refused. In every author and committer line, however many there are, each address the search finds must be allowed and no key may appear (the stored author and committer addresses git shows are also checked whole), and every other header line is checked with the rules for files, without the test-dummy exemption, because git shows only one author and one committer and no other header. Those other header lines and the message are also checked for names as one text, so a name split between them is found. `--last-commit` reads the commit at HEAD the same way.
- **FR-003**: Each problem is printed as one plain line with the commit's short ID and the kind of problem, never the address, the name or the text. The exit code is 1 when any problem is found.
- **FR-004**: If git cannot list or read the commits, the check prints a plain line and exits 1.
- **FR-005**: `.githooks/pre-push` keeps its refusals of a push to main and of a branch deletion, and runs `check_secrets.py --push "$2"` (the URL of this push) with the same input, finding Python as the commit-msg hook does.
- **FR-006**: AGENTS.md (the guard list and the commit author item), the script's docstring and spec 012's Edge Cases say what the check does and what it does not cover.
- **FR-007**: New behaviour gets a failing test first, in a commit with test files only.

### Key Entities

- **Pushed commit**: a commit the push would send that the destination does not already have. Its stored message, author and committer are checked.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The tests of User Story 1 fail on main and pass after the change.
- **SC-002**: A commit that the thirty-fourth review of PR #235 stored with a deny-listed name, through a `HOME` of "/proc/cygdrive/c/...", is refused by the pre-push hook.
- **SC-003**: The full test suite passes, and this pull request's own pushes pass the new hook.

## Assumptions

- No paid call and no AWS change. Claude's rough guess, not checked: about 2 to 3 hours with the review loop. It is part of the bug hunt before publishing. That the bug hunt's time covers it is Claude's reading, left for the owner to confirm, as for PR #232.
- The commit-msg hook stays as an early warning. Its known limits in spec 012 stay true for the moment a commit is made.
