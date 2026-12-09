"""The test design fixes of 3 Dec 2026 (owner: "Fix all 7", D97) and the PR #168 review. Free: reads
committed files only."""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
M8 = ROOT / "specs" / "007-search-tuning" / "plan.md"
M7 = ROOT / "specs" / "006-judge-fix" / "measurement-rules.md"
M7_PLAN = ROOT / "specs" / "006-judge-fix" / "plan.md"


def _rule(start):
    return next(line for line in M7.read_text(encoding="utf-8").splitlines() if line.startswith(start))


def test_the_confirming_companies_are_the_seeded_draw():
    tickers = sorted(json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"])
    six = sorted(random.Random(20261203).sample(tickers, 6))
    plan = M8.read_text(encoding="utf-8")
    assert "seed 20261203" in plan and ", ".join(six) in plan


def test_the_m8_plan_holds_the_design_fixes():
    plan = M8.read_text(encoding="utf-8")
    for s in ("40 hidden questions", "eval/sealed_m8/", "does not know which version", "p below 0.05",
              "no clear difference", "practice questions", "no overall winner", "only the tuning questions"):
        assert s in plan, s


def test_review_1_luck_rarely_sets_m8_s_default():
    plan = M8.read_text(encoding="utf-8")
    assert "at least 4 more questions" in plan and "1 to 19 percent" in plan


def test_review_2_the_text_limit_comes_from_the_old_search():
    plan = M8.read_text(encoding="utf-8")
    assert "no more text than the old search sends for the same question" in plan
    assert "13,000" not in plan


def test_review_3_the_level_tables_can_be_made():
    plan = M8.read_text(encoding="utf-8")
    assert "The tables for the old questions are printed in M7" in plan and "Levels 0 to 3 on the old questions" in plan


def test_review_4_harm_cannot_hide_behind_wins():
    sc_b = _rule("- **SC-B")
    for s in ("on each question kind", "before the unseal", "noise", "9 times in 10", "tuned search"):
        assert s in sc_b, s
    for old in ("allowance is 0", "at most 2", "20261201_2208", "20261125_2316"):
        assert old not in sc_b, old


def test_review_5_old_figures_are_labelled():
    rules = M7.read_text(encoding="utf-8")
    assert rules.count("before tuning") >= 2 and "as frozen in M5" not in rules
    assert "26 to 33 percent" in _rule("- **SC-A") and "p below 0.05" in _rule("- **SC-A")


def test_review_6_the_freeze_covers_the_tuned_search():
    freeze = M7.read_text(encoding="utf-8").split("## 7. The freeze")[1]
    for s in ("src/procrisk/retrieve.py", "src/procrisk/embed.py", "src/procrisk/config.py", "src/procrisk/answer.py",
              "src/procrisk/search_text.py", "src/procrisk/chunking.py","scripts/compare_levels.py", "chunk data"):
        assert s in freeze, s


def test_review_7_m7_s_plan_matches_its_rules():
    plan = M7_PLAN.read_text(encoding="utf-8")
    sc_a = next(line for line in plan.splitlines() if line.strip().startswith("- **SC-A"))
    assert "p below 0.05" in sc_a and "Levels 0 to 2 on the new 24" in plan


def test_the_m7_plan_holds_the_fixes_of_the_whole_project_check():
    """Six mistakes that a fresh examiner found before any M7 run (5 Dec 2026)."""
    sc_b = _rule("- **SC-B")
    assert "Only questions that both judges send to a per-filing path decide" in sc_b                  # the judge cannot touch the others
    assert "with the M6 judge" in sc_b and "Level 3 is shown next to it" in sc_b                    # it compared another level, not the judge
    assert "the saved M6 run of 3 Dec 2026" in sc_b                                               # where the noise figure comes from
    for s in ("One number holds for the total and for each question kind", "all the limits together", "a loss half of the time", "about 4 times in 10"):
        assert s in sc_b, s                                                                      # the allowance can be worked out in one way only
    assert "`cost_stop`" in _rule("- **SC-C")                                                     # Level 4 stops by itself below the limit, so the cost alone could never fail
    freeze = M7.read_text(encoding="utf-8").split("## 7. The freeze")[1]
    for s in ("before the first run of section 2", "src/procrisk/agent/wiring.py", "the one tool of section 2"):
        assert s in freeze, s
    runs = M7.read_text(encoding="utf-8").split("## 2. The runs")[1].split("## 3.")[0]
    for s in ("--router ai", "Before the unseal", "each question at every level in turn", "asks again only what is missing", "Both judges answer in turn"):
        assert s in runs, s
    for s in ("Level 2 also with 8 passages", "after seeing the questions", "against the answer keys, filing by filing"):
        assert s in runs, s                                                                      # the owner's choice "B" (D89), and M8's promised practice test for the judge
    assert 'not "no harm"' in sc_b                                                              # a small harm often passes
    levels = _rule("- **The levels, side by side")
    assert "with the M7 judge" in levels and "for each kind" in levels and "p below 0.025" in levels and "no path for the 12" in levels
