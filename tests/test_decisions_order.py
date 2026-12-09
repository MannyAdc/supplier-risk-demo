"""docs/DECISIONS.md keeps each entry whole and in order (newest last, AGENTS.md).

PR #66 added D38 in the middle of D37, so D37's "Limits" list ended up under D38 (found in T016,
BUILD_LOG.md). These checks catch an entry that splits another one.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")


def section(number):
    start = TEXT.index(f"## D{number}.")
    nxt = TEXT.find("\n## D", start + 1)
    return TEXT[start:] if nxt == -1 else TEXT[start:nxt]


def test_the_entries_are_numbered_in_order_with_no_gap():
    numbers = [int(n) for n in re.findall(r"^## D(\d+)\.", TEXT, re.M)]
    assert numbers == list(range(1, len(numbers) + 1))


def test_d37_keeps_its_own_limits():
    assert "A user data change reaches only a new instance" in section(37)
    assert "A user data change reaches only a new instance" not in section(38)


def test_each_entry_has_at_most_one_limits_list():
    for number in re.findall(r"^## D(\d+)\.", TEXT, re.M):
        assert section(int(number)).count("\n**Limits:**") <= 1, number
