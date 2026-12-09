<!-- AGENTS.md, "What a pull request must be". The pr-text check fails until every section has real content. -->

<!-- One line: the one change this pull request makes. -->

## Problem
<!-- What is wrong or missing, and how it was found. -->

## Evidence
<!-- Why the cause is real, before the build: a probe, a measurement or an official page, tagged [read], [tested] or [inference]. For an approval or other owner's decision: the owner's words in chat, with the date. -->

## Change
<!-- What changed, and why this design. -->

## Tests
<!-- The red commit by its SHA: which test failed before the change, and why. Then the green commit. Or "No new behaviour" for a change to text or data only. The pr-text check reads the commits. -->

## Limits
<!-- What this does not show or does not fix. -->

## Audits
<!-- Needed before the pull request is marked ready. One line for each audit by a fresh reviewer, with the audited commit:
- Audit 1 (abc1234): 3 mistakes, fixed
Before each push or edit of the pull request text, the agent checks every changed line against its source, and what is missing, and posts that self-check in the chat (AGENTS.md). The last two must find 0 mistakes in the final version, however many rounds that takes. A "- Left for the owner: ..." line may name a point for the owner, but it does not end the loop. -->
