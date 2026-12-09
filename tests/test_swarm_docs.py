"""The README compares the tool with an agent swarm (owner's request, 4 Dec 2026). Its figures must be the saved ones."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "eval" / "results" / "m8_swarm_2026-12-04"
README = (ROOT / "README.md").read_text(encoding="utf-8")
ROWS = {"today": "Standard search, 8 passages (until 5 Dec 2026)", "new166": "Multi-size search, more passages", "swarm": "Agent swarm"}


def part():
    start = README.index("**Why not an agent swarm?**")
    return README[start:README.index("\n## ", start)]


@pytest.mark.parametrize("version,name", ROWS.items())
def test_the_table_gives_the_saved_figures(version, name):
    right, usd = re.search(rf"^{version}: (\d+) of 20 right, USD ([\d.]+)", (RESULTS / "result.txt").read_text(encoding="utf-8"), re.M).groups()
    in_text = re.search(rf"^{version}: \d+ right, (\d+) ", (RESULTS / "number_in_text.txt").read_text(encoding="utf-8"), re.M).group(1)
    assert f"| {name} | {right} | {in_text} | USD {float(usd):.3f} |" in part()


def test_the_calculated_figure_is_marked_as_calculated():
    times = re.search(r"Level 3 measured.*, (\d+) times", (RESULTS / "many_companies.txt").read_text(encoding="utf-8")).group(1)
    assert f"about {times} times" in part() and "calculated, not run" in part()


def test_the_readme_does_not_claim_more_than_the_test_shows():
    assert "can be luck" in part()


def test_the_readme_has_no_internal_codes():
    """Visitors take "M4" for "Level 4" (owner, 4 Dec 2026)."""
    assert re.findall(r"\b(?:M\d+|Milestone \d+|D\d{2,3}|SC-\d+|FR-\d+)\b", README) == []
