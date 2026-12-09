"""The README explains the five retrieval levels in plain words, and why they are compared.

The owner (30 Nov 2026) asked what Level 3 is, if hybrid search is Level 2, and saw that the
README had no table of the levels and no reason for comparing them. The section must work for a
reader with no technical background. Facts come from the code: the Level 3 paths are in
src/procrisk/agent/router.py ("many" takes one filing per company, "two_years" the company's two
filings, everything else the Level 2 path), and Level 3 answers on those two paths are built by
code (src/procrisk/agent/assemble.py). The method is docs/DECISIONS.md, the first decision.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")


def section():
    start = README.index("\n## The five retrieval levels")
    end = README.find("\n## ", start + 1)
    return README[start:end]


def rows():
    return {m.group(1): m.group(0) for m in re.finditer(r"^\| (?:Level )?([0-3]) \|.*$", section(), re.M)}


def test_each_level_has_one_row_in_plain_words():
    r = rows()
    assert sorted(r) == ["0", "1", "2", "3"], sorted(r)
    assert "from the AI model's memory" in r["0"] and "5 of 35" in r["0"]
    assert "closest in meaning" in r["1"]
    # Not "exact": Postgres matches word stems. "keywords", one word (PR #111 review, finding 5).
    assert "keywords" in r["2"] and "hybrid search" in r["2"]
    # PR #109 review, finding 4: one search inside each filing, and the model judges what it found.
    for needle in ("fixed rules", "searches each report on its own", "judges the passages found",
                   "code puts the answer together", "the Level 2 way"):
        assert needle in r["3"], needle
    assert "one by one" not in r["3"]
    assert "fiscal year" in r["2"]                              # finding 6: retrieve.py reads "fiscal 20xx"
    assert "decide what kind of question it is" in r["3"] and "sort the question" not in r["3"]   # finding 7


def test_each_level_says_why_it_was_added():
    # Finding 5: the old check passed for any row. Each row now needs three non-empty cells.
    for level, row in rows().items():
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        assert len(cells) == 3 and all(cells), (level, cells)
    r = rows()
    assert "Planned from the start" in r["2"]                  # finding 2: reasoning, not a failure
    # Finding 3: a two-year question already searches the company's two filings at Level 2.
    assert "failed" in r["3"] and "only one of the two years" in r["3"] and "whole shelf" not in r["3"]


def test_the_method_is_stated_once_in_plain_words():
    # Finding 1: Levels 0 to 2 were built together (commit 61702c6). Only Level 3 waited for a failure.
    text = section()
    assert "only when the level below failed" not in text
    assert "Levels 0 to 2 were planned from the start" in text
    assert "Level 3 was added only after Level 2 failed" in text and "same 50 test questions" in text
    assert "(the 10-K filings)" in text                          # finding 8
    assert "show how many each level got right" in text and "gain from each step" not in text   # finding 9


def test_no_helper_picture():
    # The owner (30 Nov 2026): "helper" is not intuitive. Say "the tool" directly.
    text = section()
    assert "helper" not in text and "shelf" not in text
    assert "The tool answers from the AI model's memory" in text


def test_the_four_mistakes_are_logged():
    assert (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8").count("PR #109") >= 3


def test_no_jargon_in_the_table():
    table = "\n".join(rows().values())
    for word in ("vector", "RRF", "reciprocal rank fusion", "top-k", "LangGraph", "agentic", "chunk"):
        assert word not in table, word


def test_short_sentences():
    prose = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", section())
    sentences = [s for s in re.split(r"(?<=\.)\s+|\s*\|\s*", prose) if s.strip()]
    longest = max(sentences, key=lambda s: len(s.split()))
    assert len(longest.split()) <= 30, longest


def test_the_level_3_facts_match_the_code():
    router = (ROOT / "src" / "procrisk" / "agent" / "router.py").read_text(encoding="utf-8")
    assert "newest filing of each company" in router and 'Route("two_years"' in router
    assert "return _level2(" in router                           # finding 10: a real check, not "level2"
    assemble = (ROOT / "src" / "procrisk" / "agent" / "assemble.py").read_text(encoding="utf-8")
    assert "with no model call" in assemble.splitlines()[0]
    nodes = (ROOT / "src" / "procrisk" / "agent" / "nodes.py").read_text(encoding="utf-8")
    assert "def search_filing(" in nodes and "def judge_filing(" in nodes
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from procrisk import retrieve
    assert retrieve.extract_filters("What did it earn in fiscal year 2025?", {}).fiscal_years == [2025]
