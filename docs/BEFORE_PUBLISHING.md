# Before the project goes public

This list holds everything that earlier checks left for that day. The owner does the account steps, one at a time, with Claude's help. The button names are from memory and were not checked on screen yet.

**Why a fresh copy.** The private working repository stays private. More than 100 of its GitHub logs show a configuration value that should not be public, and some old commit messages hold wording that must not be public (checked on 5 Dec 2026). A new repository with today's files has no old commits, pull requests or logs.

**First, the bug hunt** (the owner's decision, 7 Dec 2026, D126). Claude runs `speckit-converge` on M2 and M3, the stages that have a spec, a plan and a tasks file. The later change in `specs/008-ci-minutes/` has them too, and converge already ran on it before its review (PR #219). For the stages with a spec and plan but no tasks file, and for the two later stages with written rules instead, it runs the same requirement-by-requirement assessment against what they have, because the installed command stops when a file is missing. Fresh reviewers then read the whole project, each with one view: code, guards and security, and claims against data. Every finding is fixed with a failing test first, and checked again. In the event, the larger findings were fixed that way (PR #228 and PR #229), apart from one review fix in PR #228 made without a failing test first (BUILD_LOG, 7 Dec, 21:22). The owner's "yes" to Claude's order of the work (7 Dec 2026) made the smaller ones stated limits in `docs/LIMITS.md` (PR #230), together with the text fixes that PR #230 lists in its Change section (a page line, "before tuning" labels on older results in the README and in `docs/EVALUATION.md`, and a README row for the 146 older questions on the tuned search).

## Decisions first

1. Publish a fresh copy, as suggested above? Its name is **supplier-risk-demo** (the owner, 5 Dec 2026), because a name about investing would draw investors.
2. Show the old pull requests? Claude can write them as plain text pages, so a reader sees how mistakes were found and fixed. Each page is searched for secrets, and for wording that must not be public.
3. Publish the hidden test questions of the finished tests (M5, M6, M7 and M8)? Without them, a reader cannot check those results. For each set, the owner's own commit removes its folder from `.gitignore`, and for M6, M7 and M8 also its folder blocks from `.claude/settings.json`. The M5 blocks are already gone (the owner's commit of 1 Dec 2026).
4. Keep `docs/EXPLAIN_ALOUD.md`, a sheet of short answers for talking about the project?
5. One old line in `BUILD_LOG.md` (30 Nov, "README rewrite") names a kind of reader. Change it in the copy?

## Make the copy safe

6. Replace the AWS key of this computer and the access code of the live demo. Then an old one that slipped through opens nothing.
7. Claude makes the folder for the copy, without links to old pull requests, and commits it there once. The local list of names (`config/names_denylist.txt`) is copied into the copy's `config/` folder, so step 9 also finds names. Git ignores it there too, so it is never committed. Claude corrects the lines in `AGENTS.md` that say the repository is private. In the copy, the README's title becomes `# supplier-risk-demo`, with the warning box still right under it, and the sentence that explains the old name, and the tests that hold both, change to match.
8. The owner runs the letter-by-letter search on the copy, and pastes the account number and the codes when asked (they stay hidden):

```powershell
.venv\Scripts\python.exe scripts\find_my_secrets.py --ask --repo C:\path\to\the\copy
```

9. Claude first checks that the names list is in the copy (`Test-Path config\names_denylist.txt` prints True), because without it the scan checks no names and only prints a notice. Then Claude runs gitleaks on the copy, and the copy's own `scripts/check_secrets.py` (the script checks the folder it sits in) with `--all` and with `--last-commit`, which checks the copy's one commit: its author and committer addresses and its message. The copy's folder has no hooks turned on, so this check stands in for them.
10. Anything found, or anything the search says it could not read, stops the publishing.

## Publish

11. On GitHub, press **"New"** and then **"New repository"** (from memory), choose **"Private"**, and press **"Create repository"**. Then you upload the copy as one commit, with the exact commands that Claude gives. The first push goes to `main`, and agents never push to `main`.
12. Run step 8 again on what is really on GitHub. Download it into a new folder first: on the repository page press **"Code"**, then **"Download ZIP"** (from memory), and unpack it.
13. Give the GitHub program on this computer only the rights it needs (security review 2, finding 1). Claude gives the exact command, and you run it.
14. Make the new repository public: **"Settings"**, **"General"**, then at the bottom **"Change visibility"** and **"Change to public"** (from memory).
15. Right after that, in **"Settings"**, open **"Advanced Security"** (from memory) and press **"Enable"** next to **"Secret Protection"** and next to **"Push protection"** (from memory). Then in **"Settings"**, **"Rules"**, **"Rulesets"**, press **"New ruleset"**, then **"New branch ruleset"** (from memory). Give it a name, set **"Enforcement status"** to **"Active"**, under **"Target branches"** press **"Add target"** and **"Include default branch"**, tick **"Require a pull request before merging"**, and press **"Create"** (all from memory). On the free plan, GitHub offers these for public repositories only.

## Afterwards

16. The deployed AWS role trusts only the original private repository until the owner applies the change. The owner chose to move image builds to supplier-risk-demo ("Move to new repo", 9 Dec 2026, D136). Follow "Move the image builds to supplier-risk-demo" in `deploy/OWNER_STEPS.md`.
17. Keep a second copy of the database file `filings.dump` somewhere safe. The known copies are on the laptop and in AWS, and the AWS account ends on 15 Apr 2027.
