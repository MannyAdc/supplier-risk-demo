"""M7's one run tool (specs/006-judge-fix/measurement-rules.md, section 2). Made-up questions, a made-up search and a
made-up AI model: no sealed question is read here, and nothing is paid."""
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from procrisk import retrieve, search_text, testset  # noqa: E402
from procrisk.agent.budget import RunBudget  # noqa: E402

ALIASES = {"AAPL": ["Apple"], "DIS": ["Walt Disney"]}
FILINGS = [{"accession": f"{t}-{y}", "ticker": t, "fiscal_year": y} for t in ALIASES for y in (2024, 2025)]
MODEL = "deepseek.v3.2"


@pytest.fixture
def tool():
    spec = importlib.util.spec_from_file_location("m7_runs", ROOT / "scripts" / "m7_runs.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def question(n, kind="number", ticker="DIS"):
    return {"qid": f"M6-L-{n:02d}", "qtype": "level2", "question": f"How many employees did Walt Disney have in fiscal 2025? ({n})",
            "tickers": [ticker], "answer_kind": kind, "answer": 42.0}


class Runtime:
    """Answers every call with the same JSON. The routers cannot use it, so Levels 3 and 4 take the Level 2 path."""

    def __init__(self, fail_at=None):
        self.fail_at, self.prompts = fail_at, []

    def converse(self, **kwargs):
        self.prompts.append(kwargs["messages"][0]["content"][0]["text"])
        if self.fail_at == len(self.prompts):
            raise RuntimeError("ThrottlingException")
        text = json.dumps({"answer": "42 people.", "value": 42, "quotes": [], "refused": False})
        return {"output": {"message": {"content": [{"text": text}]}}, "usage": {"inputTokens": 1000, "outputTokens": 50}, "stopReason": "end_turn"}


@pytest.fixture
def bench(tool, monkeypatch):
    """The real levels on a made-up search. `sent` records which search ran, and how many passages it gave."""
    sent = []

    def rows(name, n):
        sent.append((name, n))
        return [{"chunk_id": f"c{i}", "accession": "DIS-2025", "ticker": "DIS", "fiscal_year": 2025, "item": "1", "text": "x" * 100} for i in range(n)]
    monkeypatch.setattr(retrieve, "level1", lambda conn, v, dims, k, exact=False: rows("level1", k))
    monkeypatch.setattr(retrieve, "level2", lambda conn, text, v, dims, k, aliases, exact=True: (rows("level2", k), retrieve.extract_filters(text, aliases)))
    monkeypatch.setattr(search_text, "level2_text", lambda conn, text, v, dims, k, aliases, exact=True: (rows("level2_text", 12), retrieve.extract_filters(text, aliases)))

    def make(runtime, cap=1.0):
        b = tool.Bench(conn=None, runtime=runtime, model=MODEL, vector_for=lambda t: "[0]", aliases=ALIASES, filings=FILINGS,
                       texts={f["accession"]: "x" for f in FILINGS}, tickers={f["accession"]: f["ticker"] for f in FILINGS}, budget=RunBudget(cap))
        b.sent = sent
        return b
    return make


def answer_with(tool, b):
    return lambda v, q: tool.basic_record(v, q, b) if tool.LEVEL[v] <= 2 else tool.agent_record(v, q, b)


def test_the_m7_judge_answers_the_older_sets_only_when_asked(tool):
    assert tool.variants("m6", False)[-1] == "L4-m7" and tool.variants("m7", False)[-1] == "L4-m7"
    assert "L4-m7" not in tool.variants("m5", False) and "L4-m7" not in tool.variants("test", False)
    assert tool.variants("test", True) == tool.VARIANTS


@pytest.mark.parametrize("which", ["m6", "m7", "m5", "test"])
def test_each_log_name_says_its_set(tool, which, tmp_path):
    """So score_answers.py, grade_choices.py and the comparisons refuse a log of another set."""
    for v in tool.VARIANTS:
        assert testset.log_mismatch(tool.log_path(v, which, tmp_path), tool.SETS[which]) is None


def test_every_level_answers_as_the_product_does(tool, bench):
    b = bench(Runtime())
    got = {v: answer_with(tool, b)(v, question(1)) for v in tool.VARIANTS}
    # Level 0 searches nothing. Level 2 is the product's search, Level 2 with 8 passages the search before M8's amount of text.
    assert [s for s in b.sent[:3]] == [("level1", 8), ("level2_text", 12), ("level2", 8)]
    assert [got[v]["calls"] for v in tool.VARIANTS] == [1, 1, 1, 1, 2, 2, 2]       # the router's call counts
    assert all(got[v]["path"] == "level2" for v in ("L3", "L4-m6", "L4-m7"))
    assert all(tool.matches(got[v], v, MODEL) for v in tool.VARIANTS), "a fresh answer must have its level's settings"
    assert (got["L4-m6"]["judge"], got["L4-m7"]["judge"]) == ("m6", "m7")
    assert all(got[v]["reply"]["value"] == 42 and got[v]["cost_usd"] > 0 for v in tool.VARIANTS)


def test_a_search_that_finds_nothing_is_refused_without_a_call(tool, bench, monkeypatch):
    """As in the product (api.py). Otherwise the AI answers from memory."""
    b = bench(Runtime())
    monkeypatch.setattr(retrieve, "level1", lambda *a, **k: [])
    monkeypatch.setattr(retrieve, "level2", lambda *a, **k: ([], retrieve.extract_filters("x", {})))
    monkeypatch.setattr(search_text, "level2_text", lambda *a, **k: ([], retrieve.extract_filters("x", {})))
    for v in ("L1", "L2", "L2-8"):
        got = tool.basic_record(v, question(1), b)
        assert got["reply"]["refused"] and got["calls"] == 0 and got["cost_usd"] == 0
    assert b.runtime.prompts == []


def test_a_level0_quote_is_checked_against_the_question_company(tool):
    texts, tickers = {"DIS-2025": "a", "AAPL-2025": "b"}, {"DIS-2025": "DIS", "AAPL-2025": "AAPL"}
    assert tool.quote_texts(question(1), [], texts, tickers) == {"DIS-2025": "a"}
    assert tool.quote_texts({**question(1), "answer_kind": "set"}, [], texts, tickers) == texts
    assert tool.quote_texts(question(1), [{"chunk_id": "c"}], texts, tickers) == texts
    # Round 4 review: run_answers.quote_filings itself, so an M2 type D question uses every filing too.
    assert tool.quote_texts({**question(1), "qtype": "D", "answer_kind": "text"}, [], texts, tickers) == texts


def test_all_levels_answer_a_question_before_the_next_one(tool, bench, tmp_path):
    """So that a slow hour of the AI service hits every level."""
    b = bench(Runtime())
    todo = tool.left([question(1), question(2)], "m6", False, tmp_path)
    assert tool.run(todo, b, "m6", tmp_path, answer_with(tool, b)) == 14
    order = [(json.loads(x)["qid"], json.loads(x)["variant"]) for v in tool.VARIANTS for x in tool.log_path(v, "m6", tmp_path).read_text().splitlines()]
    assert sorted(order) == sorted((f"M6-L-0{n}", v) for n in (1, 2) for v in tool.VARIANTS)
    assert [(q["qid"], v) for q, v in todo] == [(f"M6-L-0{n}", v) for n in (1, 2) for v in tool.VARIANTS]
    assert tool.problems([question(1), question(2)], "m6", MODEL, False, tmp_path) == []
    assert tool.spent(tmp_path) == pytest.approx(b.budget.spent_usd)


def test_an_error_stops_the_run_and_nothing_is_paid_for_twice(tool, bench, tmp_path):
    b = bench(Runtime(fail_at=3))
    with pytest.raises(RuntimeError):
        tool.run(tool.left([question(1)], "m6", False, tmp_path), b, "m6", tmp_path, answer_with(tool, b))
    rows = [r for v in tool.VARIANTS for r in tool.lines(tool.log_path(v, "m6", tmp_path))]
    assert [(r["variant"], r.get("failed")) for r in rows] == [("L0", False), ("L1", False), ("L2", True)]
    assert "Throttling" in rows[2]["error"] and all(r["usd"] > 0 for r in rows)     # a failed call keeps its cost
    assert tool.spent(tmp_path) == pytest.approx(b.budget.spent_usd)
    todo = tool.left([question(1)], "m6", False, tmp_path)
    assert [v for _, v in todo] == ["L2", "L2-8", "L3", "L4-m6", "L4-m7"]              # the failed answer is asked again
    again = bench(Runtime())
    tool.run(todo, again, "m6", tmp_path, answer_with(tool, again))
    assert len(again.runtime.prompts) == 8 and tool.left([question(1)], "m6", False, tmp_path) == []
    assert tool.problems([question(1)], "m6", MODEL, False, tmp_path) == []


def test_ctrl_c_keeps_the_cost_of_the_answer_in_the_limit(tool, bench, tmp_path):
    """Round 2 review: a stop by Ctrl+C wrote nothing, so its spending was missing from the folder's limit."""
    class Stopped(Runtime):
        def converse(self, **kwargs):
            raise KeyboardInterrupt
    b = bench(Stopped())
    with pytest.raises(KeyboardInterrupt):
        tool.run(tool.left([question(1)], "m6", False, tmp_path)[1:], b, "m6", tmp_path, answer_with(tool, b))
    rows = tool.lines(tool.log_path("L1", "m6", tmp_path))
    assert len(rows) == 1 and rows[0]["failed"] and "KeyboardInterrupt" in rows[0]["error"]
    assert rows[0]["usd"] > 0 and tool.spent(tmp_path) == pytest.approx(b.budget.spent_usd)


def test_an_answer_with_other_settings_is_refused_but_never_asked_again(tool, tmp_path):
    """Asking again would pay twice by itself. The comparison refuses it, and the owner decides."""
    file = tool.log_path("L4-m6", "m6", tmp_path)
    file.parent.mkdir(parents=True, exist_ok=True)
    good = {"qid": "M6-L-01", **tool.settings("L4-m6", MODEL), "reply": {}, "usd": 0.01}
    file.write_text(json.dumps({**good, "judge": "m7"}) + "\n" + json.dumps({**good, "qid": "M6-L-02"}) + "\n" + json.dumps({**good, "qid": "M6-L-02"}) + "\n")
    assert all(v != "L4-m6" for _, v in tool.left([question(1), question(2)], "m6", False, tmp_path))
    found = tool.problems([question(1), question(2)], "m6", MODEL, False, tmp_path)
    assert "L4-m6: 1 answers with other settings" in found and "L4-m6: a question was answered twice" in found
    assert "L0: 2 answers missing" in found


@pytest.mark.parametrize("error, stops", [("OperationalError: connection lost", True), ("RunCapReached: limit", False),
                                          ("QuestionCapReached: limit", False)])
def test_a_failed_step_stops_the_run(tool, bench, monkeypatch, error, stops):
    """The product reports a failed step and goes on. Here it would count as a wrong answer. The question limit of USD 0.25
    is part of the product, so it does not stop the run."""
    result = {"reply": {"answer": "Not searched.", "refused": True}, "path": "many", "reason": "", "accessions": [], "router": "ai",
              "fallback": "", "filings_searched": 0, "steps": [{"kind": "search", "ok": False, "error": error}], "step_count": 1, "cost_usd": 0.0}
    monkeypatch.setattr(tool, "level3_call", lambda record, deps: SimpleNamespace(result=result, qid=record["qid"], qtype=record["qtype"]))
    if stops:
        with pytest.raises(RuntimeError):
            tool.agent_record("L3", question(1), bench(Runtime()))
    else:
        assert tool.agent_record("L3", question(1), bench(Runtime()))["reply"]["refused"]


def test_the_estimate_uses_each_questions_saved_path(tool):
    rows = [{"path": "many", "cost_usd": 0.02}, {"path": "many", "cost_usd": 0.04}, {"path": "level2", "cost_usd": 0.004},
            {"path": "many", "cost_usd": 9.0, "failed": True}]
    costs = tool.path_costs(rows)
    assert costs == {"many": (pytest.approx(0.03), 0.04), "level2": (0.004, 0.004)}
    paths = tool.saved_paths([[{"qid": "A", "path": "level2"}], [{"qid": "A", "path": "many"}, {"qid": "B", "path": "many"}]])
    assert paths == {"A": "level2", "B": "many"}
    assert tool.path_estimate("A", costs, paths) == (0.004, 0.004)
    assert tool.path_estimate("C", costs, paths) == (pytest.approx(0.03), 0.04)        # no saved path: the dearest
    price = {"input_per_million": 1.0, "output_per_million": 2.0}
    est = tool.estimate([({"qid": "A"}, "L4-m6"), ({"qid": "A"}, "L3"), ({"qid": "A"}, "L0")], lambda v, q: "x" * 377,
                        {3: costs, 4: costs}, {3: {"A": "many"}, 4: paths}, price)
    assert est["L4-m6"] == [1, 0.004, 0.004]
    assert est["L3"] == [1, pytest.approx(0.03), 0.04], "each level is priced from its own saved route"
    assert est["L0"][1] == pytest.approx(((377 + len(tool.answer.SYSTEM)) / 3.77 + 160 * 2) / 1e6)


def test_the_saved_m6_logs_give_a_cost_for_every_path(tool):
    """The estimate's source exists and covers the three paths of the M6 set."""
    for level, name in tool.COST_LOGS.items():
        assert set(tool.path_costs(tool.lines(ROOT / name))) >= {"many", "level2"}
    assert all((ROOT / p).exists() for by_set in tool.PATH_LOGS.values() for logs in by_set.values() for p in logs)


def test_each_level_takes_its_own_saved_routes(tool):
    """Round 1 review: Level 3 was priced from Level 4's routes on the M6 set. Level 4 never ran on the older sets, so
    Level 3's routes stand in there."""
    assert all("level3" in p for logs in tool.PATH_LOGS[3].values() for p in logs)
    assert all("level4" in p for p in tool.PATH_LOGS[4]["m6"])
    assert tool.PATH_LOGS[4]["m5"] == tool.PATH_LOGS[3]["m5"] and tool.PATH_LOGS[4]["test"] == tool.PATH_LOGS[3]["test"]
    l3 = tool.saved_paths([tool.lines(ROOT / p) for p in tool.PATH_LOGS[3]["m6"]])
    assert len(l3) == 48 and "many_two_years" not in set(l3.values())


@pytest.mark.parametrize("argv, error", [(["--set", "m6", "--confirm-cost"], "--cap"), (["--set", "m6", "--m7-judge"], "m5 and test")])
def test_the_flags_refuse_a_run_without_the_owners_limit(tool, argv, error, capsys):
    with pytest.raises(SystemExit):
        tool.parse_args(argv)
    assert error in capsys.readouterr().err


def test_a_paid_run_needs_the_frozen_tools_and_database(tool, monkeypatch, tmp_path):
    """Rules, section 7: the freeze comes before the first run, and a paid run stops on a changed file or another database."""
    import m7_freeze
    freeze = tmp_path / "freeze.json"
    freeze.write_text(json.dumps({"m7": {}}))
    assert "not frozen yet" in tool.frozen_problem(None, freeze)
    record = {"files": {"scripts/m7_runs.py": m7_freeze.lf_sha256("scripts/m7_runs.py")}, **m7_freeze.prompts(), "database": "abc", "changed": {}}
    freeze.write_text(json.dumps({m7_freeze.SECTION: record}))
    monkeypatch.setattr(m7_freeze, "database_hash", lambda conn: "abc")
    assert tool.frozen_problem(None, freeze) is None
    monkeypatch.setattr(m7_freeze, "database_hash", lambda conn: "other")
    assert "database is not the one" in tool.frozen_problem(None, freeze)
    freeze.write_text(json.dumps({m7_freeze.SECTION: {**record, "files": {"scripts/m7_runs.py": "0" * 64}}}))
    assert "changed without a recorded step" in tool.frozen_problem(None, freeze)


def test_a_paid_run_needs_the_freeze_file_as_committed(tool, monkeypatch):
    """Round 3 review: a freeze written again but not committed must not let a paid run go ahead."""
    import m8_hidden
    monkeypatch.setattr(m8_hidden, "committed", lambda root, file: False)
    assert "differs from its committed version" in tool.frozen_problem(None)


def test_the_hidden_set_stays_closed_while_sealed(tool, monkeypatch, capsys):
    """testset.load refuses a sealed set before anything is read, so the tool stops before any search or call."""
    monkeypatch.setattr(tool.config, "load_env", lambda: None)
    monkeypatch.setattr(tool.config, "model", lambda name: MODEL)
    seal = json.loads((ROOT / "eval" / "test_set_m7_seal.json").read_text(encoding="utf-8"))
    if seal.get("unsealed") is True:
        pytest.skip("the M7 set is unsealed")
    assert tool.main(["--set", "m7"]) == 2 and "sealed" in capsys.readouterr().err
