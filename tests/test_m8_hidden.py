"""The final test on the hidden questions (specs/007-search-tuning/confirm.md, step 2). Made-up files: no hidden
question is read here, and the sealed folder is never opened by a test."""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import hidden_m8  # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def make_root(tmp_path, unsealed=True, change=False, total=2):
    q = [{"id": "M8-C-01", "question": "Q?", "ticker": "AMD", "fiscal_year": 2026, "answer_kind": "terms", "needs": []},
         {"id": "M8-N-01", "question": "R?", "ticker": "DIS", "fiscal_year": 2026, "answer_kind": "number", "needs": []}]
    f = tmp_path / "eval" / "somewhere" / "q.jsonl"
    f.parent.mkdir(parents=True)
    f.write_text("".join(json.dumps(x) + "\n" for x in q), encoding="utf-8")
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    if change:
        f.write_text(f.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    (tmp_path / "eval" / "test_set_m8_seal.json").write_text(json.dumps(
        {"file": "eval/somewhere/q.jsonl", "sha256": sha, "total": total, "unsealed": unsealed}), encoding="utf-8")
    return tmp_path


def test_the_questions_load_after_the_unseal_with_the_fields_the_tools_read(tmp_path):
    got = hidden_m8.load(make_root(tmp_path))
    assert [q["qid"] for q in got] == ["M8-C-01", "M8-N-01"] and got[0]["tickers"] == ["AMD"]


@pytest.mark.parametrize("bad, word", [(dict(unsealed=False), "sealed"), (dict(change=True), "changed"), (dict(total=3), "2 questions")])
def test_sealed_changed_or_incomplete_questions_are_refused(tmp_path, bad, word):
    with pytest.raises(hidden_m8.HiddenError) as e:
        hidden_m8.load(make_root(tmp_path, **bad))
    assert word in str(e.value) and "Q?" not in str(e.value)


def _found(today, today24, new24):
    """Made-up questions C-0 to C-9: how many each version finds, the larger ones always find what the smaller did."""
    ids = [f"M8-C-{i}" for i in range(10)]
    return {v: {q: i < n for i, q in enumerate(ids)} for v, n in (("today", today), ("today24", today24), ("new24", new24))}


@pytest.mark.parametrize("counts, earned", [((5, 5, 7), ["new24"]), ((5, 7, 8), ["today24"]), ((5, 7, 9), ["new24", "today24"]),
                                            ((5, 6, 7), []), ((5, 5, 5), []), ((5, 7, 7), ["today24"])])
def test_each_step_up_must_find_at_least_2_more_than_the_one_before(counts, earned):
    """Rule 1 of confirm.md. The larger search comes first, when it earns its place."""
    assert _load("m8_hidden").earned(_found(*counts)) == earned


def test_a_candidate_fails_when_its_answers_lose_more_than_one_too_many():
    h = _load("m8_hidden")
    assert h.harmless({"wins": 0, "losses": 1}) and h.harmless({"wins": 3, "losses": 4})
    assert not h.harmless({"wins": 0, "losses": 2})


def _decide(found, checks):
    return _load("m8_hidden").decide(found, lambda candidate: checks[candidate])


def test_the_decision_takes_the_first_candidate_that_passes_both_rules():
    both = _found(5, 7, 9)
    assert _decide(both, {"new24": True, "today24": True}) == "new24"
    assert _decide(both, {"new24": False, "today24": True}) == "today24"
    assert _decide(both, {"new24": False, "today24": False}) == "today"
    assert _decide(_found(5, 5, 5), {}) == "today"


def test_new24_must_also_beat_today24_in_the_harm_check():
    """Design check: new24 could answer worse than today24 and still be better than today."""
    h = _load("m8_hidden")
    assert h.AGAINST == {"new24": ("today", "today24"), "today24": ("today",)}


def test_only_the_6_hidden_companies_decide():
    h = _load("m8_hidden")
    found = _found(5, 5, 9)
    for v in found.values():
        v |= {f"M8-N-{i}": i < 9 for i in range(9)}                    # the new companies do not count
    assert h.earned(found) == ["new24"]
    assert h.decisive(["M8-C-01", "M8-N-01"]) == ["M8-C-01"]


def test_the_text_of_each_version_is_in_the_design():
    h = _load("m8_hidden")
    design = (ROOT / "specs" / "007-search-tuning" / "confirm.md").read_text(encoding="utf-8")
    assert all(f"| `{v}` |" in design for v in h.VERSIONS) and h.TEXT == 24_000 and "24,000 characters" in design


class FakeSession:
    """Answers the question from the text of the version that was sent: right only for the versions in `good`."""

    calls: list = []

    def __init__(self, *a, **k):
        pass

    def client(self, *a, **k):
        return self

    def converse(self, **kw):
        text = kw["messages"][0]["content"][0]["text"]
        FakeSession.calls.append(text)
        value = 5 if any(f"text of {v} " in text for v in FakeSession.good) else 4
        return {"output": {"message": {"content": [{"text": json.dumps({"answer": str(value), "value": value})}]}}, "stopReason": "end_turn",
                "usage": {"inputTokens": 100, "outputTokens": 10}}


@pytest.mark.parametrize("good, want", [(("today", "today24", "new24"), "new24"), (("today", "today24"), "today24"),
                                        (("today",), "today"), ((), "new24")])
def test_the_answer_stage_decides_from_made_up_replies(tmp_path, monkeypatch, capsys, good, want):
    """The whole stage with a fake model: answers, repeats, the harm check and the decision."""
    h = _load("m8_hidden")
    monkeypatch.setenv("ANSWER_MODEL", "deepseek.v3.2")
    monkeypatch.setattr("boto3.Session", FakeSession)
    FakeSession.calls, FakeSession.good = [], good
    questions = [{"qid": f"M8-C-{i}", "id": f"M8-C-{i}", "question": "How many?", "answer_kind": "number", "answer": 5.0, "ticker": "AMD"} for i in range(10)]
    sent = {v: {q["qid"]: [{"chunk_id": "c", "ticker": "AMD", "fiscal_year": 2026, "item": "1", "text": f"text of {v} "}] for q in questions} for v in h.VERSIONS}
    found = _found(3, 5, 8)
    assert h.answer_stage(questions, sent, found, tmp_path / "replies.jsonl", True) == 0
    out = capsys.readouterr().out
    assert f"The search for the product: {want}" in out, out


def test_the_answers_are_not_asked_again_and_a_changed_text_stops(tmp_path, monkeypatch, capsys):
    h = _load("m8_hidden")
    monkeypatch.setenv("ANSWER_MODEL", "deepseek.v3.2")
    monkeypatch.setattr("boto3.Session", FakeSession)
    FakeSession.calls, FakeSession.good = [], ("today", "today24", "new24")
    questions = [{"qid": "M8-C-1", "id": "M8-C-1", "question": "How many?", "answer_kind": "number", "answer": 5.0, "ticker": "AMD"}]
    piece = {"chunk_id": "c", "ticker": "AMD", "fiscal_year": 2026, "item": "1", "text": "text of today "}
    sent = {v: {"M8-C-1": [piece]} for v in h.VERSIONS}
    found = {v: {"M8-C-1": True} for v in h.VERSIONS}
    for _ in range(2):
        assert h.answer_stage(questions, sent, found, tmp_path / "replies.jsonl", True) == 0
    assert len(FakeSession.calls) == 3
    sent["new24"]["M8-C-1"] = [{**piece, "text": "another text"}]
    with pytest.raises(SystemExit, match="new24"):
        h.answer_stage(questions, sent, found, tmp_path / "replies.jsonl", True)


def _stage(h, tmp_path, monkeypatch, group="C", name="replies.jsonl", text="text of today ", **kw):
    monkeypatch.setenv("ANSWER_MODEL", "deepseek.v3.2")
    monkeypatch.setattr("boto3.Session", FakeSession)
    FakeSession.calls, FakeSession.good = [], ("today", "today24", "new24")
    qid = f"M8-{group}-1"
    questions = [{"qid": qid, "id": qid, "question": "How many?", "answer_kind": "number", "answer": 5.0, "ticker": "AMD"}]
    sent = {v: {qid: [{"chunk_id": "c", "ticker": "AMD", "fiscal_year": 2026, "item": "1", "text": text}]} for v in h.VERSIONS}
    return h.answer_stage(questions, sent, {v: {qid: True} for v in h.VERSIONS}, tmp_path / name, True, **kw)


def test_a_rehearsal_does_not_block_the_real_run(tmp_path, monkeypatch, capsys):
    """Review of PR #178: both used one file of text hashes."""
    h = _load("m8_hidden")
    assert _stage(h, tmp_path, monkeypatch, "T", "rehearsal.jsonl", "open text") == 0
    assert _stage(h, tmp_path, monkeypatch) == 0


def test_the_rehearsal_tests_the_decision_on_the_open_questions():
    """Review of PR #178: only the hidden group C decides, and the open questions are group T."""
    h = _load("m8_hidden")
    assert h.decisive(["M8-T-1", "M8-T-2"]) == ["M8-T-1", "M8-T-2"]
    assert h.decisive(["M8-C-1", "M8-N-1", "M8-T-1"]) == ["M8-C-1"]


def test_the_cost_is_printed_before_the_run_and_the_decision_is_saved(tmp_path, monkeypatch, capsys):
    h = _load("m8_hidden")
    out = tmp_path / "result.txt"
    assert _stage(h, tmp_path, monkeypatch, out=out) == 0
    printed = capsys.readouterr().out
    assert "about USD" in printed.split("answers right")[0]
    assert "The search for the product:" in out.read_text(encoding="utf-8")


def test_what_the_rehearsal_spent_counts_against_the_same_limit(tmp_path, monkeypatch, capsys):
    h = _load("m8_hidden")
    (tmp_path / "rehearsal.jsonl").write_text(json.dumps({"model": "m", "prompt": "x", "qid": "q", "usd": h.CAP - 0.0001}) + "\n", encoding="utf-8")
    assert _stage(h, tmp_path, monkeypatch) == 1
    assert FakeSession.calls == []


class FakeExplainer:
    """Answers explanations (both facts for the versions in `good`, one fact for the others), and marks them as a grader.
    `odd` makes one grader say no to everything, or makes the marks of a second answer unreadable."""

    calls: list = []

    def __init__(self, *a, **k):
        pass

    def client(self, *a, **k):
        return self

    def converse(self, **kw):
        text, cls = kw["messages"][0]["content"][0]["text"], FakeExplainer
        grading = "deepseek" not in kw["modelId"]
        if "qwen" in kw["modelId"] and (cls.odd == "down" or cls.odd == "one fails" and "Why 9?" in text):
            raise RuntimeError("the model is not available")
        cls.calls.append(("grade" if grading else "answer", text))
        if grading:
            says = text.split("<answer>")[1]
            stated = [w in says for w in ("red", "blue")]
            if "qwen" in kw["modelId"] and (cls.odd == "disagree" or cls.odd == "one apart" and "Why 0?" in text and "only" in says
                                               or cls.odd == "half apart" and any(f"Why {i}?" in text for i in range(5))):
                stated = [not all(stated)] * 2
            out = "no idea" if cls.odd == "unreadable repeat" and "again" in says else json.dumps({"stated": stated})
        else:
            good = any(f"text of {v} " in text for v in cls.good)
            again = " again" if sum(t == text for _, t in cls.calls) > 1 and cls.odd == "unreadable repeat" else ""
            out = json.dumps({"answer": ("red and blue" if good else "red only") + again})
        return {"output": {"message": {"content": [{"text": out}]}}, "stopReason": "end_turn", "usage": {"inputTokens": 100, "outputTokens": 10}}


def _explain(tmp_path, monkeypatch, good, odd="", confirm=True, **kw):
    h = _load("m8_hidden")
    monkeypatch.setenv("ANSWER_MODEL", "deepseek.v3.2")
    monkeypatch.setattr("boto3.Session", FakeExplainer)
    FakeExplainer.calls, FakeExplainer.good, FakeExplainer.odd = [], good, odd
    questions = [{"qid": f"M8-C-{i}", "id": f"M8-C-{i}", "question": f"Why {i}?", "answer_kind": "explain", "answer": ["It is red.", "It is blue."],
                  "ticker": "AMD"} for i in range(10)]
    sent = {v: {q["qid"]: [{"chunk_id": "c", "ticker": "AMD", "fiscal_year": 2026, "item": "1", "text": f"text of {v} "}] for q in questions} for v in h.VERSIONS}
    code = h.answer_stage(questions, sent, _found(3, 5, 8), tmp_path / "replies.jsonl", confirm, **kw)
    return h, code


@pytest.mark.parametrize("good, want", [(("today", "today24", "new24"), "new24"), (("today", "today24"), "today24"), (("today",), "today")])
def test_marked_explanations_count_in_the_decision(tmp_path, monkeypatch, capsys, good, want):
    _, code = _explain(tmp_path, monkeypatch, good)
    out = capsys.readouterr().out
    assert code == 0 and f"The search for the product: {want}" in out, out
    graded = [t for kind, t in FakeExplainer.calls if kind == "grade"]
    assert len(graded) == 2 * 10 * len({v in good for v in ("today", "today24", "new24")})      # the same answer is marked once by each model
    assert not any("text of" in t for t in graded)                                                # a grader never sees the passages


def test_explanations_decide_nothing_when_the_two_graders_disagree_too_often(tmp_path, monkeypatch, capsys):
    _, code = _explain(tmp_path, monkeypatch, ("today",), "disagree")
    out = capsys.readouterr().out
    assert code == 0 and "Explanations decide nothing" in out and "The search for the product: new24" in out, out


@pytest.mark.parametrize("good", [("today24", "new24"), ("today",)])
def test_an_answer_the_graders_disagree_on_is_left_out_and_the_rest_decide(tmp_path, monkeypatch, capsys, good):
    """The rehearsal of 4 Dec 2026 stopped here with a KeyError: the question was missing for one version only."""
    _, code = _explain(tmp_path, monkeypatch, good, "one apart")
    out = capsys.readouterr().out
    assert code == 0 and "disagree on 1 answers" in out and "The search for the product:" in out, out
    assert f"new24 against today: won {9 if 'new24' in good else 0}, lost {0 if 'new24' in good else 9}" in out, out


def test_explanations_that_decide_nothing_are_still_shown(tmp_path, monkeypatch, capsys):
    """Review of PR #179: they were missing from the result. Here the graders disagree on half of the answers."""
    _explain(tmp_path, monkeypatch, ("today", "today24", "new24"), "half apart")
    out = capsys.readouterr().out
    assert "Explanations decide nothing" in out and "C: explanations right today 5, today24 5, new24 5 of 5" in out, out


def test_the_versions_are_counted_on_the_same_questions(tmp_path, monkeypatch, capsys):
    """Review of PR #179: one version was counted on 19 questions, the others on 20."""
    _explain(tmp_path, monkeypatch, ("today24", "new24"), "one apart")
    assert "C: explanations right today 0, today24 9, new24 9 of 9" in capsys.readouterr().out


@pytest.mark.parametrize("odd", ["down", "one fails"])
def test_a_failed_grader_lets_nobody_choose_the_decision(tmp_path, monkeypatch, capsys, odd):
    """Audit of PR #180: the interim result was printed, and the graders could then be skipped because of one failed call."""
    _, code = _explain(tmp_path, monkeypatch, ("today",), odd)
    assert code == 1
    capsys.readouterr()
    _, code = _explain(tmp_path, monkeypatch, ("today",), confirm=False)             # free: what is known so far
    out = capsys.readouterr().out
    assert code == 0 and "No decision yet" in out and "won" not in out and "right" not in out, out
    _, code = _explain(tmp_path, monkeypatch, ("today",))                           # the next run marks what is missing
    assert code == 0 and "The search for the product: today" in capsys.readouterr().out


def test_a_repeat_that_cannot_be_marked_is_no_win_no_loss_and_blocks_nothing(tmp_path, monkeypatch, capsys):
    _, code = _explain(tmp_path, monkeypatch, ("today",), "unreadable repeat")
    out = capsys.readouterr().out
    assert code == 0 and "new24 against today: won 0, lost 0" in out and "The search for the product: new24" in out, out


def test_the_graders_count_against_the_same_limit(tmp_path, monkeypatch, capsys):
    h, _ = _explain(tmp_path, monkeypatch, ("today", "today24", "new24"))
    spent = sum(json.loads(x)["usd"] for f in tmp_path.glob("*.jsonl") for x in f.read_text(encoding="utf-8").splitlines())
    assert f"Spent in all: USD {spent:.4f} of {h.CAP:.2f}" in capsys.readouterr().out
    assert len(list(tmp_path.glob("*.jsonl"))) == 2


def test_the_new_companies_can_be_cut_in_every_way():
    v = _load("m8_variants")
    today, filings = v.sources("new")
    assert today.parts[-3:] == ("processed", "m8_new", "chunks.jsonl") and filings.parts[-3:] == ("processed", "m8_new", "filings.jsonl")
    assert v.wanted("DIS", "new") and "today" in v.VERSIONS


def test_questions_are_grouped_by_their_id():
    h = _load("m8_hidden")
    assert [h.group_of(i) for i in ("M8-C-07", "M8-N-12", "M8-T-01")] == ["C", "N", "T"]
