"""The paid test of the answers (specs/007-search-tuning/answers.md). Made-up data, no database and no AWS call."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from botocore.exceptions import ConnectionClosedError, ConnectTimeoutError, EndpointConnectionError, ReadTimeoutError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import answer  # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Runtime:
    def __init__(self):
        self.calls = []

    def converse(self, **kw):
        self.calls.append(kw)
        return {"output": {"message": {"content": [{"text": '{"answer": "5", "value": 5}'}]}}, "stopReason": "end_turn",
                "usage": {"inputTokens": 1000, "outputTokens": 100}}


PRICES = {"m": {"input_per_million": 1.0, "output_per_million": 1.0}}


def test_the_paid_call_takes_another_prompt_and_keeps_the_versions_apart(tmp_path):
    """The reply of one version must never stand in for another (design check)."""
    r, file, rt = _load("m8_rerank"), tmp_path / "replies.jsonl", Runtime()
    for version in ("new/1", "new166/1", "new/2"):
        r.ask({"q": "text"}, "m", rt, file, PRICES, cap=1.0, version=version, system=answer.SYSTEM, max_tokens=800)
    assert len(rt.calls) == 3
    assert rt.calls[0]["system"][0]["text"] == answer.SYSTEM and rt.calls[0]["inferenceConfig"]["maxTokens"] == 800
    assert set(r.replies(file, "m", "new166/1")) == {"q"} and r.replies(file, "m") == {}


class Failing(Runtime):
    """Fails with each of these errors first, then answers."""

    def __init__(self, *errors):
        super().__init__()
        self.errors = list(errors)

    def converse(self, **kw):
        if self.errors:
            raise self.errors.pop(0)
        return super().converse(**kw)


def _ask(runtime, file, **kw):
    _load("m8_rerank").ask({"q": "text"}, "m", runtime, file, PRICES, cap=1.0, version="new/1", **kw)


def test_a_call_that_never_reached_aws_is_tried_again_and_paid_once(tmp_path):
    """The owner's yes of 4 Dec 2026: retries for short connection failures only."""
    file, waited = tmp_path / "replies.jsonl", []
    rt = Failing(EndpointConnectionError(endpoint_url="x"), ConnectTimeoutError(endpoint_url="x"))
    _ask(rt, file, waits=(5, 30), sleep=waited.append)
    rows = [json.loads(x) for x in file.read_text(encoding="utf-8").splitlines()]
    assert waited == [5, 30] and len(rows) == 1 and rows[0]["usd"] == pytest.approx(0.0011)


@pytest.mark.parametrize("error", [ReadTimeoutError(endpoint_url="x"), ConnectionClosedError(endpoint_url="x"), RuntimeError("throttled")])
def test_a_call_that_may_have_been_billed_is_never_repeated(tmp_path, error):
    file, waited = tmp_path / "replies.jsonl", []
    with pytest.raises(type(error)):
        _ask(Failing(error), file, waits=(5, 30), sleep=waited.append)
    assert waited == [] and json.loads(file.read_text(encoding="utf-8"))["usd"] > 0


def test_the_retries_end_and_other_tools_have_none(tmp_path):
    down = [EndpointConnectionError(endpoint_url="x") for _ in range(9)]
    rt, waited = Failing(*down), []
    with pytest.raises(EndpointConnectionError):
        _ask(rt, tmp_path / "a.jsonl", waits=(5, 30), sleep=waited.append)
    assert waited == [5, 30] and len(rt.errors) == 6
    rt = Failing(*down)
    with pytest.raises(EndpointConnectionError):
        _ask(rt, tmp_path / "b.jsonl")
    assert len(rt.errors) == 8


def test_only_questions_the_scorer_can_mark_are_asked():
    a = _load("m8_answers")
    keys = {"n": {"answer_kind": "number"}, "e": {"answer_kind": "explain"}, "c": {"answer_kind": "choice", "source": "m5"},
            "r": {"answer_kind": "choice", "source": "draft"}}
    assert [q for q in keys if a.markable(keys[q])] == ["n", "r"]


def test_an_open_m8_question_is_scored_with_its_own_key():
    a = _load("m8_answers")
    key = {"id": "M8-T-01", "question": "How much, in billions of dollars?", "answer_kind": "number", "answer": 2.0,
           "alternatives": [1.997], "ticker": "AAPL"}
    q = a.key_of(key, "m8")
    assert q["qid"] == "M8-T-01"
    assert a.right(q, '{"answer": "USD 1.997 billion", "value": 1997000000}') is True
    assert a.right(q, '{"answer": "no", "value": 3000000000}') is False
    assert a.right(q, "not JSON") is False


@pytest.mark.parametrize("reply, right", [
    ('{"answer": "There were 28,000 holders of record.", "value": null}', True),
    ('{"answer": "About 4.5 million customers.", "value": null}', True),
    ('{"answer": "There were 30,000 holders of record.", "value": null}', False),
    ('{"answer": "There were 28,000 holders of record.", "value": 5}', False),        # the field decides when it is filled
    ('{"answer": "28,000 holders", "value": null, "refused": true}', False),
    ("not JSON", False)])
def test_a_right_number_that_stands_only_in_the_text_counts(reply, right):
    """The scorer reads the value field. A reply with the field empty states its number in the text (swarm test, PR #176)."""
    a = _load("m8_answers")
    key = {"qid": "q", "question": "How many holders?", "answer_kind": "number", "answer": 28000.0, "alternatives": [4_500_000.0]}
    assert a.right_or_stated(key, reply) is right


@pytest.mark.parametrize("key, text, right", [
    (10.0, "As described in the 10-K.", False), (3.0, "Sales fell in Q3.", False), (2030.0, "In fiscal 2025 it rose.", False),
    (25.0, "FY25 was good.", False), (2030.0, "It has 2,030 stores.", True), (5.5, "It rose by 5.5 percent.", True), (28000.0, 28000, True)])
def test_only_a_number_on_its_own_counts(key, text, right):
    """Review of PR #178: "10-K", "Q3" and a year are not answers, and an answer may be a number in the reply."""
    a = _load("m8_answers")
    q = {"qid": "q", "question": "How many?", "answer_kind": "number", "answer": key}
    assert a.right_or_stated(q, json.dumps({"answer": text, "value": None})) is right


def test_a_value_in_the_unit_the_question_names_counts():
    """Review of PR #178: a reply of 4.5 to "in billions" counted as wrong for one version and right for another."""
    a = _load("m8_answers")
    q = {"qid": "q", "question": "How much, in billions of dollars?", "answer_kind": "number", "answer": 4.5}
    assert a.right_or_stated(q, '{"answer": "4.5 billion", "value": 4.5}') is True
    assert a.right_or_stated(q, '{"answer": "4.5 billion", "value": 4500000000}') is True
    assert a.right_or_stated(q, '{"answer": "5.5 billion", "value": 5.5}') is False
    plain = {**q, "question": "How much?"}
    assert a.right_or_stated(plain, '{"answer": "4.5", "value": 5.5}') is False


def test_the_text_rule_is_for_numbers_only():
    a = _load("m8_answers")
    key = {"qid": "q", "question": "Which?", "answer_kind": "terms", "answer": ["cloud"]}
    assert a.right_or_stated(key, '{"answer": "cloud", "value": null}') is True
    assert a.right_or_stated(key, '{"answer": "5", "value": null}') is False


def test_a_difference_counts_only_when_the_repeat_shows_it_too():
    a = _load("m8_answers")
    old = {"a": True, "b": False, "c": False, "d": True}
    new = {"a": True, "b": True, "c": True, "d": False}
    assert a.differing(old, new) == ["b", "c", "d"]
    r = a.settled(old, new, {"b": False, "c": True, "d": True}, {"b": True, "c": True, "d": False})
    assert (r["wins"], r["losses"], r["n"]) == (1, 1, 4)        # c: the old side was right in the repeat, so it is no win


def test_more_text_runs_first_where_it_can_win():
    a = _load("m8_answers")
    found = {"new": {"a": True, "b": False, "c": False}, "new166": {"a": True, "b": True, "c": False}}
    assert a.can_win(found, "new166") == ["b"]


def test_an_unfinished_step_does_not_look_like_a_failed_one():
    """PR #175 review: Claude read a half-finished version as a fail and told the owner so."""
    a = _load("m8_answers")
    new = {"a": False, "b": False, "c": True}
    assert a.gain(["a", "b", "c"], new, {"a": True}) is None
    assert a.gain(["a", "b", "c"], new, {"a": True, "b": True, "c": True}) == 2
    assert "not finished" in a.gain_line("new166", ["a", "b"], new, {"a": True})
    assert "1 more right" in a.gain_line("new166", ["a", "b"], new, {"a": True, "b": False})


def test_saved_replies_are_not_reused_for_another_text(tmp_path):
    """PR #175 review: a rebuilt search must not get the old answers."""
    a, file = _load("m8_answers"), tmp_path / "texts.json"
    a.check_texts(file, {"new": {"q": "text"}})
    a.check_texts(file, {"new": {"q": "text"}, "more": {"q": "longer text"}})
    with pytest.raises(SystemExit, match="more"):
        a.check_texts(file, {"new": {"q": "text"}, "more": {"q": "other text"}})


@pytest.mark.parametrize("wins,losses,passes", [(3, 0, True), (2, 0, False), (5, 3, False), (5, 2, True)])
def test_more_text_needs_3_more_wins_than_losses(wins, losses, passes):
    assert _load("m8_answers").more_text_passes({"wins": wins, "losses": losses}) is passes


def test_a_paid_run_needs_the_flag_and_the_limit_is_the_approved_one():
    a = _load("m8_answers")
    assert a.CAP == 1.60
    assert a.parse_args(["--step", "1"]).confirm_cost is False
    with pytest.raises(SystemExit):
        a.parse_args(["--step", "9"])


def test_the_text_of_each_version_is_in_the_design():
    a = _load("m8_answers")
    design = (ROOT / "specs" / "007-search-tuning" / "answers.md").read_text(encoding="utf-8")
    assert list(a.VERSIONS) == ["today", "new", "new116", "new166"]
    assert all(f"| `{v}` |" in design for v in a.VERSIONS)
    assert [a.VERSIONS[v] for v in ("new", "new116", "new166")] == [1.0, 1.16, 1.66]
    json.dumps(a.VERSIONS)
