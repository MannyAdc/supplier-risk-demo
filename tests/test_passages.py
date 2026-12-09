"""The phrases that mark a passage (PR #169 review, findings 2 and 3): one sentence or one table row, so
they do not depend on how the text is cut into chunks."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import passages  # noqa: E402

TEXT = ("Costs rose because of freight. Net sales grew 8% in the year.\n"
        "Gross margin | 50 | % | 49 | %\n"
        "Net sales grew 18% in the prior year.")


@pytest.mark.parametrize("phrase", [
    "Net sales grew 8% in the year.",
    "Gross margin | 50 | % | 49 | %",
    "Costs rose because of freight",
    "Sales in the U.S. Government segment were lower this year."])
def test_good_phrases_have_no_problem(phrase):
    assert passages.problem(phrase) is None


@pytest.mark.parametrize("phrase,word", [
    ("Costs rose because of freight. Net sales grew 8% in the year.", "sentence"),
    ("Gross margin | 50\nNet sales | 8", "line"),
    ("too short", "short"),
    ("| | |", "row"),
    ("x" * 301, "long"),
    (None, "text")])
def test_bad_phrases_say_what_is_wrong(phrase, word):
    assert word in passages.problem(phrase)


def test_a_phrase_is_found_whole_and_counted():
    assert passages.count(TEXT, "Net sales grew 8% in the year.") == 1        # not inside "18%"
    assert passages.count(TEXT, "Gross  margin | 50 | %  | 49 | %") == 1      # spacing does not matter
    assert passages.count(TEXT, "Gross margin | 50 | % | 49 | % | 48") == 0
    assert passages.found("Other line.\nGross margin | 50 | % | 49 | %", "Gross margin | 50 | % | 49 | %")
