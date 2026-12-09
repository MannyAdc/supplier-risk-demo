# Quickstart: check that drafts cost no minutes

1. **Locally, before any push**: `.venv\Scripts\python.exe -m pytest -q tests/test_ci_workflow.py`. The tests parse both workflow files and pass only with the new conditions (FR-007).
2. **The pull request of this change itself**: open it as a draft and push its commits. On GitHub, every job of both workflows shows as skipped: `gh pr view N --json statusCheckRollup` lists each check as `SKIPPED` (SC-001).
3. **Mark it ready**: the tests and scans, the image build and the text check each run once (SC-002). Read them with `gh pr view N --json statusCheckRollup`.
4. **Billing check**: the skipped jobs of step 2 show the conclusion "skipped". Their start and end times lie within seconds of each other, sometimes in the wrong order, so they are not runner time and prove nothing either way. The check is the owner's Actions budget page: its spend does not grow from draft activity (research R3).
5. **After the owner's merge**: main's run starts every job, and the image push keeps its gate (SC-003).
