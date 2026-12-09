"""M5 task S7d, the hybrid choice grader (owner, 1 Dec 2026: "Yes, approve the hybrid, fix all").

An answer that is exactly one option is taken as it is. Any other answer to a choice question
goes to one grader call. The grader sees the question, the options and the answer, never the key
or the run. No test calls Bedrock: the call is a fake.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import choice_grader as cg  # noqa: E402

TWO = ["both", "only fiscal 2025", "only fiscal 2024", "neither"]
YES_NO = ["yes", "no"]


class Fake:
    def __init__(self, text):
        self.text, self.calls = text, []

    def __call__(self, system, prompt):
        self.calls.append((system, prompt))
        return {"text": self.text, "input_tokens": 300, "output_tokens": 8}


def test_an_exact_option_is_taken_as_it_is():
    assert cg.exact_option("both", TWO) == "both"
    assert cg.exact_option(" Both. ", TWO) == "both"
    assert cg.exact_option("only fiscal 2025", TWO) == "only fiscal 2025"
    assert cg.exact_option("No", YES_NO) == "no"
    assert cg.exact_option("It is in both filings.", TWO) is None


def test_the_grader_sees_question_options_and_answer_only():
    system, prompt = cg.grader_prompt("Did X mention Y?", TWO, "It appears only in fiscal 2025.")
    assert "Did X mention Y?" in prompt and "It appears only in fiscal 2025." in prompt
    assert all(o in prompt for o in TWO)
    assert "not judge whether the answer is true" in system.lower()


def test_grader_replies_are_read_strictly():
    assert cg.parse_grade('{"choice": "both"}', TWO) == "both"
    assert cg.parse_grade('{"choice": "unclear"}', TWO) == "unclear"
    assert cg.parse_grade('{"choice": "maybe"}', TWO) == cg.INVALID
    assert cg.parse_grade("both", TWO) == cg.INVALID


def test_grade_calls_the_grader_only_for_free_text():
    fake = Fake('{"choice": "only fiscal 2025"}')
    assert cg.grade("q?", TWO, "both", fake) == ("both", "exact", 0, 0)
    assert fake.calls == []
    assert cg.grade("q?", TWO, "It shows up in the 2025 report but not the 2024 one.", fake) == \
        ("only fiscal 2025", "grader", 300, 8)
    assert len(fake.calls) == 1


def test_a_grader_call_error_is_raised():
    def boom(system, prompt):
        raise RuntimeError("throttled")
    with pytest.raises(RuntimeError):
        cg.grade("q?", TWO, "free text", boom)


def test_the_check_set_covers_every_option_and_tricky_wording():
    items = cg.made_up_checks(ROOT)
    assert len(items) >= 40
    expected = {i["expected"] for i in items}
    assert {"both", "neither", "yes", "no", "unclear"} <= expected
    assert any(e.startswith("only fiscal") for e in expected)
    text = " ".join(i["answer"].lower() for i in items)
    for tricky in ("no assurance", "fy24", "not in either", "does not mention"):
        assert tricky in text, tricky
    for i in items:
        assert set(i) == {"question", "options", "answer", "expected"}
        assert i["expected"] in i["options"] + ["unclear"]


def test_the_check_set_adds_the_m2_replies_the_old_reader_could_read():
    items = cg.m2_checks(ROOT)
    assert len(items) == 12
    assert all(i["expected"] in i["options"] for i in items)


def test_agreement_and_the_threshold():
    assert cg.THRESHOLD == 0.95
    assert cg.agreement([("both", "both"), ("no", "yes")]) == 0.5


def script():
    spec = importlib.util.spec_from_file_location("grade_choices", ROOT / "scripts" / "grade_choices.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_grade_choices_grades_a_log_and_skips_refusals():
    gc = script()
    keys = {"a": {"qid": "a", "question": "q?", "answer_kind": "choice", "options": TWO},
            "b": {"qid": "b", "question": "q?", "answer_kind": "choice", "options": TWO},
            "c": {"qid": "c", "question": "q?", "answer_kind": "choice", "options": TWO},
            "d": {"qid": "d", "question": "q?", "answer_kind": "number"}}
    log = [{"qid": "a", "reply": {"answer": "both", "refused": False}},
           {"qid": "b", "reply": {"answer": "in neither filing", "refused": False}},
           {"qid": "c", "reply": {"answer": "", "refused": True}},
           {"qid": "d", "reply": {"answer": "5", "refused": False}}]
    fake = Fake('{"choice": "neither"}')
    grades = gc.grade_log(log, keys, fake)
    assert grades == {"a": {"choice": "both", "source": "exact", "input_tokens": 0, "output_tokens": 0},
                      "b": {"choice": "neither", "source": "grader", "input_tokens": 300, "output_tokens": 8}}
    assert len(fake.calls) == 1
    assert gc.grader_calls_needed(log, keys) == 1


def test_grade_choices_names_its_file_beside_the_log():
    gc = script()
    assert gc.grades_path("eval/runs/x_level2_m_m5.jsonl") == Path("eval/runs/x_level2_m_m5.grades.json")
    assert "--confirm-cost" in gc.__doc__ and "--check" in gc.__doc__
