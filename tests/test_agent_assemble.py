"""The two-year answer, built by code from two findings (M2, task T012; spec User Story 1).

The answer names years parsed from the question text, never the question's stored options
(FR-011). A filing that was not searched, or whose result is unclear, makes the answer a
refusal that names it. It is never counted as "no".
"""
import importlib.util
import inspect
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk.agent import assemble, nodes  # noqa: E402

OLD, NEW = "0000050863-25-000009", "0000050863-26-000011"
SENT_OLD = "Intel 14A is our next process node and we expect customers for it to come later."
SENT_NEW = "We may pause or stop development of Intel 14A if we cannot secure a major external customer."
TEXTS = {OLD: f"Item 1A. {SENT_OLD} More text.", NEW: f"Item 1A. {SENT_NEW} More text."}
YEARS = (2024, 2025)


def f(year, verdict):
    acc, sent = (OLD, SENT_OLD) if year == 2024 else (NEW, SENT_NEW)
    if verdict == "yes":
        return nodes.Finding(acc, "INTC", year, verdict="yes", quote=sent, chunk_id=f"{acc}:3", searches=1)
    return nodes.Finding(acc, "INTC", year, verdict=verdict, searches=0 if verdict == "not_searched" else 1)


@pytest.mark.parametrize("old, new, expected", [
    ("yes", "yes", "both"),
    ("no", "yes", "only fiscal 2025"),
    ("yes", "no", "only fiscal 2024"),
    ("no", "no", "neither"),
])
def test_two_year_answer_from_two_findings(old, new, expected):
    reply, quotes = assemble.two_years(YEARS, [f(2024, old), f(2025, new)], TEXTS)
    assert reply["answer"] == expected
    assert reply["refused"] is False and reply["format_error"] is False and reply["companies"] == []
    yes_ids = [x.chunk_id for x in [f(2024, old), f(2025, new)] if x.verdict == "yes"]
    assert [q["chunk_id"] for q in reply["quotes"]] == yes_ids
    assert [q["chunk_id"] for q in quotes] == yes_ids
    assert all(q["status"] == "exact" for q in quotes)


def test_the_order_of_the_findings_does_not_matter():
    reply, _ = assemble.two_years(YEARS, [f(2025, "yes"), f(2024, "no")], TEXTS)
    assert reply["answer"] == "only fiscal 2025"


@pytest.mark.parametrize("old, new, label", [
    ("not_searched", "yes", "Not searched: INTC fiscal 2024"),
    ("no", "not_searched", "Not searched: INTC fiscal 2025"),
    ("unclear", "no", "Unclear: INTC fiscal 2024"),
    ("yes", "unclear", "Unclear: INTC fiscal 2025"),
])
def test_a_filing_without_a_clear_result_makes_a_refusal_that_names_it(old, new, label):
    reply, quotes = assemble.two_years(YEARS, [f(2024, old), f(2025, new)], TEXTS)
    assert reply["refused"] is True and label in reply["answer"]
    assert "neither" not in reply["answer"] and "both" not in reply["answer"]
    # A "yes" quote that was found is still shown, so the evidence is not lost.
    assert [q["chunk_id"] for q in quotes] == [x.chunk_id for x in [f(2024, old), f(2025, new)] if x.verdict == "yes"]


def test_a_yes_whose_quote_fails_the_recheck_becomes_unclear():
    texts = {OLD: TEXTS[OLD], NEW: "Item 1A. The filing text no longer holds that sentence."}
    reply, quotes = assemble.two_years(YEARS, [f(2024, "no"), f(2025, "yes")], texts)
    assert reply["refused"] is True and "Unclear: INTC fiscal 2025" in reply["answer"]
    assert quotes == [] and reply["quotes"] == []


def test_a_normalized_match_still_counts():
    texts = {OLD: "Item 1A. Intel 14A is our next\nprocess node and we expect customers for it to come later.",
             NEW: TEXTS[NEW]}
    reply, quotes = assemble.two_years(YEARS, [f(2024, "yes"), f(2025, "no")], texts)
    assert reply["answer"] == "only fiscal 2024" and quotes[0]["status"] == "normalized"


@pytest.mark.parametrize("verdict", ["not_searched", "unclear"])
def test_both_filings_without_a_clear_result_are_both_named(verdict):
    label = "Not searched" if verdict == "not_searched" else "Unclear"
    reply, quotes = assemble.two_years(YEARS, [f(2024, verdict), f(2025, verdict)], TEXTS)
    assert reply["refused"] is True and f"{label}: INTC fiscal 2024, INTC fiscal 2025" in reply["answer"]
    assert quotes == []


def test_findings_must_be_one_per_parsed_year():
    with pytest.raises(ValueError):
        assemble.two_years(YEARS, [f(2024, "yes"), nodes.Finding(NEW, "INTC", 2023, verdict="no")], TEXTS)
    with pytest.raises(ValueError):
        assemble.two_years(YEARS, [f(2024, "yes"), f(2024, "no")], TEXTS)


def test_the_answer_uses_years_from_the_text_not_stored_options():
    params = inspect.signature(assemble.two_years).parameters
    # M7 task 2 adds only the quote check, defaulting to the old one (D92). Still no stored options.
    assert list(params) == ["years", "findings", "filing_texts", "check"]
    assert params["check"].default is assemble.check_quote
    reply, _ = assemble.two_years((2023, 2026), [nodes.Finding(OLD, "INTC", 2023, verdict="yes", quote=SENT_OLD,
                                                              chunk_id=f"{OLD}:3", searches=1),
                                                 nodes.Finding(NEW, "INTC", 2026, verdict="no", searches=1)], TEXTS)
    assert reply["answer"] == "only fiscal 2023"


def test_the_reply_scores_with_the_existing_scoring_script():
    spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
    sa = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sa)
    q = {"qid": "R-x", "qtype": "R", "answer_kind": "choice", "answer": "only fiscal 2025", "tickers": ["INTC"],
         "fiscal_years": [2024, 2025], "options": ["both", "only fiscal 2025", "only fiscal 2024", "neither"]}
    reply, quotes = assemble.two_years(YEARS, [f(2024, "no"), f(2025, "yes")], TEXTS)
    assert sa.correct(q, reply)
    ranks = {OLD: ("INTC", "older"), NEW: ("INTC", "newer")}
    assert sa.quote_support(q, {"reply": reply, "quotes": quotes}, ranks, {"INTC": ["Intel"]}) == "supported"
