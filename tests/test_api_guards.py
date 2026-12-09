"""The API's guards hold at every level (specs/011-api-guards-every-level, the bug hunt of D126).

- The Level 2 path of Levels 3 and 4 checks at most 10 quotes in the API, with one cleaned copy per filing (FR-001,
  FR-002), and every quote in an evaluation run (FR-003).
- /search answers a failure with a short JSON 502 (FR-004).
- At Levels 3 and 4 a cost above the worst case gets the contract's message (FR-005).
Free: fakes only, no database and no model.
"""
import inspect
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from fastapi.testclient import TestClient  # noqa: E402

from procrisk import api, retrieve  # noqa: E402
from procrisk.agent import wiring, wiring4  # noqa: E402
from procrisk.agent.budget import WorstCaseExceeded  # noqa: E402

FILING = "Intro.\n" + "\n".join(f"Risk sentence number {i} about suppliers and costs." for i in range(40)) + "\nEnd."
CHUNK = {"chunk_id": "acc1:00001", "accession": "acc1", "ticker": "AAPL", "fiscal_year": 2026, "item": "1A",
         "text": FILING[:200], "score": 0.9}
QUESTION = "What supplier risk does Apple describe?"


def level2_path(monkeypatch, n_quotes: int, quote_checker=None):
    """The frozen Level 2 path of Levels 3 and 4, with a fake search and a fake model reply of n_quotes quotes that
    are not exact matches, so each check falls back to the cleaned-up text."""
    monkeypatch.setattr(wiring.search_text, "level2_text",
                        lambda *a, **k: ([CHUNK], retrieve.Filters(["AAPL"], [2026])))
    reply = {"answer": "Suppliers.", "value": None, "companies": [], "refused": False,
             "quotes": [{"chunk_id": "acc1:00001", "quote": f"Risk  sentence  number {i}  about suppliers"}
                        for i in range(n_quotes)]}
    monkeypatch.setattr(wiring.nodes, "make_call", lambda *a, **k: (
        lambda prompt: {"text": json.dumps(reply), "input_tokens": 10, "output_tokens": 5, "cost_usd": 0.0}))
    kwargs = {} if quote_checker is None else {"quote_checker": quote_checker}
    answer_fn = wiring.make_level2_answer(None, lambda q: "[0]", 1024, 8, {"AAPL": ["Apple"]}, None, "m", None,
                                          {"acc1": FILING}, **kwargs)
    return answer_fn(QUESTION, None)


def test_the_api_checks_at_most_ten_quotes_on_the_level2_path(monkeypatch):
    reply, step = level2_path(monkeypatch, 25, api.bounded_quote_checker({}))
    quotes = step["outputs"]["quotes"]
    assert len(quotes) == 25
    assert sum(q["status"] != "not_checked" for q in quotes) == 10
    assert [q["status"] for q in quotes[10:]] == ["not_checked"] * 15


def test_an_evaluation_run_still_checks_every_quote(monkeypatch):
    reply, step = level2_path(monkeypatch, 25)
    assert all(q["status"] != "not_checked" for q in step["outputs"]["quotes"])


def test_each_filing_is_cleaned_up_once_across_questions(monkeypatch):
    # Both clean-ups count: the API's own, and the one check_quote does when it gets no cleaned text (PR #228 review).
    from procrisk import quotecheck
    calls = []
    real = api.normalize
    # check_quote also cleans up each quote, which is cheap. Only clean-ups of the whole filing count here.
    def counting(where):
        return lambda text: (calls.append(where) if text == FILING else None, real(text))[1]
    monkeypatch.setattr(api, "normalize", counting("api"))
    monkeypatch.setattr(quotecheck, "normalize", counting("check_quote"))
    checker = api.bounded_quote_checker({})
    level2_path(monkeypatch, 25, checker)
    level2_path(monkeypatch, 25, checker)
    assert calls == ["api"]


def test_only_the_cited_filings_are_cleaned_up(monkeypatch):
    """With 40 filings loaded, an answer from one filing cleans up that filing only, not the corpus (PR #228 review,
    round 2: the first question cleaned up all 40, about 7 s of CPU on the real filings)."""
    cleaned = []
    real = api.normalize
    monkeypatch.setattr(api, "normalize", lambda text: (cleaned.append(text[:12]), real(text))[1])
    corpus = {"acc1": FILING} | {f"other{i}": f"Other filing {i}.\n" * 20 for i in range(39)}
    checker = api.bounded_quote_checker({})
    reply = {"quotes": [{"chunk_id": "acc1:00001", "quote": "Risk sentence number 3 about suppliers and costs."}]}
    quotes = checker(reply, {"acc1:00001": CHUNK}, corpus)
    assert quotes[0]["status"] == "exact"
    assert cleaned == [FILING[:12]]


FILINGS = [{"accession": "acc1", "ticker": "AAPL", "fiscal_year": 2026}]


@pytest.mark.parametrize("build", ["level3", "level4"])
def test_the_deps_builders_pass_the_checker_to_the_level2_path(monkeypatch, build):
    """Built the way the API builds them, the Level 2 path of Levels 3 and 4 checks 10 of 25 quotes (PR #228 review)."""
    level2_path(monkeypatch, 0)   # sets up the fake search and model reply for 0 quotes; replaced below
    reply = {"answer": "Suppliers.", "value": None, "companies": [], "refused": False,
             "quotes": [{"chunk_id": "acc1:00001", "quote": f"Risk  sentence  number {i}  about suppliers"}
                        for i in range(25)]}
    monkeypatch.setattr(wiring.nodes, "make_call", lambda *a, **k: (
        lambda prompt: {"text": json.dumps(reply), "input_tokens": 10, "output_tokens": 5, "cost_usd": 0.0}))
    args = (None, lambda q: "[0]", 1024, 8, {"AAPL": ["Apple"]}, FILINGS, {"acc1": FILING}, None, "m", None)
    checker = api.bounded_quote_checker({})
    deps = (wiring.build_deps(*args, quote_checker=checker) if build == "level3"
            else wiring4.build_deps4(*args, quote_checker=checker))
    _, step = deps.level2_answer(QUESTION, None)
    assert [q["status"] for q in step["outputs"]["quotes"]].count("not_checked") == 15


@pytest.mark.parametrize("level, router", [(3, r) for r in wiring.ROUTERS] + [(4, None)])
def test_the_api_builds_levels_3_and_4_with_the_bounded_checker(monkeypatch, level, router):
    """Run the way the API runs them, Levels 3 and 4 get a checker that checks 10 of 25 quotes and fills the shared
    cache. The earlier test only matched source text, so a checker switched off still passed (continued review of
    main, 8 Dec 2026). Level 3 runs with each router the server allows (LEVEL3_ROUTER, PR #237 sixth review)."""
    from procrisk.agent import graph4

    def stand_in(real):
        assert inspect.signature(real).parameters["quote_checker"].default is None

        # The deps that reach the run hold every argument the level gave its builder, by the real builder's names,
        # however they were passed (PR #237, first, fourth and sixth reviews).
        def build(*args, **kwargs):
            return dict(inspect.signature(real).bind(*args, **kwargs).arguments)
        return build
    monkeypatch.setattr(wiring, "build_deps", stand_in(wiring.build_deps))
    monkeypatch.setattr(wiring4, "build_deps4", stand_in(wiring4.build_deps4))
    def run_stand_in(real):
        # Bound to the real run function's signature too, so a correct call by keyword or with run_graph4's clock
        # passes (PR #237, seventh review).
        return lambda *args, **kwargs: {"ran": inspect.signature(real).bind(*args, **kwargs).arguments["deps"]}
    monkeypatch.setattr(api, "run_level3", run_stand_in(api.run_level3))
    monkeypatch.setattr(graph4, "run_graph4", run_stand_in(graph4.run_graph4))
    corpus = {"acc1": FILING, "acc2": "Another filing, not cited."}      # acc2: a filing no chunk cites
    monkeypatch.setattr(api, "load_corpus", lambda conn, cache, lock: cache.update(filings=FILINGS, texts=corpus))
    # The shared cache's contents are patched, not its name, so a checker built once on api.NORMALIZED (for example
    # when the module loads) also passes, and monkeypatch puts the real entries back (PR #237, tenth review).
    stale = ("stale", "stale")
    monkeypatch.setitem(api.NORMALIZED, "acc1", stale)
    monkeypatch.setitem(api.NORMALIZED, "acc2", stale)

    @contextmanager
    def connect():
        yield None
    if level == 3:
        run = api.make_level3(connect, None, "embed-model", {}, None, "m", router_name=router)
    else:
        run = api.make_level4(connect, None, "embed-model", {}, None, "m")
    deps = run("q?", 1024, 8, lambda level, kind: None)["ran"]   # the real factories name them level and kind
    checker = deps.get("quote_checker")
    assert checker is not None and deps["filing_texts"] == corpus
    reply = {"quotes": [{"chunk_id": "acc1:00001", "quote": f"Risk  sentence  number {i}  about suppliers"}
                        for i in range(25)]}
    # The uncited filing must not be cleaned up (PR #228 round 2, PR #237 first and fourth reviews).
    quotes = checker(reply, {"acc1:00001": CHUNK}, deps["filing_texts"])
    assert [q["status"] for q in quotes].count("not_checked") == 15
    # The shared cache, not one of its own: the cited filing's stale entry is replaced, the uncited one is untouched.
    assert api.NORMALIZED["acc1"][0] == FILING and api.NORMALIZED["acc2"] == stale


class FakeConn:
    """Enough of a database for the API's readiness check (tests/test_api_spend.py has the same)."""
    def execute(self, sql, params=None):
        class R:
            def fetchone(self):
                return (True, True)
        return R()


@contextmanager
def fake_connect():
    yield FakeConn()


class FakeBudget:
    spent_usd = 0.0

    @contextmanager
    def reserve(self, model, worst_input, worst_output):
        class R:
            def record(self, i, o):
                pass
        yield R()


def client(**deps):
    base = dict(connect=fake_connect, embed=lambda q, d: ("[0]", 7), call_model=lambda p: {}, aliases={},
                budget=lambda level, kind: FakeBudget(), models={"answer": "a", "embed": "e"})
    return TestClient(api.create_app(api.Deps(**(base | deps)), access=api.AccessGuard(code=None, required=False)),
                      raise_server_exceptions=False)


def test_a_failed_search_is_a_short_json_502():
    def embed(q, d):
        raise RuntimeError("secret detail from the model service")
    r = client(embed=embed).post("/search", json={"question": QUESTION})
    assert r.status_code == 502
    assert r.headers["content-type"].startswith("application/json")
    detail = r.json()["detail"]
    assert "RuntimeError" in detail and "secret detail" not in detail


@pytest.mark.parametrize("level", [3, 4])
def test_a_worst_case_overrun_at_levels_3_and_4_gets_the_contract_message(level):
    def run(q, d, k, budget):
        raise WorstCaseExceeded("cost more than the worst case")
    r = client(**{f"level{level}": run}).post("/ask", json={"question": QUESTION, "level": level})
    assert r.status_code == 502 and r.json()["detail"] == api.WORST_CASE_MESSAGE
