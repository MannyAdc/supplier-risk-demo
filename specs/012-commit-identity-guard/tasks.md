# Tasks: No personal address or name in a commit's identity or message

**Input**: `specs/012-commit-identity-guard/` (spec.md, plan.md)

**Tests**: requested (FR-005). Tests of new behaviour come first, in a commit with test files only.

**Estimate**: about 1 hour with the review loop for Phases 1 to 4 (Claude's rough guess, not checked), part of the owner's 5 hours of 7 Dec 2026. Phases 5 to 10 (the review fixes of PR #229, 7 Dec 2026, inside those 5 hours) add 1.1 hours by their task lines (rough guesses, not checked). Phases 11 to 17 add about 10.5 hours by their task lines (rough guesses, not checked).

## Phase 1: Setup

- [x] T001 Spec and plan in `specs/012-commit-identity-guard/` (Spec Kit) - 0.1 h
- [x] T002 Check the spec, plan and tasks against each other (the `speckit-analyze` pass) - 0.05 h (first checked by hand; after the first review the installed command ran and found 5 small gaps between the spec files, all fixed)

## Phase 2: Foundational (the failing tests)

- [x] T003 In `tests/test_check_secrets.py`: `identity_problems` on a throwaway repository with a personal-looking author or committer address reports "author email address" or "committer email address", and with an example.com or GitHub noreply address reports nothing (FR-001, SC-001); `message_problems` fails a personal-looking address and a deny-listed name, passes a message with only the Claude co-author line, and skips "#" lines (FR-002, SC-002); `main` with `--identity` and `--message FILE` prints only the kind (FR-004); `.githooks/pre-commit` runs `--identity` and `.githooks/commit-msg` runs `--message "$1"` (FR-003) - 0.2 h (T010 replaced the skip of "#" lines: every line is scanned)
- [x] T004 Run them on today's code: they fail. Commit the test file alone (red) - 0.05 h (red commit 9511c29: 4 failed, 12 passed)

## Phase 3: User Stories 1 and 2 (P1)

- [x] T005 [US1] [US2] `scripts/check_secrets.py`: `email_allowed`, `identity_problems`, `message_problems`, and the two modes in `main` and the docstring - 0.15 h
- [x] T006 [US1] [US2] `.githooks/pre-commit` runs `--identity`; new `.githooks/commit-msg` runs `--message "$1"` - 0.1 h
- [x] T007 AGENTS.md names both checks where it lists the local guards - 0.05 h

## Phase 4: Polish

- [x] T008 Run `speckit-converge` and do what it appends - 0.05 h (first checked by hand, not with the installed command; run again with the installed command after the first review, see Phase 6)
- [x] T009 Local checks, a draft pull request, the review loop (a BUILD_LOG row for each review's mistakes), ready, every check read - 0.25 h (done: 5 review rounds, every check passed, merged as PR #229 on 7 Dec 2026)

## Phase 5: Review fixes

- [x] T010 From the first review, red first (commit 6f051fd: 3 failed, 15 passed): every message line is scanned; `commit-msg` also runs `--identity`; `--last-commit` checks the commit at HEAD and `docs/BEFORE_PUBLISHING.md` step 9 runs it; a test holds `--identity`'s output to the kind only; AGENTS.md, the spec (FR-002 to FR-006) and the plan follow (FR-002, FR-003, FR-004, FR-006) - 0.3 h

## Phase 6: Convergence

- [x] T011 State in the spec's edge cases that cherry-pick and rebase run neither hook, per spec: Edge Cases (partial)

## Phase 7: Second review fixes

- [x] T012 From the second review, red first (commit 9546a68: 2 failed, 18 passed): `--last-commit` says "there is no commit yet" in an empty folder and words its message in plain English; the `--identity` output test runs on a real repository; the `--last-commit` lists are checked exactly; AGENTS.md, the spec, the constitution and the README name the third hook and every command that runs neither hook (FR-004, FR-006) - 0.2 h

## Phase 8: Third review fixes

- [x] T013 From the third review, red first (commit 0ba9036: 1 failed, 21 passed): on git's "# Author:" and "# Committer:" lines only the address is checked, and the staged diff after the scissors line is left out; a test that `--message` and `--last-commit` read the names list; AGENTS.md, the plan, the spec and the hook comment name every unchecked command and the editor-mode lines (FR-002) - 0.2 h

## Phase 9: Fourth review fixes

- [x] T014 From the fourth review, red first (commit 995873b: 2 failed, 22 passed): only git's exact author line form is treated apart; `--last-commit` scans every line of the stored message; the spec states that git's other template lines are still scanned; the docs say most rebases, not every rebase, run neither hook; `docs/BEFORE_PUBLISHING.md` step 9 runs the copy's own script (FR-002, FR-006) - 0.2 h

## Phase 10: Fifth review fixes

- [x] T015 From the fifth review, red first (commit b50fcc0: 2 failed, 23 passed): the editor-mode exceptions of T013 and T014 are removed, so every message line is scanned and the check fails closed; an address in the author or committer name is found by `--identity` and `--last-commit`; the spec, the plan and AGENTS.md say an editor commit refused for git's own lines needs `-m` or `-F` (FR-001, FR-002) - 0.2 h

## Phase 11: The final audit of main (7 Dec 2026)

- [x] T016 In `tests/test_check_secrets.py`: the names list is found from a linked worktree, and a missing list is reported (FR-007); a name split by a line break, two spaces or a tab is found (FR-008); the exemption does not apply to a message (FR-009); `sh .githooks/commit-msg` refuses a message with an address or a name and a personal committer address, and `.githooks/pre-commit`'s identity step refuses a personal author (FR-010); a missing message file and a failed `git var` give a plain line (FR-011). Run them on today's code, commit them alone (red) - 0.3 h (red commit 00ace8e: 6 failed, 26 passed)
- [x] T017 `scripts/check_secrets.py`: `names_file`, the collapsed name match, `allow_pragma`, the plain errors; the spec's Edge Cases and AGENTS.md where they describe the checks - 0.3 h (each hook test also fails when its hook stops refusing: checked by breaking the message step, the commit-msg identity step and the pre-commit identity step, one at a time, then restoring)
- [x] T018 Run `speckit-analyze` and `speckit-converge` with the installed commands and do what they find - 0.1 h (analyze: 2 small findings, fixed before the build; converge: 1, T020)
- [x] T019 Local checks, a draft pull request, the review loop, ready, every check read - 0.3 h (done: merged as PR #232 on 8 Dec 2026, after 5 review rounds, the limit then. PR #233 removes the limit)

## Phase 12: Convergence

- [x] T020 State in the spec's Edge Cases how the names list is found from a linked worktree and what a machine with no list gets, per T017 (partial)

## Phase 13: First review fixes of Phase 11

- [x] T021 From PR #232's first review, red first (commit b54cc6e: 1 failed, 33 passed): a name match does not bridge a line the exemption skips; a test runs `--message` from a linked worktree end to end; the pre-commit hook test also stages a file with an address; SC-005, the spec's Edge Cases, AGENTS.md, the script's docstring and `docs/BEFORE_PUBLISHING.md` say exactly which modes print the notice, which hook steps the tests cover, and that a message gets no exemption (FR-007, FR-008, FR-009, FR-010) - 0.2 h

## Phase 14: Second review fixes of Phase 11

- [x] T022 From PR #232's second review: tests run `--all` and `--last-commit` from a linked worktree (`--staged` shares their line) and check that `--last-commit` gives a message no exemption, each checked by breaking its line; the Dependencies line and AGENTS.md's sentence on the names list are corrected (FR-007, FR-009) - 0.1 h

## Phase 15: Fourth review fixes of Phase 11

- [x] T023 From PR #232's fourth review: a test checks the notice in `--all` and `--last-commit` with no names list (FR-007), and `_name_lines` joins its text once, so long files stay fast - 0.1 h

## Phase 16: Continued review of main (8 Dec 2026)

- [x] T024 In `tests/test_check_secrets.py`, red first: a name split by a "#" line, by a ";" line and by a `core.commentChar` from git config is found, a "#" inside a line is no comment line, and the real commit-msg hook refuses the "#" case (FR-012) - 0.2 h
- [x] T025 `scripts/check_secrets.py`: `message_problems` scans the text again without comment lines, and `main` reads `core.commentChar` and `core.commentString` (FR-012). AGENTS.md and the docstring say so - 0.3 h
- [x] T026 `speckit-converge`, local checks, a draft pull request, and the review loop until two clean reviews in a row - 0.5 h (done in part, together with T045 in PR #235, merged on 8 Dec 2026: the review loop stopped before two clean reviews in a row, see T045)
- [x] T027 From PR #235's first review, red first (commit c89ab1d: 2 failed, 40 passed): a comment line ends only at a line feed, a config value keeps its spaces, and `core.commentString` is tested too (FR-012) - 0.2 h
- [x] T028 From PR #235's second review, red first (commit 640f451: 2 failed, 42 passed): both scans of a message count lines by line feeds, so one name is reported once and a break on an earlier line does not shift the dropped line, and `--message` reads raw UTF-8, so a NUL in a comment line or a leading FF FE no longer hides the message (FR-012) - 0.2 h
- [x] T029 From PR #235's third review, red first (commit e10dd19: 2 failed, 44 passed): `--message` reads a byte that is not valid UTF-8 as git stores it, as its Latin-1 character, and finds comment lines on the bytes, so a Latin-1 name and a comment string that is not valid UTF-8 on its own behave as in git (FR-012) - 0.2 h
- [x] T030 From PR #235's fourth review, red first (commit 0283fef: 3 failed, 47 passed): a test pins every comment character "auto" may pick, "auto" is read without case, the noncharacters are read as git stores them, and `--message` reads the `i18n.commitEncoding` set in git config (FR-012) - 0.2 h
- [x] T031 From PR #235's fifth review, red first (commit 3984ff3: 4 failed, 53 passed): `--message` scans the default reading as well as a set commit encoding, so an ASCII name under UTF-16 or cp037 is found, a codec that refuses errors="replace" gives no traceback, and a commit encoding of UTF-8 is tested (FR-011, FR-012) - 0.2 h
- [x] T032 From PR #235's sixth review, red first (commit 384b303: 1 failed, 58 passed): in the commit encoding reading, comment lines are found on the bytes when the line feeds agree, so a "§" comment line no longer keeps a Shift_JIS name apart, and tests cover an encoding name Python does not know and every kind of noncharacter (FR-012). After the seventh review, a test with ISO-2022-JP covers the other branch, where the reading's line feeds do not agree; it was added after the code, as FR-005 allows. After the eighth review, two more cases (a Shift_JIS one and an ISO-2022-JP one) fail when the check on line feeds is forced either way - 0.2 h
- [x] T033 From PR #235's ninth review, red first (commit 934122f: 2 failed, 62 passed): in the commit encoding reading, the comment lines are removed from the bytes before the rest is read, as git does, so a "#" line that switches ISO-2022-JP's mode no longer hides a name. This replaces T032's check on line feeds (FR-012) - 0.2 h
- [x] T034 From PR #235's tenth review: a test with a Shift_JIS name on a kept "#" line covers the scan of the whole message in the commit encoding, and the comments and a test name say what the code does after T033 (FR-012) - 0.1 h (since T040, which removed that scan, the readings for the other comment strings cover this test)
- [x] T035 From PR #235's eleventh and thirteenth reviews, red first (commit 2dd23f6: 1 failed, 65 passed): a name found in the commit encoding reading is printed once, also when git's default reading found it, and the eighth review's test checks the reported line (FR-012) - 0.2 h
- [x] T036 From PR #235's fourteenth review, red first (commit 7838610: 2 failed, 67 passed): the commit encoding reading trims trailing whitespace from the kept lines, as git does in editor mode, so an HZ-GB-2312 name joined by "~" is found, and it reports a name once, only when the default reading found none (FR-012) - 0.2 h
- [x] T037 From PR #235's fifteenth review, red first (commit bf00a00: 2 failed, 71 passed): the trim takes only spaces, tabs and carriage returns, as git does, and the test tries each, and a form feed and a vertical tab, which git keeps (FR-012) - 0.1 h
- [x] T038 From PR #235's sixteenth review, red first (commit 744a569: 2 failed, 73 passed): the commit encoding branch also reads the message with every line kept but trimmed, so an HZ-GB-2312 name joined by "~" on a line git keeps ("@", or "#" with --cleanup=whitespace) is found (FR-012) - 0.1 h
- [x] T039 From PR #235's seventeenth review, red first (commit 4635aff: 3 failed, 76 passed; its Shift_JIS case also had a test-data mistake, corrected in the next commit): the second scan and the commit encoding reading try each comment string on its own, as git uses one, so a kept ";" or "@" line that holds half of a name no longer hides it (FR-012) - 0.2 h
- [x] T040 From PR #235's eighteenth review, red first (commit 4b89b5a: 1 failed, 79 passed): the commit encoding readings run every rule, so an HZ-GB-2312 address joined across a stripped "#" line is found, each kind of finding is reported once, and the separate whole-message readings are removed, because the reading for each comment string keeps the other lines, trimmed (FR-012) - 0.2 h
- [x] T041 From PR #235's nineteenth review: a test covers the commit encoding reading for every comment character (it fails when those readings are cut to "#" and ";", checked, then restored), and plan item 10 describes the code as it is now (FR-012) - 0.1 h

## Phase 17: Rebuilt on git stripspace (8 Dec 2026, the owner's choice)

- [x] T042 In `tests/test_check_secrets.py`, red first: a commit whose `i18n.commitEncoding` is not UTF-8 is refused with a plain message, and one that cannot be cleaned is refused. The tests of the hand-made readings become tests of the readings from `git stripspace` (FR-012) - 0.4 h
- [x] T043 `scripts/check_secrets.py`: `cleaned_messages` with `git stripspace`, `message_problems` over its readings, the commit encoding refusal, and the hand-made readings removed (FR-012) - 0.5 h (red commit 0a71ea4: 14 failed, 79 passed. git's whitespace-only cleanup is not read on its own, because no test needed it: for a UTF-8 message it only trims line ends and blank lines, which the scan ignores)
- [x] T044 AGENTS.md, the docstring, the spec and the PR text say what the check does now (FR-012) - 0.2 h
- [x] T045 `speckit-analyze` before the build, `speckit-converge` after it, and the review loop until two clean reviews in a row - 1.0 h (done in part: `speckit-analyze` found 2 gaps, fixed, and `speckit-converge` found none. The review loop stopped after 34 reviews, before two clean ones in a row, by the owner's choice ("it is enough", then "hand it over", 8 Dec 2026), so its `pr-text` check failed on that rule when it merged. Merged as PR #235 on 8 Dec 2026, with its last review's finding named in the spec's Edge Cases as a known limit)
- [x] T046 From PR #235's twentieth review, red first (commit 2c0bd6d: 4 failed, 126 passed. Commit 248228b: its 2 new tests failed on the old code): the comment-stripping cleanup with git's own setting always runs, so `auto` set before `core.commentString=//` no longer hides a "//" line. Only "utf-8" and "utf8" (without case) count as UTF-8, and an empty or unreadable `i18n.commitEncoding` is refused. Tests set `core.commentString=auto` and give a "#" line the test-dummy ending. The spec, the plan and AGENTS.md say so (FR-012) - 0.5 h
- [x] T047 From PR #235's twenty-first to twenty-third reviews: tests refuse a commit encoding with a space (" utf-8", "utf-8 "), check that without `auto` a ";" line does not join a name, and give a failing `git stripspace` a plain refusal. The comments, AGENTS.md and the PR text say that `git stripspace` keeps the comment string set before "auto", and plan.md gives the same hours as this file (FR-011, FR-012) - 0.4 h
- [x] T048 From PR #235's twenty-fourth review: a test checks that the address and key scan of a message counts lines only at line feeds, as git does (FR-012) - 0.1 h
- [x] T049 From PR #235's twenty-fifth review, red first (commit 845a7f3: 1 failed, 136 passed): `--message` gives an unreadable names list its own plain line instead of the `git stripspace` one, and a test checks the line number a cleaned reading gives after a carriage return (FR-011, FR-012) - 0.2 h
- [x] T050 From PR #235's twenty-sixth review, red first (commit fd73489: 1 failed, 1 passed of its test): the names list line also catches a list that is not UTF-8, FR-011 and plan item 10 name the refusal, the unused whitespace-only path of `_stripspace` is removed, and the commit encoding line says the value may not be readable (FR-011, FR-012) - 0.2 h
- [x] T051 From PR #235's twenty-seventh review, red first (commit c0f87d6: its hook test failed on Windows): `.githooks/commit-msg` sets `MSYS_NO_PATHCONV=1`, so a comment setting or a `GIT_CONFIG_GLOBAL` path from the environment reaches the check as git reads it. The spec's Edge Cases and plan item 10 say so (FR-012) - 0.3 h
- [x] T052 From PR #235's twenty-eighth review, red first (commit 94bac5f: 2 failed, 138 passed): `_git` in `scripts/check_secrets.py`, which makes the `git config` calls, runs git without `GIT_CONFIG`, so that variable no longer hides `core.commentChar=auto` or the commit encoding from the check. The spec's Edge Cases and plan item 10 say so (FR-012) - 0.3 h
- [x] T053 From PR #235's twenty-ninth review: the spec, the plan and T052 say that only the `git config` calls run without `GIT_CONFIG`, and that `git stripspace` does not read it (FR-012) - 0.1 h
- [x] T054 From PR #235's thirtieth review, red first (commit 86812a4: its hook test failed on Windows): `.githooks/commit-msg` refuses a `HOME` that starts with "/" but not with a drive letter, because MSYS always rewrites `HOME`. The spec's Edge Cases, plan item 10 and the PR text say so, with the known limit of a `HOME` set to "/c/..." outside Git Bash (FR-012) - 0.3 h
- [x] T055 From PR #235's thirty-first review, red first (commit 713513b: its hook test failed on Windows, then ffda6b8 quoted the ";" in the test's global config): the hook refuses only a `HOME` that `cygpath -w` maps into the Git for Windows folder, so a Windows `HOME` under the temp folder or a UNC path passes, and `PATH` is in the list of variables MSYS always rewrites. The spec, plan item 10 and the PR text say so, with the known limit of "/c/..." or "/tmp/..." (FR-012) - 0.4 h
- [x] T056 From PR #235's thirty-second review, red first (commit 514de96: its hook test failed on Windows): the hook refuses an empty `HOME`, a test covers a `HOME` that `cygpath` cannot read, and the hook comment, its refusal line, the spec, plan item 10 and the PR text say that a Windows `HOME` inside the Git for Windows folder is refused too (FR-012) - 0.3 h
- [x] T057 From PR #235's thirty-third review, red first (commit 70aa80d: its hook test failed on Windows): the empty-`HOME` refusal line also names a `HOME` whose last folder is named "=", which sh shows the same way, and the hook comment, the spec and the PR text say so (FR-011, FR-012) - 0.2 h
- [x] T058 From PR #235's thirty-fourth review: a `HOME` set outside Git Bash to "/proc/cygdrive/c/..." also differs. By the owner's choice ("hand it over", 8 Dec 2026) it is not patched: the hook comment, the spec, plan item 10 and the PR Limits name the whole group of MSYS paths as a known limit (FR-012) - 0.1 h

## Dependencies

T001 → T002 → T003 → T004 (red commit) → T005 → T006 → T007 → T008 → T010 (its own red commit first) → T011 → T012, T013, T014 and T015 (each with its own red commit first, inside T009's review loop) → T009. Then the analyze part of T018 (before the build) → T016 (red commit) → T017 → the converge part of T018 → T020 → T019, with T021, T022 and T023 inside T019's review loop. Then T024 (red commit) → T025 → T026, with T027 to T041 inside T026's review loop. Then T042 (red commit), T043 and T044, T046, T049, T050, T051, T052, T054, T055, T056 and T057 (each with its own red commits first), T047, T048, T053 and T058, inside T045.
