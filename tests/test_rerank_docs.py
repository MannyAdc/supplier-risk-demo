"""Why the search has no re-ranking: readers will ask, so the README answers it (owner's request, 4 Dec 2026).

The figures in the documents must be the ones in the saved result, so they cannot drift apart."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULT = (ROOT / "eval" / "results" / "m8_rerank_2026-12-04" / "equal_cost.txt").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
HOW = (ROOT / "docs" / "HOW_IT_WORKS.md").read_text(encoding="utf-8")


def found(line_start: str) -> str:
    return re.search(re.escape(line_start) + r"[^:]*: (\d+)", RESULT).group(1)


def section():
    start = HOW.index("## Why the search has no re-ranking")
    return HOW[start:HOW.find("\n## ", start + 1)]


def test_the_readme_gives_the_reason_and_the_two_figures():
    start = README.index("**Why there is no re-ranking.**")
    text = README[start:README.index("\n", start)]
    for share in ("search alone, 166%", "re-ranking, 100%"):
        assert found(share) in text, share
    assert "docs/HOW_IT_WORKS.md#why-the-search-has-no-re-ranking" in text


def test_the_details_give_every_figure_of_the_comparison():
    text = section()
    for share in ("search alone, 50%", "search alone, 100%", "search alone, 116%", "search alone, 166%",
                  "re-ranking, 50%", "re-ranking, 100%"):
        assert f"| {found(share)} |" in text, share


def test_the_details_say_what_the_test_cannot_show_and_when_to_test_again():
    text = section()
    for words in ("not whether the answer was right", "tuning questions", "weak", "Test it again"):
        assert words in text, words
