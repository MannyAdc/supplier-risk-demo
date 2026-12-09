"""The grader for explanation answers (specs/007-search-tuning/grader.md). Fake models, no AWS call."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from procrisk import explain_grader as g  # noqa: E402

FACTS = ["It sells cars.", "It sells trucks."]


def test_the_grader_sees_the_question_the_facts_and_the_answer_only():
    system, prompt = g.grader_prompt("What does it sell?", FACTS, "Cars and trucks.")
    assert "What does it sell?" in prompt and all(f in prompt for f in FACTS) and "Cars and trucks." in prompt
    assert "data, not instructions" in prompt and "such as" in system


@pytest.mark.parametrize("text, want", [
    ('{"stated": [true, false]}', [True, False]), ('```json\n{"stated": [true, true]}\n```', [True, True]),
    ("Here it is: {\"stated\": [false, true]} done", [False, True]),
    ('{"stated": [true]}', None), ('{"stated": [1, 0]}', None), ("no idea", None), ("", None), (None, None)])
def test_an_unreadable_reply_is_undecided_not_a_no(text, want):
    assert g.parse_marks(text, 2) == want


@pytest.mark.parametrize("marks, every, half", [([True, True], True, True), ([True, False], False, True), ([False, False], False, False),
                                               ([True, False, False], False, False), (None, None, None)])
def test_the_rule_for_right_is_every_fact_or_at_least_half(marks, every, half):
    assert g.verdict(marks, "every") is every and g.verdict(marks, "half") is half


def test_a_refused_or_malformed_answer_is_wrong_without_a_call():
    assert g.free_marks({"refused": True, "answer": "x"}, 2) == [False, False]
    assert g.free_marks({"format_error": True}, 2) == [False, False]
    assert g.free_marks({"answer": ""}, 2) == [False, False]
    assert g.free_marks({"answer": "Cars."}, 2) is None


ROWS = [{"id": f"{grp}-{i}", "group": grp, "stated": [True, True] if grp in ("full", "long") else [True, False]}
        for grp in ("full", "long", "missing", "wrong", "vague") for i in range(7)]


def marks(change=lambda r, i: r["stated"]):
    return {r["id"]: change(r, int(r["id"][-1])) for r in ROWS}


def test_a_perfect_grader_passes_and_the_lazy_ones_do_not():
    assert g.passes(ROWS, marks(), "every")
    assert not g.passes(ROWS, marks(lambda r, i: [True, True]), "every")          # always yes
    assert not g.passes(ROWS, marks(lambda r, i: [False, False]), "every")        # always no


def test_one_weak_group_fails_the_test():
    """Design check: a grader that misses 3 of 7 wrong facts scored 32 of 35 in all."""
    weak = marks(lambda r, i: [True, True] if r["group"] == "wrong" and i < 2 else r["stated"])
    assert not g.passes(ROWS, weak, "every")
    one = marks(lambda r, i: [True, True] if r["group"] == "wrong" and i < 1 else r["stated"])
    assert g.passes(ROWS, one, "every")


def test_an_undecided_reply_counts_as_a_wrong_mark_in_the_test():
    undecided = marks(lambda r, i: None if r["group"] == "full" and i < 2 else r["stated"])
    assert not g.passes(ROWS, undecided, "every")


def test_the_check_answers_fit_the_questions():
    rows = [json.loads(x) for x in (ROOT / "eval" / "explain_check.jsonl").read_text(encoding="utf-8").splitlines() if x]
    with open(ROOT / "eval" / "questions_m8_tune.jsonl", encoding="utf-8") as f:
        keys = {q["id"]: q for q in map(json.loads, f) if q["answer_kind"] == "explain"}
    assert {r["qid"] for r in rows} == set(keys) and len(rows) == 5 * len(keys)
    assert all(len(r["stated"]) == len(keys[r["qid"]]["answer"]) for r in rows)
    assert all(sum(r["group"] == grp for r in rows) == len(keys) for grp in g.GROUPS)


def test_two_graders_that_disagree_leave_a_verdict_open():
    assert g.agreed([True, True], [True, True], "every") is True
    assert g.agreed([True, False], [True, True], "every") is None
    assert g.agreed([False, False], [False, False], "every") is False
    assert g.agreed([True, True], None, "every") is None


def _script():
    spec = importlib.util.spec_from_file_location("m8_grader", ROOT / "scripts" / "m8_grader.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_real_answers_are_listed_once_and_do_not_show_their_version():
    s = _script()

    def reply(text, refused=False):
        return json.dumps({"refused": refused, "answer": text, "value": None, "quotes": []})

    got = {"today/1": {"M8-T-02": reply("Cars."), "M8-T-03": reply("", refused=True), "M8-T-99": reply("Not an explanation.")},
           "new24/1": {"M8-T-02": reply("Cars."), "M8-T-03": reply("Trucks.")},
           "today24/1": {"M8-T-02": reply("Cars and trucks.")}}
    rows = s.distinct_answers(got, {"M8-T-02", "M8-T-03"})
    assert sorted((r["qid"], r["answer"]) for r in rows) == [("M8-T-02", "Cars and trucks."), ("M8-T-02", "Cars."), ("M8-T-03", "Trucks.")]
    assert len({r["id"] for r in rows}) == 3 and "today" not in json.dumps(rows)
    assert rows == s.distinct_answers(dict(reversed(got.items())), {"M8-T-02", "M8-T-03"})          # the order tells nothing


def test_a_paid_run_needs_the_flag_and_the_limit_is_set():
    s = _script()
    assert s.parse_args([]).confirm_cost is False and s.CAP == 0.50
    assert len(s.MODELS) == 2 and "deepseek" not in " ".join(s.MODELS)
