"""Claims in the README and docs/EVALUATION.md that the whole-project check of 5 Dec 2026 found too strong or outdated."""
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8").replace("<ins>", "").replace("</ins>", "")
EVAL = (ROOT / "docs" / "EVALUATION.md").read_text(encoding="utf-8")
EVALUATION_OLDER = (lambda e: e[e.index("## Older tests of the harder questions"):e.index("\n## ", e.index("## Older tests of the harder questions") + 5)])(
    (ROOT / "docs" / "EVALUATION.md").read_text(encoding="utf-8"))   # the older rows moved from the README (D132)
LEVEL0 = ROOT / "eval" / "results" / "level0_refusals_2026-12-05"


def row(text, start):
    return next(x for x in text.splitlines() if x.startswith(start))


def test_level_0_is_not_reported_as_what_the_ai_knows():
    """The old instructions contradicted each other, so 0 right was not a fair result. The fair test of 5 Dec 2026 is given first."""
    spec = importlib.util.spec_from_file_location("refusals", LEVEL0 / "refusals.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.main_text() == (LEVEL0 / "refusals.txt").read_text(encoding="utf-8")
    named, refused = re.search(r"50 sealed questions: (\d+) of (\d+) refusals name the missing text", m.main_text()).groups()
    for text in (row(README, "| 0 | The tool answers"), row(EVAL, "| Does the AI need to search")):
        assert "contradicted each other" in text and text.index("5 of 35") < text.index("contradicted each other"), text[:80]
        assert "A fair test is planned" not in text
    assert f"{named} of its {refused} refusals" in EVAL
    for words in ("searching helps a lot", "refuse when it gets no text"):                       # half of the instructions, or a claim without a fair test
        assert words not in (README + EVAL).lower(), words
    assert "To see what the AI model knows on its own" not in README and "makes nothing up" not in EVAL and "It made up no answers" not in EVAL


def test_level_4_s_result_on_its_own_kind_of_question_is_given():
    """The README showed only the table where Level 4 has the highest score."""
    compare = (ROOT / "eval" / "results" / "m6_t11_2026-12-03" / "compare.md").read_text(encoding="utf-8")
    levels = {}
    for name, line in (("4", "Level 4:"), ("3", "Level 3 (AI router, M5):")):
        s = next(x for x in compare.splitlines() if x.strip().startswith(line))
        levels[name] = {k: int(v) for k, v in re.findall(r"(many|many_two_years|two_years) (\d+) of 12", s)} | {"all": int(re.search(r"(\d+) of 48", s).group(1))}
    # The README gives the totals of this test next to the newest one. The owner, 5 Dec 2026: details go to docs/.
    # Since 8 Dec 2026 these older totals are in docs/EVALUATION.md (D132).
    text = README[README.index("## Results"):README.index("**What more companies would cost.**")] + EVALUATION_OLDER
    assert f"{levels['4']['all']} of 48" in text and f"{levels['3']['all']} of 48" in text
    assert "not better than Level 3" not in text and "can be luck" in text
    section = EVAL[EVAL.index("## Level 4 on 48 hidden questions"):]
    section = section[:section.find("\n## ", 5)]
    for level, want in levels.items():                                                         # every kind, also where Level 4 is ahead
        assert f"| Level {level} | {want['all']} of 48 | {want['many']} of 12 | {want['many_two_years']} of 12 | {want['two_years']} of 12 |" in section
    assert "failed its own pass rule" in section


def test_the_findings_do_not_say_more_than_the_comparisons():
    assert "no clear difference" in row(EVAL, "| Is searching by meaning enough?")                 # 6 won, 1 lost, p = 0.125
    cause = row(EVAL, "| What goes wrong most often?")
    assert "117 of 118" not in cause and "sc005.md" in cause                                       # that run used a search that is not live
    assert "How often that happens was not measured" not in EVAL and "18 of 48" in EVAL


def test_the_readme_says_what_the_author_checked_for_each_hidden_set():
    limits = row(README, "- The test questions and their answers")
    assert "8 of the 52 keys" in limits and "no person checked" in limits


def test_older_results_are_labelled_as_before_the_search_was_tuned():
    """specs/007-search-tuning/plan.md: results from before the tuning are labelled."""
    assert "before the search was tuned" in row(README, "- **The main results.**") and "before the search was tuned" in EVALUATION_OLDER
    assert "before the search was tuned" in README[README.index("**Harder questions.**"):README.index("**Company pages.**", README.index("**Harder questions.**"))]


def test_the_newest_results_say_that_the_search_was_set_on_them():
    """The amount of text of Levels 2 to 4 was chosen on the same 40 questions (docs/EVALUATION.md, the level test)."""
    assert "The search of Levels 2 to 4 was set on these questions." in row(README, "- **The main results.**")
    assert "so their rows are not a fresh test of it" in row(README, "**Questions about one report")
