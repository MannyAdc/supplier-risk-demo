"""M5 task S7c: the measurement rules, written before the unseal (specs/004-ai-router plan.md).

They fix, before anyone sees a result, what a correct route is, when the AI router counts as
measured better, and how disputed labels are handled. Changing them after the unseal would be
moving the goalposts, so this test also pins the decision thresholds.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def rules():
    return (ROOT / "specs/004-ai-router/measurement-rules.md").read_text(encoding="utf-8")


def section(text, heading):
    start = text.index(heading)
    nxt = text.find("\n## ", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def test_a_correct_route_is_defined():
    part = section(rules(), "## 1. A correct route")
    for needle in ("build_route", "accessions", "expected_path", "expected_tickers", "expected_fiscal_years",
                   "level2", "fallback", "outside", "extract_filters", "miss"):
        assert needle in part, needle


def test_the_decision_rule_is_fixed():
    part = section(rules(), "## 2. Measured better")
    for needle in ("at least 44 of 48", "SC-001", "SC-002", "SC-003", "McNemar", "Wilson", "95%",
                   "not shown to be more than chance", "the default stays"):
        assert needle in part, needle


def test_answers_noise_and_labels():
    text = rules()
    for needle in ("score_answers.py", "answer_kind", "refusal counts as wrong", "run noise",
                   "disputed", "never changed", "SC-005", "median"):
        assert needle in text, needle


def test_the_rules_say_when_they_were_written():
    text = rules()
    assert "Written before the unseal" in text and "1 Dec 2026" in text


def test_sc003_uses_the_spec_wording_and_never_punishes_a_fix():
    # PR #126 review, finding 1.
    part = section(rules(), "## 2. Measured better")
    assert "no question that took the Level 2 path is sent down a per-filing path" in part
    assert "all 18 per-filing questions keep their path" in part
    assert "reported, not counted as a failure" in part


def test_the_deciding_numbers_are_named():
    # PR #126 review, findings 2 and 3.
    part = section(rules(), "## 2. Measured better")
    assert "The raw counts decide" in part
    assert "The S8 routing score decides SC-001" in part


def test_expected_routes_for_the_edge_cases():
    # PR #126 review, finding 4.
    part = section(rules(), "## 1. A correct route")
    for needle in ("exactly two filings", "build_route's result is the expected route", "disputed"):
        assert needle in part, needle


def test_the_mcnemar_details():
    # PR #126 review, finding 5.
    part = section(rules(), "## 2. Measured better")
    assert "two-sided" in part and "5 or fewer" in part


def test_the_change_from_the_spec_is_marked():
    # PR #126 review, finding 6.
    part = section(rules(), "## 1. A correct route")
    assert "spec SC-001 and research R8" in part


def test_level2_speed_and_fallbacks_for_a_reader():
    # PR #126 review, finding 7.
    text = rules()
    assert "worse than Level 2" in text
    assert "under 5 seconds" in text and "under USD 0.001" in text
    assert "fallbacks that still took the right path" in text


def test_d63_records_all_three_checks():
    d63 = (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8").split("## D63.")[1].split("\n## ")[0]
    assert "wording check: 0 of 48 questions close to an example (pass)" in d63
    assert "answer.LEVEL0_NOTE: 1" in d63 and "ai_router.SYSTEM: 1" in d63
    assert "1 passed" in d63 and "PR #125" in d63
    # PR #126 review, finding 8.
    assert "the match was \"yes\" or \"no\"" in d63
    assert "the same single key explains the count of 1 on ai_router.SYSTEM" in d63
