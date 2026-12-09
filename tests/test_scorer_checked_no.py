"""M6 task T7: the scorer reads a checked "no" on purpose (D81, PR #151 review finding 3).

A checked "no" says which words appear nowhere in one filing. For a yes or no question it goes to the
grader, as any free-text answer does (D66). For every other kind it is not an answer, so it scores
wrong, even when the key's word sits inside the quoted search words. Every record here is made up.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
sa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sa)

CHECKED = {"answer": 'None of these words appear anywhere in the text this tool holds of BA\'s fiscal 2024 '
                     '10-K: "tariff".', "value": None, "companies": [], "quotes": [], "refused": False,
           "format_error": False, "checked_no": True}


def test_a_checked_no_never_scores_right_on_a_terms_number_text_or_set_key():
    assert sa.correct({"qid": "Q", "answer_kind": "terms", "answer": ["tariff"]}, CHECKED) is False
    assert sa.correct({"qid": "Q", "answer_kind": "number", "answer": 0}, {**CHECKED, "value": 0}) is False
    assert sa.correct({"qid": "Q", "answer_kind": "text", "answer": "tariff"}, CHECKED) is False
    assert sa.correct({"qid": "Q", "answer_kind": "set", "answer": []}, CHECKED, aliases={}) is False
    assert sa.correct({"qid": "Q", "answer_kind": "choice", "answer": "neither",
                       "options": ["both", "only fiscal 2025", "only fiscal 2024", "neither"]},
                      {**CHECKED, "answer": "Neither. " + CHECKED["answer"]}) is False


def test_a_checked_no_on_a_yes_or_no_key_is_read_by_the_grader():
    q = {"qid": "Q", "answer_kind": "choice", "answer": "no", "options": ["yes", "no"]}
    assert sa.correct(q, CHECKED, grade="no") is True
    assert sa.correct(q, CHECKED, grade="yes") is False
    assert sa.correct(q, CHECKED) is False                  # no grade: free text is never read by rules


def test_without_the_flag_the_reading_is_unchanged():
    plain = {**CHECKED, "checked_no": False}
    assert sa.correct({"qid": "Q", "answer_kind": "terms", "answer": ["tariff"]}, plain) is True
