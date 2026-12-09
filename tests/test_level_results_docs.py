"""The README and docs/EVALUATION.md give the comparison of all five levels, and what more companies would cost (the owner,
5 Dec 2026: "we have to be aware of the how much ... the AI are gonna cost"). The figures must be the saved ones."""
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "eval" / "results" / "m8_levels_2026-12-05"
TABLE = ROOT / "eval" / "results" / "m8_level0_2026-12-05" / "table.txt"      # the same run, with the fair Level 0
README = (ROOT / "README.md").read_text(encoding="utf-8").replace("<ins>", "").replace("</ins>", "")
EVAL = (ROOT / "docs" / "EVALUATION.md").read_text(encoding="utf-8")


def section(text, start, end="\n## "):
    i = text.index(start)
    j = text.find(end, i + 5)
    return text[i:j if j > 0 else None]


def table(group):
    """Level name to its cells, for one group of the saved table."""
    text = TABLE.read_text(encoding="utf-8")
    part = section(text, f"Group {group}:", "\nGroup ")
    rows = re.findall(r"^\| (Level[^|]*) \| (\d+) of (\d+) \| (\d+) of (\d+) \| (\d+) \| \d+ \| USD ([\d.]+) \| ([^|]+) \| ([^|]+) \| ([\d.]+) \|", part, re.M)
    return {r[0]: r[1:] for r in rows}


def test_the_readme_compares_the_five_levels_with_the_saved_figures():
    text = section(README, "**Questions about one report (5 Dec 2026).**", "\n\n**")
    for name, (right, of, explained, of2, _, usd, median, _, _) in table("C").items():
        label = "2, with 8 passages" if name == "Level 2, 8 passages" else name[-1]
        assert f"| {label} | {int(right) + int(explained)} of {int(of) + int(of2)} | USD {usd} | {median.strip()} |" in text, name
    for words in ("each about one company", "no clear difference", "built for other questions", "Levels 1 to 4", "all 40", "on the live demo since 5 Dec 2026"):
        assert words in text, words


def test_the_report_gives_both_groups_and_the_limits():
    text = section(EVAL, "## All five levels on the same questions, 5 Dec 2026")
    for group in "CN":
        for name, (right, of, explained, of2, refused, usd, median, slowest, calls) in table(group).items():
            assert f"| {name} | {right} of {of} | {explained} of {of2} | {refused} | USD {usd} |" in text, (group, name)
    for words in ("chosen on these questions", "won 4 and lost 2", "won 25 and lost 1", "noise", "12 of its 29 refusals"):
        assert words in text, words


def script():
    spec = importlib.util.spec_from_file_location("cost_by_size", RESULTS / "cost_by_size.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_cost_by_size_is_computed_from_saved_runs():
    m = script()
    assert m.main_text() == (RESULTS / "cost_by_size.txt").read_text(encoding="utf-8")
    c = m.costs()
    assert 0.002 < c["report_read"] < 0.004 and 0.01 < c["report_added"] < 0.02       # USD for one report
    assert m.which_companies(20) == 20 * c["report_read"] and m.which_companies(500) == 500 * c["report_read_fully"]
    assert 1.05 < c["report_read_fully"] / c["report_read"] < 1.25 and c["seconds_fully"] > c["seconds"]


def test_every_repeated_search_is_counted_for_more_companies(tmp_path):
    """The tool skips a second search when it reaches its limit of 30 calls (figures audit 2). Made-up runs."""
    import json
    m = script()
    filing = {"verdict": "no", "searches": 1}
    step = {"kind": "judge", "cost_usd": 0.002, "seconds": 1.0}
    one = {"path": "many", "cost_usd": 0.006, "seconds": 3.0, "filings_searched": [{**filing, "searches": 2}, filing],
           "steps": [{"kind": "research", "cost_usd": 0.0, "seconds": 0.5}, {**step, "cost_usd": 0.001}, step]}
    got = m.read_cost([one])
    assert got["report_read"] == 0.003 and got["report_read_fully"] == (0.006 + 0.001) / 2       # one skipped second search
    assert got["seconds"] == 1.5 and got["seconds_fully"] == (3.0 + 1.5) / 2


def test_the_texts_name_the_level_and_the_kind_of_question():
    for text in (section(README, "**What more companies would cost.**", "\n\n**"), section(EVAL, "## What more companies would cost")):
        assert "one report (Level 2)" in text and "(Level 3)" in text
    assert "one report of one company" in section(EVAL, "## The findings in short")


def test_the_readme_and_the_report_give_the_cost_for_more_companies():
    saved = re.findall(r"^\| ([^|]+ \| [^|]+ \| [^|]+ \| [^|]+) \|$", (RESULTS / "cost_by_size.txt").read_text(encoding="utf-8"), re.M)[2:]
    assert len(saved) == 4
    text = section(EVAL, "## What more companies would cost")
    for row in saved:
        assert row in text, row
    for words in ("calculated", "not tested", "one by one", "passages"):              # the AI judges passages, not whole reports
        assert words in text, words
    assert "the AI reads" not in text
    # The README gives two of the figures and links the table (the owner, 5 Dec 2026: details go to docs/).
    short = section(README, "**What more companies would cost.**", "\n\n")
    for words in ("USD 0.004", "USD 1.70 for 500", "calculated, not tested", "one by one", "docs/EVALUATION.md#what-more-companies-would-cost"):
        assert words in short, words
    assert all(cell in "".join(saved) for cell in ("USD 0.004", "USD 1.70"))
    assert "about USD 7 a month" in EVAL                                               # the server without the AI calls


def test_the_headings_have_no_milestone_codes():
    """Visitors take "M4" for "Level 4" (owner, 4 Dec 2026)."""
    for name in ("EVALUATION.md", "HOW_IT_WORKS.md"):
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        assert re.findall(r"^#+ .*\b(?:Milestones? \d|M\d+\b).*$", text, re.M) == [], name


def test_the_texts_say_what_they_compare_with():
    text = section(README, "**Questions about one report (5 Dec 2026).**", "\n\n**")
    assert "cost a little more than Level 2" in text
    assert "Among Levels 1 to 4, no clear difference" in section(EVAL, "## The findings in short")


def test_the_rule_about_figures_for_the_owner_stays():
    """The owner's rule of 5 Dec 2026, after a wrong cost in the chat."""
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "**Figures for the owner.**" in agents and "rough guess, not checked" in agents


def test_the_readme_explains_all_five_levels():
    """The level section says four levels, the results show five (figures audit 5)."""
    text = section(README, "## The five retrieval levels")
    assert [m for m in re.findall(r"^\| (\d) \|", text, re.M)] == ["0", "1", "2", "3", "4"] and "next release" not in README
    assert "All levels answer the same 50" not in text and "Levels 0 to 3 answered the same 50 test questions" in text
