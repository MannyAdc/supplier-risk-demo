"""The automatic ingest on AWS is recorded as a future milestone idea, and the fixed set of 40 filings
as a choice (the owner's request, 3 Dec 2026). docs/FUTURE_IDEAS.md holds the idea, and the README and
docs/LIMITS.md state the same facts and point to it."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _section(path, heading):
    text = (ROOT / path).read_text(encoding="utf-8")
    return text.split(heading)[1].split("\n## ")[0]


def test_the_readme_states_the_choice_without_a_false_cost_claim():
    s = _section("README.md", "## Data and updates")
    assert "Nothing updates by itself." in s and "No job checks the SEC" in s     # kept as pinned
    assert "on purpose" in s and "comparable" in s
    assert "The test sets and their answer keys" in s and "hidden test sets" not in s
    assert "costs almost nothing" not in s                                       # PR #164 review 1
    assert "Some steps are checks by Claude and by the author" in s              # PR #164 review 4
    assert "docs/FUTURE_IDEAS.md" in s and "It is not built." in s


def test_limits_points_to_the_idea_and_drops_the_stale_milestone_name():
    s = _section("docs/LIMITS.md", "## Data freshness")
    assert "The test sets and their answer keys" in s
    assert "docs/FUTURE_IDEAS.md" in s and "automatic ingest on AWS" in s
    assert "possible Milestone 5" not in s                                       # PR #164 review 3


def test_future_ideas_holds_the_ingest_idea_with_its_design_points():
    s = _section("docs/FUTURE_IDEAS.md", "## Automatic ingest on AWS")
    assert "**Recorded:** 3 Dec 2026" in s and "not approved" in s
    for needle in ("EventBridge", "no webhooks", "stay under the SEC limit of 10 requests per second",
                   "AGENTS.md rule 4", "15 Apr 2027", "closes", "outside the 40 filings in this demo",
                   "hold step", "D40"):
        assert needle in s, needle
