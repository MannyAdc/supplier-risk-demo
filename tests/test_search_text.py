"""The amount of text that Level 2 sends to the answer model (D110): more for questions about exactly one company."""
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import retrieve, search_text  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402

ALIASES = {"AAPL": ["Apple"], "MSFT": ["Microsoft"]}


def pieces(lengths):
    return [{"chunk_id": f"c{i}", "text": "x" * n} for i, n in enumerate(lengths)]


@pytest.fixture
def calls(monkeypatch):
    """Replaces the search with 150 ranked pieces, as many as it is asked for."""
    seen = []

    def level2(conn, question, qvec, dims, k, aliases, exact=False, corpus=None):
        seen.append(k)
        return pieces([2000] * 150)[:k], retrieve.extract_filters(question, aliases)
    monkeypatch.setattr(retrieve, "level2", level2)
    return seen


def test_a_question_about_one_company_gets_up_to_24000_characters(calls):
    chunks, filters = search_text.level2_text("conn", "What did Apple earn in fiscal 2025?", "v", 1024, 8, ALIASES)
    assert len(chunks) == 12 and sum(len(c["text"]) for c in chunks) == 24_000
    assert calls == [100] and filters.tickers == ["AAPL"]


@pytest.mark.parametrize("question", ["Which companies mention tariffs?", "Compare Apple and Microsoft."])
def test_other_questions_work_as_before(calls, question):
    chunks, _ = search_text.level2_text("conn", question, "v", 1024, 8, ALIASES)
    assert len(chunks) == 8 and calls == [8]


def test_the_text_is_chosen_as_in_the_final_test():
    """scripts/m8_hidden.py measured the search with searchlab.fill. The product must not differ from it."""
    rng = random.Random(7)
    for _ in range(50):
        rows = pieces([rng.randint(1, 9000) for _ in range(40)])
        by_id = {c["chunk_id"]: c for c in rows}
        kept = lab.fill([c["chunk_id"] for c in rows], {i: c["text"] for i, c in by_id.items()}, search_text.LIMIT)
        assert [c["chunk_id"] for c in search_text.fit(rows)] == kept


def test_the_limit_is_the_measured_one():
    import importlib.util
    spec = importlib.util.spec_from_file_location("m8_hidden", ROOT / "scripts" / "m8_hidden.py")
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    assert search_text.LIMIT == h.TEXT == 24_000 and "100, names, exact=True" in (ROOT / "scripts" / "m8_hidden.py").read_text(encoding="utf-8")


@pytest.mark.parametrize("path, want", [("/ask", 100), ("/search", 8)])
def test_the_question_page_sends_more_text_and_the_search_list_stays(monkeypatch, path, want):
    """The search list shows the best 8 pieces, as before. Only the answer gets more text."""
    import json
    from contextlib import contextmanager

    from fastapi.testclient import TestClient

    from procrisk import api
    sys.path.insert(0, str(ROOT / "tests"))
    from test_api import BUDGET, CHUNK, FakeConn, open_access

    seen = []

    def level2(conn, question, qvec, dims, k, aliases, exact=False, corpus=None):
        seen.append(k)
        return [CHUNK], retrieve.extract_filters(question, aliases)
    monkeypatch.setattr(retrieve, "level2", level2)

    @contextmanager
    def connect():
        yield FakeConn()
    reply = {"text": json.dumps({"answer": "Few suppliers.", "quotes": []}), "input_tokens": 5, "output_tokens": 3}
    deps = api.Deps(connect=connect, embed=lambda q, d: ("[0]", 7), call_model=lambda p: reply, aliases={"AAPL": ["Apple"]}, **BUDGET)
    r = TestClient(api.create_app(deps, access=open_access())).post(path, json={"question": "What supplier risk does Apple describe?"})
    assert r.status_code == 200 and seen == [want]


@pytest.mark.parametrize("name, calls", [("run_answers", 2), ("run_level4", 1)])
def test_the_measured_runs_send_the_same_text_as_the_product(name, calls):
    """Level 2's run and the dry runs of Levels 3 and 4. Otherwise a comparison of the levels is unfair."""
    source = (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8")
    assert "retrieve.level2(" not in source and source.count("search_text.level2_text(") == calls


def test_the_question_endpoint_says_when_it_ignores_k():
    from procrisk import api
    assert "exactly one company" in (api.AskRequest.model_fields["k"].description or "")


def test_every_run_log_names_the_amount_of_text():
    """`k` alone does not tell a log from before this change from one after it, and the levels are compared by their logs."""
    from types import SimpleNamespace

    from procrisk.agent import wiring
    call = SimpleNamespace(qid="Q1", qtype="fact", result={
        "path": "level2", "reason": "", "accessions": [], "reply": {}, "filings_searched": [], "steps": [], "step_count": 0, "cost_usd": 0.0})
    for record in (wiring.level3_record(call, "m", 1024, 8, 1.0), wiring.failed_record("Q1", "fact", ValueError("x"), [], "m", 1024, 8)):
        assert record["one_company_text"] == search_text.LIMIT
    source = (ROOT / "scripts" / "run_answers.py").read_text(encoding="utf-8")
    assert '"one_company_text": search_text.LIMIT if args.level == 2 else None' in source


def test_the_k_description_names_the_level_2_path():
    from procrisk import api
    assert "Level 2 path of Levels 3 and 4" in api.AskRequest.model_fields["k"].description
