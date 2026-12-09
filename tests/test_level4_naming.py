"""The owner's naming decision (2 Dec 2026, D74): M6's version of Level 3 is called Level 4, and the
graph-augmented level moves to Level 5. M5's Level 3 keeps its name. Level 4 is a real level in the
code and on the page ("Real Level 4, fix all"), which adds 0.5 hours to task T6.
"""
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "specs" / "005-level3-search"


def read(path):
    return path.read_text(encoding="utf-8")


def d74():
    text = read(ROOT / "docs" / "DECISIONS.md")
    start = text.index("## D74.")
    nxt = text.find("\n## D", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def test_agents_md_lists_the_new_levels():
    line = next(l for l in read(ROOT / "AGENTS.md").splitlines() if l.startswith("- Retrieval levels:"))
    assert "4 graph-augmented" not in line
    assert "4 agentic with a word search the model chooses inside each filing" in line
    assert "5 graph-augmented" in line and "(D74)" in line


def test_d74_records_the_owner_decision():
    text = d74()
    for needle in ('"why don\'t we just make the graph becomes a level 5?"', "[the owner's words in chat]",
                   "the page in task T6", "the README in task T13"):
        assert needle in text, needle


def test_the_m6_plan_files_explain_the_name():
    for name in ("spec.md", "plan.md", "research.md"):
        text = read(SPEC / name)
        assert "**Naming (D74).**" in text, name
        assert text.index("**Naming (D74).**") < 1200, name   # near the top, so a reader sees it first
        note = text[text.index("**Naming (D74).**"):].split("\n", 1)[0]
        for needle in ("they mean Level 4", "graph-augmented level moves to Level 5", "`005-level3-search`",
                       "`eval/level3_freeze.json`", "`LEVEL3_ROUTER`"):
            assert needle in note, (name, needle)


# ---- PR #144 review fixes ----

def test_review_1_level_4_is_a_real_level():
    text = d74()
    for needle in ("a real level", "`level` value 4", "`--level 4`", "spend", "next to Level 3",
                   '"Real Level 4, fix all"'):
        assert needle in text, needle
    plan = read(SPEC / "plan.md")
    t6 = next(l for l in plan.splitlines() if l.startswith("| T6 |"))
    assert "Level 4" in t6 and t6.rstrip().endswith("| 2 |")
    rule = next(l for l in read(ROOT / "AGENTS.md").splitlines() if l.startswith("12. **Milestones.**"))
    assert '"Real Level 4, fix all"' in rule and "about 24 hours" in rule
    r7 = read(SPEC / "research.md").split("## R7.")[1].split("\n## ")[0]
    assert "level 4" in r7.lower() and "router setting that selects M5" not in r7


def test_review_2_rule_12_names_level_4():
    rule = next(l for l in read(ROOT / "AGENTS.md").splitlines() if l.startswith("12. **Milestones.**"))
    assert "M6 (Level 3 search and the many-companies two-year path, called Level 4 since D74)" in rule


def test_review_4_graph_search_is_not_called_level_4_again():
    # Only the old decisions (D3 and the milestone order) keep the old number, as a record.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "grep", "-n", "-i", "-E", r"4 graph-augmented|level 4 graph"],
                         cwd=ROOT, env=env, capture_output=True, text=True).stdout
    hits = [l for l in out.splitlines() if not l.startswith("tests/test_level4_naming.py:")]
    assert all(l.startswith("docs/DECISIONS.md:") for l in hits), hits
    assert len(hits) == 2, hits


def test_review_5_and_6_d74_names_the_readme_places_and_rule_9():
    text = d74()
    for needle in ("48-question paragraph", "table of the 50 old questions", "four retrieval levels",
                   "glossary", "rule 9", "D70"):
        assert needle in text, needle
