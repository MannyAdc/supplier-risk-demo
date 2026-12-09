"""docs/EVALUATION.md starts with every main finding in one table, so that none gets lost in the details (the owner, 4 Dec
2026). Its figures must be the saved ones, and each row must name a source that exists."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = (ROOT / "docs" / "EVALUATION.md").read_text(encoding="utf-8")


def part():
    start = EVAL.index("## The findings in short")
    return EVAL[start:EVAL.index("\n## ", start + 5)]


def rows():
    return [x for x in part().splitlines() if x.startswith("| ") and not x.startswith("| Question") and not x.startswith("|---")]


def test_it_is_the_first_section_and_stays_short():
    assert EVAL.index("## The findings in short") < EVAL.index("## How the questions were chosen")
    assert 8 <= len(rows()) <= 14 and len(part().split()) < 850


def test_every_finding_names_a_source_that_exists():
    for row in rows():
        links = re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", row)
        assert links, row
        for link in links:
            assert (ROOT / "docs" / link).resolve().exists(), link


def test_the_level_figures_match_the_saved_runs():
    text = (ROOT / "eval" / "results" / "levels_2026-12-03_m6" / "cost_time.txt").read_text(encoding="utf-8")
    for level, usd, seconds in re.findall(r"^Level (\d): 48 questions, average USD ([\d.]+), median ([\d.]+) seconds", text, re.M):
        assert f"{float(usd):.3f}" in part() and f"{seconds} seconds" in part(), level


def test_the_search_figures_match_the_final_test():
    final = (ROOT / "eval" / "results" / "m8_final_2026-12-04" / "text_found.txt").read_text(encoding="utf-8")
    today, more, new = re.search(r"^C: text found today (\d+), today24 (\d+), new24 (\d+) of 40", final, re.M).groups()
    assert f"{today}, {more} and {new} of 40" in part()


def test_the_rows_do_not_say_more_than_was_measured():
    """Findings of the first two audits of this table."""
    text = part()
    assert "Taking the keywords away made no clear difference" in text            # Level 2 also adds filters
    assert "8 of 16" in text and "6 of 6" not in text                             # natural wording, not only the best figure
    assert "next release" not in text and "on the live demo since 5 Dec 2026" in text     # Level 4
    assert "13, 26 and 29" in text                                                # the corrected unit rule
    assert "questions about one company" in text and "judge" in text              # what goes wrong differs by kind
    assert "theme-check.md" in text and "295 of 303" in text and "23 of 69" in text


def test_a_visitor_finds_the_table_from_the_top_of_the_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    top = readme[readme.index("## In one minute"):readme.index("## Disclaimer")]
    assert "docs/EVALUATION.md#the-findings-in-short" in top


def test_there_are_no_internal_codes_in_the_summary():
    assert re.findall(r"\b(?:M\d+|Milestone \d+|D\d{2,3}|SC-\d+)\b", part()) == []
