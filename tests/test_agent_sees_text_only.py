"""The Level 3 agent sees only the question text (FR-011, task T006).

- run_level3 takes a plain str and nothing derived from the stored question record.
- level3_call turns a question record into a call. It may read qid and qtype (for the log)
  and question (the text). A guarded record raises on any other field, so reading the answer,
  evidence, options, alternatives, tickers, fiscal years or any other stored field fails.
"""
import inspect
import json
import sys
from collections.abc import Mapping
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import procrisk.agent as agent  # noqa: E402
from procrisk.agent import level3_call, run_level3  # noqa: E402

ALLOWED = {"qid", "qtype", "question"}
FORBIDDEN = {"tickers", "fiscal_years", "answer", "answer_kind", "evidence", "key_source",
             "needs_review", "note", "alternatives", "alternative_evidence", "options",
             "mention_pattern", "tolerance_abs"}


class GuardedRecord(Mapping):
    """A question record that raises when any field outside ALLOWED is read."""

    def __init__(self, data):
        self._data = dict(data)
        self.read = []

    def __getitem__(self, key):
        if key not in ALLOWED:
            raise AssertionError(f"the agent side read the stored field {key!r}")
        self.read.append(key)
        return self._data[key]

    def __iter__(self):
        raise AssertionError("the agent side iterated over the whole record")

    def __len__(self):
        return len(self._data)


def dev_questions():
    path = ROOT / "eval" / "questions_draft.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class TextWithExtras(str):
    pass


def test_the_guard_raises_on_every_forbidden_field():
    record = GuardedRecord({k: "x" for k in ALLOWED | FORBIDDEN})
    for key in sorted(FORBIDDEN):
        with pytest.raises(AssertionError):
            record[key]
        with pytest.raises(AssertionError):
            record.get(key)
    with pytest.raises(AssertionError):
        list(record)
    with pytest.raises(AssertionError):
        dict(record)
    assert record.read == []


def test_development_records_hold_the_forbidden_fields():
    for q in dev_questions():
        assert ALLOWED | FORBIDDEN == set(q), q["qid"]


@pytest.mark.parametrize("bad", [None, 42, b"bytes", ["a question"], {"question": "a question"}])
def test_run_level3_refuses_anything_but_a_string(bad):
    with pytest.raises(TypeError):
        run_level3(bad)


def test_run_level3_refuses_a_str_subclass_that_could_carry_extras():
    text = TextWithExtras("Did Apple mention tariffs?")
    text.answer = "yes"
    with pytest.raises(TypeError):
        run_level3(text)


@pytest.mark.parametrize("blank", ["", "   ", "\n"])
def test_run_level3_refuses_blank_text(blank):
    with pytest.raises(ValueError):
        run_level3(blank)


def test_run_level3_takes_only_the_question_text_and_its_dependencies():
    # T009 added deps: search, model and filings wiring, with no question fields
    # (tests/test_agent_graph.py checks the field names).
    assert list(inspect.signature(run_level3).parameters) == ["question_text", "deps"]


def test_level3_call_takes_only_the_record_and_the_dependencies():
    # No runner parameter, so a caller cannot pass the record in through a closure.
    assert list(inspect.signature(level3_call).parameters) == ["record", "deps"]


def test_level3_call_reads_only_the_allowed_fields_and_passes_only_the_text(monkeypatch):
    seen = []

    def spy(*args, **kwargs):
        seen.append((args, kwargs))
        return {"answer": "spy"}

    monkeypatch.setattr(agent, "run_level3", spy)
    deps = object()
    questions = dev_questions()
    assert len(questions) == 148  # the documented development count (data-model.md)
    for q in questions:
        record = GuardedRecord(q)
        call = level3_call(record, deps=deps)
        assert call.qid == q["qid"] and call.qtype == q["qtype"]
        assert call.result == {"answer": "spy"}
        args, kwargs = seen[-1]
        assert args == (q["question"],) and type(args[0]) is str and kwargs == {"deps": deps}
        assert record.read == ["qid", "qtype", "question"]
    assert len(seen) == 148
