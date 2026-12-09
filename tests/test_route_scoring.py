"""M5 task S8: scoring the routes (specs/004-ai-router measurement-rules.md sections 1 and 2).

All routes here come from the real build_route on the committed filing list. No model is called.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import route_scoring as rs  # noqa: E402
from procrisk.agent import router  # noqa: E402

ALIASES = json.loads((ROOT / "config/companies.json").read_text(encoding="utf-8"))["aliases"]
FILINGS = rs.load_filing_list(ROOT)
BA = sorted((f for f in FILINGS if f["ticker"] == "BA"), key=lambda f: f["fiscal_year"])


def q(path, tickers=(), years=(), text="q?", qid="x", kind=None):
    return {"qid": qid, "qtype": kind or path, "question": text, "expected_path": path,
            "expected_tickers": list(tickers), "expected_fiscal_years": list(years)}


def route_row(path, accessions=(), fallback=""):
    return {"path": path, "accessions": list(accessions), "fallback": fallback}


# --- the expected route ------------------------------------------------------------------

def test_the_expected_many_route_is_build_routes_result():
    e = rs.expected_route(q("many"), ALIASES, FILINGS)
    assert e.path == "many" and e.accessions == router.build_route("many", (), (), FILINGS).accessions


def test_a_two_year_label_with_no_years_uses_the_companys_two_filings():
    e = rs.expected_route(q("two_years", ["BA"]), ALIASES, FILINGS)
    assert e.path == "two_years" and set(e.accessions) == {f["accession"] for f in BA}


def test_a_label_build_route_cannot_build_is_disputed():
    assert rs.expected_route(q("two_years", ["BA", "LMT"], [2024, 2025]), ALIASES, FILINGS) is rs.DISPUTED


def test_a_level2_label_needs_only_the_path():
    assert rs.expected_route(q("level2", ["BA"], [2025]), ALIASES, FILINGS).path == "level2"


# --- a correct route ---------------------------------------------------------------------

def test_a_fallback_is_always_a_miss():
    exp = rs.expected_route(q("level2"), ALIASES, FILINGS)
    assert not rs.is_correct(exp, route_row("level2", fallback="reply was not valid"))


def test_level2_compares_the_path_only():
    exp = rs.expected_route(q("level2", ["BA"], [2025]), ALIASES, FILINGS)
    assert rs.is_correct(exp, route_row("level2"))
    assert not rs.is_correct(exp, route_row("many", ["a"]))


def test_a_per_filing_route_compares_the_filings():
    exp = rs.expected_route(q("two_years", ["BA"]), ALIASES, FILINGS)
    good = [f["accession"] for f in reversed(BA)]       # the same filings in another order
    assert rs.is_correct(exp, route_row("two_years", good))
    assert not rs.is_correct(exp, route_row("two_years", good[:1]))
    assert not rs.is_correct(exp, route_row("many", good))


# --- the summary -------------------------------------------------------------------------

def test_the_summary_counts_per_kind_the_confusion_table_fallbacks_and_refusals():
    rows = [
        {"qid": "a", "kind": "many", "expected_path": "many", "path": "many", "correct": True, "fallback": "", "disputed": False},
        {"qid": "b", "kind": "many", "expected_path": "many", "path": "level2", "correct": False, "fallback": "", "disputed": False},
        {"qid": "c", "kind": "level2", "expected_path": "level2", "path": "level2", "correct": False,
         "fallback": "reply was not valid", "disputed": False},
        {"qid": "d", "kind": "two_years", "expected_path": "two_years", "path": "outside", "correct": False, "fallback": "",
         "disputed": False},
        {"qid": "e", "kind": "two_years", "expected_path": "two_years", "path": "two_years", "correct": True, "fallback": "",
         "disputed": True},
    ]
    s = rs.summarize(rows)
    assert s["correct"] == 2 and s["n"] == 5
    assert s["by_kind"]["many"] == {"correct": 1, "n": 2}
    assert s["confusion"]["many"]["level2"] == 1
    assert s["fallbacks"] == 1 and s["fallbacks_right_path"] == 1
    assert s["refusals_apart"] == 1 and s["disputed"] == ["e"]


# --- how sure we can be ------------------------------------------------------------------

def test_the_z_value_is_named():
    assert rs.Z_95 == 1.959964
    assert rs.wilson.__defaults__ == (rs.Z_95,)


def test_wilson_interval_against_a_hand_calculation():
    # 44 of 48, worked by hand step by step (4 decimals), so the expected numbers are not magic.
    # The red test said 0.968 for the upper end: an arithmetic slip in the test, corrected here.
    p = 0.9167                      # 44 / 48
    z2 = 3.8415                     # 1.959964 squared
    denom = 1.0800                  # 1 + 3.8415 / 48
    centre = 0.8858                 # (0.9167 + 3.8415 / 96) / 1.0800
    half = 0.0813                   # 1.959964 * sqrt(0.9167 * 0.0833 / 48 + 3.8415 / 9216) / 1.0800
    assert round(44 / 48, 4) == p and round(rs.Z_95 ** 2, 4) == z2 and round(1 + z2 / 48, 4) == denom
    lo, hi = rs.wilson(44, 48)
    assert abs((lo + hi) / 2 - centre) < 0.0001 and abs((hi - lo) / 2 - half) < 0.0001
    assert round(lo, 3) == 0.804 and round(hi, 3) == 0.967      # centre minus and plus half
    assert rs.wilson(0, 0) == (0.0, 0.0)


def test_wilson_stays_inside_zero_and_one():
    assert rs.wilson(0, 16)[0] == 0.0 and rs.wilson(16, 16)[1] == 1.0


def test_mcnemar_two_sided_and_its_floor():
    assert rs.mcnemar(0, 5) == pytest.approx(0.0625)       # 5 differing questions can never reach 0.05
    assert rs.mcnemar(1, 9) == pytest.approx(0.021484375)
    assert rs.mcnemar(0, 0) == 1.0


def test_pairs_for_mcnemar():
    a = [{"qid": "x", "correct": True}, {"qid": "y", "correct": False}, {"qid": "z", "correct": True}]
    b = [{"qid": "x", "correct": False}, {"qid": "y", "correct": True}, {"qid": "z", "correct": True}]
    assert rs.discordant(a, b) == (1, 1)


# --- the regression check on the 50 old questions (SC-003) -------------------------------

def test_the_regression_check():
    golden = {"a": {"path": "level2", "accessions": []}, "b": {"path": "two_years", "accessions": ["1", "2"]},
              "c": {"path": "many", "accessions": ["1", "2"]}, "d": {"path": "level2", "accessions": []}}
    ai = {"a": {"path": "many", "accessions": ["1"]}, "b": {"path": "two_years", "accessions": ["2", "1"]},
          "c": {"path": "many", "accessions": ["1", "3"]}, "d": {"path": "level2", "accessions": []}}
    r = rs.regression_check(ai, golden)
    assert r["level2_moved"] == ["a"] and r["per_filing_lost"] == []
    assert r["other_differences"] == ["c"] and r["passed"] is False


# --- the script ---------------------------------------------------------------------------

def script():
    spec = importlib.util.spec_from_file_location("score_routes", ROOT / "scripts" / "score_routes.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_keyword_router_is_scored_for_free():
    sr = script()
    questions = [q("many", text="Which companies mention tariffs?", qid="n1"),
                 q("many", text="Which firms mention tariffs?", qid="n2")]
    rows = sr.score(questions, ALIASES, FILINGS, sr.keyword_router(ALIASES, FILINGS))
    assert [r["correct"] for r in rows] == [True, False]
    assert rows[1]["path"] == "level2" and rows[1]["router"] == "keyword"


def test_the_ai_router_is_scored_with_its_fallback():
    sr = script()
    from procrisk.agent.ai_router import AiDecision

    def fake_ai(text):
        r = router.build_route("level2", (), (), FILINGS, why="w")
        return AiDecision(r, "reply was not valid", "", 900, 20)
    rows = sr.score([q("level2", qid="n3")], ALIASES, FILINGS, fake_ai)
    assert rows[0]["router"] == "ai" and rows[0]["fallback"] == "reply was not valid" and rows[0]["correct"] is False
    assert rows[0]["input_tokens"] == 900


# --- PR #132 review ----------------------------------------------------------------------

def test_a_run_that_stops_keeps_the_rows_and_the_spend(tmp_path):
    # Finding 1: rule 6 says stop and report. The routes already paid for are saved.
    sr = script()
    from procrisk.agent.ai_router import AiDecision
    calls = []

    def flaky(text):
        calls.append(text)
        if len(calls) == 2:
            raise RuntimeError("throttled")
        return AiDecision(router.build_route("level2", (), (), FILINGS, why="w"), "", "level2", 900, 20, cost_usd=0.0007)
    out = tmp_path / "r.json"
    code = sr.run([q("level2", qid="a"), q("level2", qid="b"), q("level2", qid="c")], ALIASES, FILINGS,
                  flaky, out, meta={"router": "ai"}, spent=lambda: 0.0014)
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert code == 1 and [r["qid"] for r in saved["rows"]] == ["a"]
    assert saved["stopped"].startswith("RuntimeError: throttled") and saved["spent_usd"] == 0.0014


def test_the_filing_list_docstring_says_why_it_is_enough():
    # Finding 2.
    doc = rs.load_filing_list.__doc__
    assert "check_filings" in doc and "does not read the filings table" in doc


def test_a_disputed_label_is_scored_on_the_label_as_written():
    # Finding 3: path, companies and years as written, not the path alone.
    sr = script()
    label = q("two_years", ["BA", "LMT"], [2024, 2025], qid="d")

    def fake(text):
        r = router.Route("two_years", "w", 4, ("BA",), (2024, 2025), ("x", "y"))
        return sr.AiDecision(r, "", "two_years", 0, 0)
    row = sr.score([label], ALIASES, FILINGS, fake)[0]
    assert row["disputed"] is True and row["correct"] is False


def test_the_counts_use_the_expected_route_not_the_label():
    # Finding 4: a "many" label whose expected route is a refusal.
    sr = script()
    label = q("many", text="Which companies mention tariffs in fiscal 2019?", qid="o")
    exp = rs.expected_route(label, ALIASES, FILINGS)
    assert exp.path == "outside"
    row = sr.score([label], ALIASES, FILINGS, sr.keyword_router(ALIASES, FILINGS))[0]
    assert row["path"] == "outside" and row["correct"] is True and row["expected_route_path"] == "outside"
    assert rs.summarize([row])["refusals_apart"] == 0


def test_each_row_keeps_its_expected_route():
    # Finding 5: misses can be read one by one from the file.
    sr = script()
    row = sr.score([q("two_years", ["BA"], qid="t")], ALIASES, FILINGS, sr.keyword_router(ALIASES, FILINGS))[0]
    assert row["expected_route_path"] == "two_years"
    assert sorted(row["expected_accessions"]) == sorted(f["accession"] for f in BA)


def test_the_ai_router_needs_confirm_cost(monkeypatch, capsys):
    # Finding 6: the paid guard.
    sr = script()
    monkeypatch.setattr(sr, "make_ai", lambda *a: (_ for _ in ()).throw(AssertionError("no paid call")))
    # The M5 file is git-ignored, so CI does not have it: the test uses one made-up question.
    monkeypatch.setattr(sr.testset, "questions", lambda which, root: [q("level2", qid="n")])
    # CI has no .env file, so the model setting is given here (the named setting, not a hard-coded model).
    from procrisk import config
    monkeypatch.setattr(config, "load_env", lambda: None)
    monkeypatch.setenv("ANSWER_MODEL", "deepseek.v3.2")
    monkeypatch.setattr(sys, "argv", ["score_routes.py", "--m5-set", "--router", "ai"])
    monkeypatch.setattr(sr, "result_name", lambda *a: "routing_test_only_not_written.json")
    assert sr.main() == 2
    assert "--confirm-cost" in capsys.readouterr().err


def test_the_old_questions_are_labelled_from_the_fixture():
    # Finding 6.
    sr = script()
    qs = sr.old_questions_with_labels(ROOT)
    golden = json.loads((ROOT / "tests/fixtures/keyword_routes.json").read_text(encoding="utf-8"))
    assert len(qs) == 50
    assert all(x["expected_path"] == golden[x["qid"]]["path"] for x in qs)
    rows = sr.score(qs, ALIASES, FILINGS, sr.keyword_router(ALIASES, FILINGS))
    assert all(r["correct"] for r in rows)
    reg = sr.regression_for(rows, qs, golden)
    assert reg["passed"] is True and reg["other_differences"] == []


def test_the_estimate_is_called_an_estimate_and_compare_warns(tmp_path, capsys):
    # Finding 7.
    sr = script()
    assert "at most USD" not in Path(sr.__file__).read_text(encoding="utf-8")
    a = {"summary": rs.summarize([]), "rows": [{"qid": "x", "correct": True}]}
    b = {"summary": rs.summarize([]), "rows": [{"qid": "y", "correct": True}]}
    pa, pb = tmp_path / "a.json", tmp_path / "b.json"
    pa.write_text(json.dumps(a)), pb.write_text(json.dumps(b))
    sr.compare(str(pa), str(pb))
    assert "only one of the two files" in capsys.readouterr().out


def test_the_result_file_names():
    sr = script()
    assert sr.result_name("2026-12-01", "m5", "ai") == "routing_2026-12-01_m5_ai.json"
    assert sr.result_name("2026-12-01", True, "keyword") == "routing_2026-12-01_test_keyword.json"
    assert "--confirm-cost" in sr.__doc__ and "--compare" in sr.__doc__
