# The secret filter gitleaks, as in voc-demo (5 Dec 2026)

**Decision.** The owner asked why this project lacked the filter of their earlier project, and chose to set it up here ("Only this project"). It runs before every commit and on the whole history on GitHub.

- **Added for this project:** a rule for AWS account numbers, a scan of the newest log of `main`, and blocks on the easy ways for Claude to open secret files (`.claude/settings.json`). The blocks match command text only, so they are no full protection.
- **Excluded:** 15 false alarms, as exact cases (file fingerprints and a made-up test key).
- **First result [tested]:** no finding in the whole history. The new rule found the account number in the newest log from before the fix.
