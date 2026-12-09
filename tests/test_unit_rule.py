"""M7 task 1: the unit rule in the scorer (specs/006-judge-fix/plan.md, section 3, D90).

answer.SYSTEM asks for every amount in full units. When a number question says "millions of dollars"
or "billions of dollars" (or "in millions" or "in billions"), its key is in that unit, so the scorer
converts the key to full units before comparing. A reply that keeps the contract is right, and a reply
that breaks it is wrong.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import testset  # noqa: E402


def _sa():
    spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _reply(value):
    return {"answer": "x", "value": value, "companies": [], "refused": False, "format_error": False}


@pytest.mark.parametrize("question, scale", [
    ("What was Costco's net income in fiscal 2026, in millions of dollars?", 1e6),
    ("How many millions of dollars did Apple add to its total net sales?", 1e6),
    ("How large a charge did Nvidia take? Give billions of dollars.", 1e9),
    ("What were its total assets, in billions?", 1e9),
    ("What was its revenue in millions?", 1e6),
    ("What was Apple's revenue in fiscal 2024?", 1.0),
    ("How many employees did it have, about a million?", 1.0),
    ("Did it mention a million customers?", 1.0),
    # PR #161 review finding 5: the "US dollars" and "USD" forms
    ("What was its net income, in millions of US dollars?", 1e6),
    ("What was its net income, in millions of U.S. dollars?", 1e6),
    ("Give the charge in USD billions.", 1e9),
    ("What was its revenue in US dollars?", 1.0),
    ("How many billions of dollars did it spend?", 1e9),
    # PR #171 review: a narrower rule for counts scored this right answer wrong, so it was not kept
    ("What was the severance charge for headcount reductions? Give the answer in millions of dollars.", 1e6),
    ("How many dollars did it spend, in millions?", 1e6),
])
def test_the_unit_scale_follows_the_question(question, scale):
    assert _sa().unit_scale(question) == scale


def test_a_number_key_in_millions_takes_a_reply_in_full_units():
    sa = _sa()
    q = {"qid": "U-1", "answer_kind": "number", "answer": 9226,
         "question": "What was Costco's net income in fiscal 2026, in millions of dollars?"}
    assert sa.correct(q, _reply(9226000000))
    assert not sa.correct(q, _reply(9226))      # breaks the contract of answer.SYSTEM


def test_a_change_key_in_millions_takes_a_reply_in_full_units():
    sa = _sa()
    q = {"qid": "U-2", "answer_kind": "change", "answer": {"change": 62673, "from": 416161, "to": 478834},
         "question": "How many millions of dollars did Apple add to its total net sales?"}
    assert sa.correct(q, _reply(62673000000))
    assert not sa.correct(q, _reply(62673))


def test_a_negative_change_in_millions():
    sa = _sa()
    q = {"qid": "U-6", "answer_kind": "change", "answer": {"change": -3674, "from": 10000, "to": 6326},
         "question": "By how many millions of dollars did its net income change?"}
    assert sa.correct(q, _reply(-3674000000))
    assert not sa.correct(q, _reply(3674000000))


def test_a_key_already_in_full_units_under_a_unit_question_stops_the_scorer():
    """PR #161 review finding 1: scaling such a key again would score every right reply wrong,
    unseen in a sealed set. No real key with a unit question is near 1e7 (the largest is 62673)."""
    sa = _sa()
    q = {"qid": "U-7", "answer_kind": "number", "answer": 9226000000,
         "question": "What was Costco's net income, in millions of dollars?"}
    with pytest.raises(ValueError, match="U-7"):
        sa.correct(q, _reply(9226000000))


def test_a_key_in_billions_and_its_alternatives():
    sa = _sa()
    q = {"qid": "U-3", "answer_kind": "number", "answer": 4.5, "alternatives": [5.5],
         "question": "How large a charge did Nvidia take? Give billions of dollars."}
    assert sa.correct(q, _reply(4500000000))
    assert sa.correct(q, _reply(5500000000))
    assert not sa.correct(q, _reply(4.5))


def test_a_question_without_a_unit_and_a_ratio_are_unchanged():
    sa = _sa()
    plain = {"qid": "U-4", "answer_kind": "number", "answer": 391035000000,
             "question": "What were Apple's total net sales in fiscal 2024?"}
    assert sa.correct(plain, _reply(391035000000))
    ratio = {"qid": "U-5", "answer_kind": "number", "answer": 0.403, "tolerance_abs": 0.002,
             "question": "Net income divided by revenue, in millions? As a decimal to three places."}
    assert sa.correct(ratio, _reply(0.403))


def _jsonl(rel):
    return [json.loads(line) for line in (ROOT / rel).open(encoding="utf-8") if line.strip()]


@pytest.mark.parametrize("name", ["M2 test set", "M5 set", "draft", "M6 development"])
def test_no_question_of_the_older_sets_meets_the_rule_so_their_scores_do_not_change(name):
    sa = _sa()
    if name == "M5 set":
        try:
            qs = testset.load(ROOT, "m5")
        except testset.SealError as e:
            if "missing" not in str(e):
                raise
            pytest.skip("the M5 set is git-ignored and not in this checkout (checked in a local run)")
    else:
        qs = {"M2 test set": lambda: testset.load(ROOT, True),
              "draft": lambda: _jsonl("eval/questions_draft.jsonl"),
              "M6 development": lambda: _jsonl("eval/questions_m6_dev.jsonl")}[name]()
    assert [q["qid"] for q in qs if sa.unit_scale(q.get("question", "")) != 1.0] == []


def _lf(rel):
    return hashlib.sha256((ROOT / rel).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def test_the_m7_freeze_section_records_the_scorer_change_as_a_chain():
    """PR #161 review findings 2 and 4: a chain of steps per file, checked by one shared helper."""
    from freeze_records import m7_problems
    freeze = json.loads((ROOT / "eval" / "level3_freeze.json").read_text(encoding="utf-8"))
    steps = freeze["m7"]["changed"]["scripts/score_answers.py"]
    assert steps[0]["from"] == freeze["m6"]["files"]["scripts/score_answers.py"]
    assert steps[-1]["to"] == _lf("scripts/score_answers.py")
    assert steps[0]["task"] == "1" and "unit rule" in steps[0]["reason"]
    assert m7_problems() == []


def test_the_chain_check_takes_a_second_step_and_catches_a_broken_one():
    from freeze_records import chain_problem
    step1 = {"from": "a", "to": "b", "task": "1", "reason": "r"}
    step2 = {"from": "b", "to": "c", "task": "4", "reason": "r"}
    assert chain_problem("f", "a", {"f": [step1, step2]}, current="c") is None
    assert chain_problem("f", "a", {"f": [step1, {**step2, "from": "x"}]}, current="c")
    assert chain_problem("f", "a", {"f": [step1]}, current="c")
    assert chain_problem("f", "a", {"f": [{**step1, "reason": ""}]}, current="b")
    assert chain_problem("f", "a", {}, current="a") == "no m7 chain"


def test_m6_is_re_reported_under_the_unit_rule_next_to_the_frozen_figures():
    text = (ROOT / "eval" / "results" / "m6_t11_2026-12-03" / "compare_unit_rule.md").read_text(encoding="utf-8")
    for s in ("Level 4: 29 of 48", "Level 3 (AI router, M5): 26 of 48", "Level 2: 13 of 48",
              "Overall, SC-001: failed"):
        assert s in text, s
    frozen = (ROOT / "eval" / "results" / "m6_t11_2026-12-03" / "compare.md").read_text(encoding="utf-8")
    assert "Level 4: 28 of 48" in frozen       # the frozen record stays as it was
