"""All five levels on the same questions (specs/007-search-tuning/levels.md). Made-up questions and a made-up AI model:
no hidden question is read here, and nothing is paid."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from procrisk import retrieve, search_text  # noqa: E402
from procrisk.agent.budget import RunBudget  # noqa: E402

ALIASES = {"AAPL": ["Apple"], "DIS": ["Walt Disney"]}
FILINGS = [{"accession": f"{t}-{y}", "ticker": t, "fiscal_year": y} for t in ALIASES for y in (2024, 2025)]
MODEL = "deepseek.v3.2"


@pytest.fixture
def tool():
    spec = importlib.util.spec_from_file_location("m8_levels", ROOT / "scripts" / "m8_levels.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def question(n, kind="number", ticker="DIS", group="C"):
    return {"qid": f"M8-{group}-{n:02d}", "id": f"M8-{group}-{n:02d}", "question": f"How many employees did Walt Disney have in fiscal 2025? ({n})",
            "ticker": ticker, "tickers": [ticker], "fiscal_year": 2025, "answer_kind": kind, "answer": 42.0 if kind == "number" else ["a fact"],
            "alternatives": [], "needs": []}


class Runtime:
    """Answers every call with the same JSON. Also the router's call: it cannot use the reply, so it takes the Level 2 path."""

    def __init__(self, value=42, fail_at=None):
        self.value, self.fail_at, self.prompts = value, fail_at, []

    def converse(self, **kwargs):
        self.prompts.append(kwargs["system"][0]["text"] + kwargs["messages"][0]["content"][0]["text"])
        if self.fail_at == len(self.prompts):
            raise RuntimeError("ThrottlingException")
        text = json.dumps({"answer": f"{self.value} people.", "value": self.value, "quotes": [], "refused": False})
        return {"output": {"message": {"content": [{"text": text}]}}, "usage": {"inputTokens": 1000, "outputTokens": 50}, "stopReason": "end_turn"}


@pytest.fixture
def bench(tool, monkeypatch):
    """The real levels, on a made-up search. `sent` is the number of passages of each search."""
    sent = []

    def rows(n):
        sent.append(n)
        return [{"chunk_id": f"c{i}", "accession": "DIS-2025", "ticker": "DIS", "fiscal_year": 2025, "item": "1", "text": "x" * 100} for i in range(n)]
    monkeypatch.setattr(retrieve, "level1", lambda conn, v, dims, k, exact=False: rows(k))
    monkeypatch.setattr(search_text, "level2_text", lambda conn, text, v, dims, k, aliases, exact=True: (rows(12), retrieve.extract_filters(text, aliases)))

    def make(runtime, cap=1.0):
        b = tool.Bench(conn=None, runtime=runtime, model=MODEL, vector_for=lambda t: "[0]", aliases=ALIASES, filings=FILINGS,
                       texts={f["accession"]: "x" for f in FILINGS}, budget=RunBudget(cap))
        b.sent = sent
        return b
    return make


def test_every_level_answers_as_the_product_does(tool, bench):
    b = bench(Runtime())
    got = {level: tool.answer_one(level, question(1), b) for level in tool.LEVELS}
    assert b.sent == [8, 12, 12, 12]                                # Level 0 searches nothing
    assert [got[n]["calls"] for n in tool.LEVELS] == [1, 1, 1, 2, 2]  # the router's call counts
    assert [got[n]["path"] for n in (3, 4)] == ["level2", "level2"]
    assert all(tool.paid_answers.right_or_stated(tool.key(question(1)), r["text"]) for r in got.values())
    assert all(r["seconds"] >= 0 for r in got.values())


def test_a_search_that_finds_nothing_is_refused_without_a_call(tool, bench, monkeypatch):
    """As in the product. Otherwise the AI answers from memory, and Level 2 gets the credit (code audit 2)."""
    b = bench(Runtime())
    monkeypatch.setattr(retrieve, "level1", lambda *a, **k: [])
    monkeypatch.setattr(search_text, "level2_text", lambda *a, **k: ([], retrieve.extract_filters("x", {})))
    for level in (1, 2):
        got = tool.answer_one(level, question(1), b)
        assert got["refused"] and got["calls"] == 0 and b.runtime.prompts == []
    assert not tool.paid_answers.right_or_stated(tool.key(question(1)), got["text"])


def test_the_routers_know_the_new_companies(tool, bench):
    """Otherwise Levels 3 and 4 lose the company of these questions (design check, flaw 8)."""
    for level in (3, 4):
        runtime = Runtime()
        tool.answer_one(level, question(1), bench(runtime))
        assert "DIS" in runtime.prompts[0] and "Walt Disney" in runtime.prompts[0]


def test_all_levels_answer_a_question_before_the_next_one(tool, bench, tmp_path):
    """So that a slow hour of the AI service hits every level (flaw 7)."""
    file = tmp_path / "x" / "replies.jsonl"
    tool.run([question(1), question(2)], bench(Runtime()), file)
    rows = tool.lines(file)
    assert [(r["qid"], r["level"]) for r in rows] == [(f"M8-C-0{n}", level) for n in (1, 2) for level in tool.LEVELS]
    assert all(r["settings"] == tool.settings(r["level"], MODEL) for r in rows) and all(r["usd"] > 0 for r in rows)


def test_an_error_stops_the_run_and_nothing_is_paid_for_twice(tool, bench, tmp_path):
    file = tmp_path / "replies.jsonl"
    with pytest.raises(RuntimeError):
        tool.run([question(1)], bench(Runtime(fail_at=3)), file)
    assert [("text" in r, r["usd"] > 0) for r in tool.lines(file)] == [(True, True), (True, True), (False, True)]
    assert "Throttling" in tool.lines(file)[2]["error"]
    again = Runtime()
    tool.run([question(1)], bench(again), file)
    assert len(again.prompts) == 5 and len(tool.finished(file)) == 5      # Level 2 once, Levels 3 and 4 twice
    tool.run([question(1)], bench(Runtime(fail_at=1)), file)                 # all there: no call


@pytest.mark.parametrize("error, stops", [("OperationalError: connection lost", True), ("RunCapReached: limit", False),
                                          ("QuestionCapReached: limit", False)])
def test_a_failed_search_stops_the_run(tool, bench, monkeypatch, error, stops):
    """The product reports a failed search and goes on. Here it would count as a wrong answer (audit 1). The question limit of
    USD 0.25 is part of the product."""
    from types import SimpleNamespace
    result = {"reply": {"answer": "Not searched.", "refused": True}, "path": "many", "steps": [{"kind": "search", "ok": False, "error": error}]}
    monkeypatch.setattr(tool, "level3_call", lambda record, deps: SimpleNamespace(result=result))
    if stops:
        with pytest.raises(RuntimeError):
            tool.answer_one(3, question(1), bench(Runtime()))
    else:
        assert tool.answer_one(3, question(1), bench(Runtime()))["refused"]


class FakeDb:
    """Every connection and what it ran."""

    def __init__(self):
        self.ran = []

    def connect(self, info):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, *a):
        self.ran.append(sql)
        return self

    def fetchall(self):
        return [("DIS-2025", "x")]

    def commit(self):
        pass


@pytest.fixture
def whole(tool, bench, monkeypatch, tmp_path):
    """The whole tool with a made-up AI model, search and database."""
    import types

    import boto3
    runtime, fake = Runtime(), FakeDb()
    questions = [question(n, group="T") for n in range(4)]
    bench(runtime)
    monkeypatch.setenv("ANSWER_MODEL", MODEL)
    monkeypatch.setattr(tool.config, "load_env", lambda: None)          # no .env file, as on GitHub
    monkeypatch.setattr(tool.config, "db_conninfo", dict)
    monkeypatch.setattr(tool, "FOLDER", tmp_path / "levels")
    monkeypatch.setattr(tool.m8_hidden, "REPLIES", tmp_path / "replies.jsonl")
    monkeypatch.setattr(tool.m8_hidden, "CACHE", tmp_path / "vectors.json")
    (tmp_path / "vectors.json").write_text(json.dumps({tool.wiring.vector_key(1024, q["question"]): "[0]" for q in questions}), encoding="utf-8")
    (tmp_path / "rehearsal.jsonl").write_text("".join(
        json.dumps({"qid": q["qid"], "model": MODEL, "prompt": f"{v}/1", "text": "{}", "usd": 0.001}) + "\n"
        for q in questions for v in ("today", "today24")), encoding="utf-8")
    monkeypatch.setattr(tool.m8_hidden, "open_questions", lambda: questions)
    monkeypatch.setattr(tool.m8_hidden, "same_database", lambda conn: None)
    monkeypatch.setattr(tool.m8_hidden, "prepare_schema", lambda conn: 1)
    monkeypatch.setattr(tool.router, "load_filings", lambda conn: FILINGS)
    monkeypatch.setattr(tool.db, "connect", fake.connect)
    monkeypatch.setattr(boto3, "Session", lambda **k: types.SimpleNamespace(client=lambda *a, **kw: runtime))
    return types.SimpleNamespace(runtime=runtime, db=fake, folder=tmp_path / "levels")


def test_the_whole_run_prints_the_table_and_removes_its_tables(tool, whole, capsys):
    assert tool.main(["--rehearse"]) == 0 and whole.runtime.prompts == []        # free without --confirm-cost
    assert tool.main(["--rehearse", "--confirm-cost"]) == 0
    out = capsys.readouterr().out
    assert "| Level 4 |" in out and "How many" not in out
    assert any("DIS: " in p for p in whole.runtime.prompts)                          # the routers' list has the new companies
    assert "DROP SCHEMA IF EXISTS m8_hidden CASCADE" in whole.db.ran[-1]


def test_earlier_spending_lowers_the_limit(tool, whole):
    whole.folder.mkdir()
    (whole.folder / "hidden.jsonl").write_text(json.dumps({"qid": "x", "level": 0, "usd": tool.CAP - 0.0001}) + "\n", encoding="utf-8")
    assert tool.main(["--rehearse", "--confirm-cost"]) == 1 and whole.runtime.prompts == []
    assert "DROP SCHEMA" in whole.db.ran[-1]


def test_marks_of_the_final_test_are_not_paid_for_again(tool, tmp_path):
    old, new = tmp_path / "old.jsonl", tmp_path / "x" / "new.jsonl"
    old.write_text(json.dumps({"qid": "a", "text": "{}", "usd": 0.01}) + "\n", encoding="utf-8")
    tool.take_over(old, new)
    tool.take_over(old, new)                                                        # only once
    assert tool.lines(new) == [{"qid": "a", "text": "{}", "usd": 0.0}]


def test_settings_that_differ_are_refused(tool):
    rows = {(q["qid"], level): {"qid": q["qid"], "level": level, "settings": tool.settings(level, MODEL), "text": "{}"}
            for q in [question(1)] for level in tool.LEVELS}
    assert tool.problems([question(1)], rows, MODEL) == []
    rows["M8-C-01", 3]["settings"] = {**tool.settings(3, MODEL), "router": "keyword"}
    del rows["M8-C-01", 0]
    assert len(tool.problems([question(1)], rows, MODEL)) == 2


@pytest.mark.parametrize("wins, losses, better", [(7, 0, True), (6, 0, False), (8, 1, False), (9, 1, True), (0, 7, False)])
def test_better_needs_more_than_luck(tool, wins, losses, better):
    old = {i: i >= wins for i in range(wins + losses)}
    new = {i: i < wins for i in range(wins + losses)}
    assert tool.better(old, new) is better


def test_level_2_is_compared_with_level_1_on_the_same_amount_of_text(tool):
    assert tool.COMPARED == ((0, 1), (1, tool.SAVED))            # flaw 4


def _rows(tool, questions, right):
    """Rows of every level: `right` is the number of questions each level answers right."""
    return {(q["qid"], level): {"qid": q["qid"], "level": level, "settings": tool.settings(level, MODEL), "usd": 0.001 * (level + 1),
                                "seconds": 1.0 + level, "calls": 1 if level < 3 else 2, "path": "level2" if level > 2 else f"level{level}",
                                "refused": False, "checked_no": False, "text": json.dumps({"answer": "", "value": 42 if n < right[level] else 7})}
            for level in tool.LEVELS for n, q in enumerate(questions)}


class NoMarks:
    """No explanation among the questions."""
    questions: dict = {}

    def verdicts(self, got):
        return {}

    def quality(self, gots, qids):
        return {"usable": True, "answers": 0, "undecided": 0, "apart": 0}


def test_the_table_gives_quality_cost_time_and_calls_and_names_the_noise(tool):
    questions = [question(n) for n in range(10)]
    rows = _rows(tool, questions, [1, 8, 10, 9, 10])
    eight = {q["qid"]: {"text": json.dumps({"answer": "", "value": 42}), "usd": 0.0027} for q in questions}
    text = "\n".join(tool.report(questions, rows, {"today": eight, "today24": eight}, NoMarks()))
    assert "| Level 0 | 1 of 10 |" in text and "| Level 2, 8 passages | 10 of 10 |" in text
    assert "USD 0.0050" in text and "5.0 seconds" in text                       # Level 4's cost and time
    assert "Level 1 against Level 0: won 7, lost 0" in text and "better" in text
    assert "Level 2 with 8 passages against Level 1: won 2, lost 0" in text and "no clear difference" in text
    assert "Level 3 sent 10 of 10 questions down the Level 2 path. There its answers differ from Level 2 for 1 of 10 compared" in text
    assert "On the other paths it won 0 and lost 0 of 0 compared" in text      # no comparison is not "no harm" (design audit 3)
    assert "How many employees" not in text and "M8-C" not in text                # counts only


class SomeMarks(NoMarks):
    """Explanations that the graders agree on, except one answer of Level 1."""

    def __init__(self, questions):
        self.questions, self.asked = {q["qid"]: q for q in questions if q["answer_kind"] == "explain"}, None

    def verdicts(self, got):
        level_1 = any("level 1" in t for t in got.values())
        return {q: None if level_1 and q.endswith("-00") else True for q in got if q in self.questions}

    def quality(self, gots, qids):
        self.asked = list(qids)
        return {"usable": True, "answers": 1, "undecided": 0, "apart": 1}


def test_the_comparisons_use_the_questions_of_the_table(tool):
    """An explanation counts only when it is marked for every level, in the table and below it. The new companies have no say
    in whether explanations count (design audit)."""
    questions = [question(n, kind="explain") for n in range(4)] + [question(9, kind="explain", group="N")]
    rows = _rows(tool, questions, [0] * 5)
    for (q, level), r in rows.items():
        r["text"] = json.dumps({"answer": f"level {level}"})
    saved = {v: {q["qid"]: {"text": "{}", "usd": 0.0} for q in questions} for v in ("today", "today24")}
    marks = SomeMarks(questions)
    text = "\n".join(tool.report(questions, rows, saved, marks))
    assert "| Level 0 | 0 of 0 | 3 of 3 |" in text and "Level 1 against Level 0: won 0, lost 0, p = 1 of 3" in text
    assert marks.asked == [f"M8-C-0{n}" for n in range(4)]


def test_the_table_says_that_the_amount_of_text_was_chosen_on_these_questions(tool):
    questions = [question(n) for n in range(2)]
    eight = {q["qid"]: {"text": "{}", "usd": 0.0} for q in questions}
    text = "\n".join(tool.report(questions, _rows(tool, questions, [0] * 5), {"today": eight, "today24": eight}, NoMarks()))
    design = (ROOT / "specs" / "007-search-tuning" / "levels.md").read_text(encoding="utf-8")
    assert "chosen on these questions" in text and "chosen on these questions" in design and "9 wins and 1 loss" in design


def test_the_new_companies_are_shown_apart(tool):
    questions = [question(n) for n in range(4)] + [question(n, group="N") for n in range(2)]
    rows = _rows(tool, questions, [0, 0, 6, 6, 6])
    eight = {q["qid"]: {"text": "{}", "usd": 0.0} for q in questions}
    text = "\n".join(tool.report(questions, rows, {"today": eight, "today24": eight}, NoMarks()))
    assert "| Level 2 | 4 of 4 |" in text and "| Level 2 | 2 of 2 |" in text


def test_a_run_needs_the_owner_s_yes(tool):
    assert tool.parse_args(["--rehearse"]).confirm_cost is False
    rule = next(x for x in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines() if x.startswith("6. **Money.**"))
    assert "`scripts/m8_levels.py --confirm-cost`" in rule and tool.CAP == 1.50


def test_level_0_is_asked_again_after_its_instruction_changed(tool, bench, tmp_path):
    """Its old answers followed an instruction that contradicted itself, and do not count any more (whole-project check, 5 Dec 2026)."""
    file = tmp_path / "replies.jsonl"
    tool.run([question(1)], bench(Runtime()), file)
    old = [{**r, "settings": {**r["settings"], "level0_note": "old"}} if r["level"] == 0 else r for r in tool.lines(file)]
    file.write_text("".join(json.dumps(r) + "\n" for r in old), encoding="utf-8")
    again = Runtime(value=7)
    tool.run([question(1)], bench(again), file)
    assert len(again.prompts) == 1 and "7 people" in tool.finished(file)["M8-C-01", 0]["text"]
    assert tool.problems([question(1)], tool.finished(file), MODEL) == []


def test_the_table_counts_wrong_answers_apart_from_refusals(tool):
    """Once Level 0 may answer from memory, a wrong answer is worse than a refusal (specs/007-search-tuning/level0.md)."""
    questions = [question(n) for n in range(4)]
    rows = _rows(tool, questions, [1, 2, 3, 3, 3])
    refuse = json.dumps({"answer": "", "value": None, "refused": True})
    rows["M8-C-02", 0]["text"] = refuse
    rows["M8-C-03", 0]["text"] = json.dumps({"answer": "No excerpts were provided.", "value": None, "refused": True})
    eight = {q["qid"]: {"text": "{}", "usd": 0.0} for q in questions}
    text = "\n".join(tool.report(questions, rows, {"today": eight, "today24": eight}, NoMarks()))
    assert "Wrong and not refused, of the 4 marked questions that decide: Level 0 1, Level 1 2, Level 2 1, Level 3 1, Level 4 1" in text
    assert "The time of Level 0 comes from a later run" in text
    assert "Refusals of Level 0 that name missing excerpts: 1 of 2" in text             # otherwise the new instruction did not work
