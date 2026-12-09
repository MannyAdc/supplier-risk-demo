"""The question page names the levels as the README does (owner, 1 Dec 2026).

The level menu said "3: agent that picks the filings to search". Level 3's router is rules only
(src/procrisk/agent/router.py), and the README's table of the four levels uses plain words. The
menu now uses the same words, so a visitor sees one story.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "src" / "procrisk" / "static" / "ask.html").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8").replace("<ins>", "").replace("</ins>", "")
HOW = (ROOT / "docs" / "HOW_IT_WORKS.md").read_text(encoding="utf-8")
# The short name of each level, as the README lists them ("In one minute", "The question tool").
NAMES = {"0": "no search", "1": "search by meaning", "2": "hybrid search", "3": "picks a search path"}


def options():
    return dict(re.findall(r'<option value="([0-3])"[^>]*>([^<]+)</option>', PAGE))


def test_the_menu_uses_the_readme_words():
    assert options() == {
        "0": "0: no search (the AI model alone)",
        "1": "1: search by meaning",
        "2": "2: hybrid search, kept to the company and year named",
        "3": "3: an AI model picks a search path (some search each filing)",   # M5 S11
    }


def test_each_label_holds_its_readme_name():
    # PR #111 review, finding 3: tie each label to the README's own list of the levels.
    first = next(l for l in README.splitlines() if l.startswith("- **The question tool.**"))
    for level, name in NAMES.items():
        assert name in first, name
        assert name in options()[level], (level, options()[level])


def test_level_2_stays_the_default():
    assert '<option value="2" selected>' in PAGE


def test_level_1_has_no_filters_and_level_2_has_them():
    # PR #111 review, finding 1: the filters are the visible difference between Levels 1 and 2.
    retrieve = (ROOT / "src" / "procrisk" / "retrieve.py").read_text(encoding="utf-8")
    assert "No filters." in retrieve.split("Level 2")[0]
    assert "company and year" in options()["2"]


def test_keywords_is_one_word_everywhere():
    # PR #111 review, finding 5: "key words" can read as "important words".
    for name, text in (("README.md", README), ("ask.html", PAGE)):
        assert "key words" not in text, name


def test_the_technical_page_gives_the_plain_names_too():
    # PR #111 review, finding 6.
    for level, name in (("0", "no search"), ("1", "search by meaning"), ("2", "hybrid search"),
                        ("3", "an AI model picks a search path")):
        line = next(l for l in HOW.splitlines() if l.strip().startswith(f"- Level {level} "))
        assert f"({name})" in line, (level, line)
    assert "an AI router" in HOW and "LEVEL3_ROUTER" in HOW   # M5 S11: the rules stay as the baseline
