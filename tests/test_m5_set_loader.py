"""M5 task S7a: the scripts load the M5 sealed set (specs/004-ai-router plan.md, data-model.md).

`testset` takes "m5" next to False (the development set) and True (the M2 test set). The M5 file
keeps its own field names. The loader adds the names the scripts read (id to qid, kind to qtype,
expected_tickers to tickers, expected_fiscal_years to fiscal_years) and changes nothing on disk.
"""
import argparse
import hashlib
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import testset  # noqa: E402


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_m5(root, unsealed=True, sha=None):
    rows = [{"id": "N-M-01", "kind": "many", "question": "q1?", "expected_path": "many", "expected_tickers": [],
             "expected_fiscal_years": [], "answer": ["AAPL"], "answer_kind": "set"},
            {"id": "N-T-01", "kind": "two_years", "question": "q2?", "expected_path": "two_years",
             "expected_tickers": ["BA"], "expected_fiscal_years": [2024, 2025], "answer": "both", "answer_kind": "choice"}]
    data = ("\n".join(json.dumps(r) for r in rows) + "\n").encode("utf-8")
    (root / "eval" / "sealed_m5").mkdir(parents=True)
    (root / "eval" / "sealed_m5" / "questions_m5.jsonl").write_bytes(data)
    seal = {"file": "eval/sealed_m5/questions_m5.jsonl", "sha256": sha or hashlib.sha256(data).hexdigest(),
            "total": 2, "unsealed": unsealed}
    (root / "eval" / "test_set_m5_seal.json").write_text(json.dumps(seal), encoding="utf-8")
    return root


def test_load_maps_the_m5_names_and_keeps_the_originals(tmp_path):
    qs = testset.load(make_m5(tmp_path), "m5")
    assert [q["qid"] for q in qs] == ["N-M-01", "N-T-01"]
    assert [q["qtype"] for q in qs] == ["many", "two_years"]
    assert qs[1]["tickers"] == ["BA"] and qs[1]["fiscal_years"] == [2024, 2025]
    assert qs[1]["id"] == "N-T-01" and qs[1]["expected_tickers"] == ["BA"]


def test_load_refuses_a_sealed_or_changed_m5_file(tmp_path):
    with pytest.raises(testset.SealError, match="sealed"):
        testset.load(make_m5(tmp_path / "a", unsealed=False), "m5")
    with pytest.raises(testset.SealError, match="SHA-256"):
        testset.load(make_m5(tmp_path / "b", sha="0" * 64), "m5")


def test_the_m2_set_still_loads_as_before():
    assert len(testset.questions(True, ROOT)) == 50
    assert len(testset.questions(False, ROOT)) == 148


def test_the_real_m5_set_loads_with_every_field_the_scripts_read():
    if not (ROOT / "eval" / "sealed_m5" / "questions_m5.jsonl").exists():
        pytest.skip("the M5 question file is git-ignored, so it is not in this checkout")
    qs = testset.questions("m5", ROOT)
    assert len(qs) == 48 and Counter(q["qtype"] for q in qs) == {"many": 16, "two_years": 16, "level2": 16}
    for q in qs:
        assert {"qid", "qtype", "question", "tickers", "fiscal_years", "answer", "answer_kind"} <= q.keys()


def test_log_names_say_which_set():
    assert testset.log_mismatch("eval/runs/x_level3_m_m5.jsonl", "m5") is None
    assert "--m5-set" in testset.log_mismatch("eval/runs/x_level3_m_m5.jsonl", False)
    assert "_m5.jsonl" in testset.log_mismatch("eval/runs/x_level3_m.jsonl", "m5")
    assert testset.log_mismatch("eval/runs/x_level3_m_test.jsonl", True) is None


def test_which_reads_the_two_flags():
    assert testset.which(argparse.Namespace(test_set=False, m5_set=True)) == "m5"
    assert testset.which(argparse.Namespace(test_set=True, m5_set=False)) is True
    assert testset.which(argparse.Namespace(test_set=False, m5_set=False)) is False


def test_run_answers_has_an_m5_flag_and_names_its_logs():
    ra = script("run_answers")
    ap = ra.build_parser()
    assert ap.parse_args(["--level", "3", "--m5-set"]).m5_set is True
    with pytest.raises(SystemExit):
        ap.parse_args(["--level", "3", "--m5-set", "--test-set"])
    assert ra.log_name("20261201_1700", 3, "deepseek.v3.2", "m5", router="ai") == \
        "20261201_1700_level3_deepseek.v3.2_ai_m5.jsonl"
    assert ra.log_name("20261201_1700", 2, "deepseek.v3.2", "m5") == "20261201_1700_level2_deepseek.v3.2_m5.jsonl"
    assert ra.log_name("20261125_2200", 3, "deepseek.v3.2", False) == "20261125_2200_level3_deepseek.v3.2.jsonl"


@pytest.mark.parametrize("name,argv", [("score_answers", ["run.jsonl", "--m5-set"]),
                                       ("compare_runs", ["a.jsonl", "b.jsonl", "--m5-set"]),
                                       ("eval_retrieval", ["--m5-set"])])
def test_the_other_scripts_have_the_m5_flag(name, argv):
    mod = script(name)
    parser = mod.build_parser() if hasattr(mod, "build_parser") else None
    args = (parser.parse_args(argv) if parser else mod.parse_args(argv))
    assert testset.which(args) == "m5"


def test_the_router_tag_rule():
    # PR #128 review, finding 2: the code and the docs give one rule.
    ra = script("run_answers")
    assert ra.router_tag("m5", "keyword") == "keyword" and ra.router_tag("m5", "ai") == "ai"
    assert ra.router_tag(True, "ai") == "ai" and ra.router_tag(False, "ai") == "ai"
    assert ra.router_tag(True, "keyword") is None and ra.router_tag(False, "keyword") is None
    assert "a Level 3 log names the router for the M5 set, and for any set when the AI router runs" in ra.__doc__


def test_a_set_answer_with_no_chunk_is_checked_against_every_filing():
    # PR #128 review, finding 3: M5 "many" questions have empty tickers.
    ra = script("run_answers")
    texts = {"a1": "x", "a2": "y"}
    ticker_of = {"a1": "AAPL", "a2": "BA"}
    q = {"qtype": "many", "answer_kind": "set", "tickers": []}
    assert ra.quote_filings(q, [], texts, ticker_of) == texts
    assert ra.quote_filings({"qtype": "D", "tickers": []}, [], texts, ticker_of) == texts
    assert ra.quote_filings({"qtype": "A", "answer_kind": "number", "tickers": ["BA"]}, [], texts, ticker_of) == {"a2": "y"}
    assert ra.quote_filings(q | {"answer_kind": "number"}, [{"chunk_id": "c"}], texts, ticker_of) == texts


def test_the_m2_retrieval_source_text_is_unchanged():
    # PR #128 review, finding 4.
    er = script("eval_retrieval")
    assert er.source_text(True) == "eval/test_set_seal.json (test set)"
    assert er.source_text("m5") == "eval/test_set_m5_seal.json (M5 set)"
    assert er.source_text(False) == "eval/questions_draft.jsonl"


def test_a_log_of_one_set_is_refused_for_the_other():
    # PR #128 review, finding 5.
    assert "--test-set" in testset.log_mismatch("eval/runs/x_level2_m_test.jsonl", "m5")
    assert "--m5-set" in testset.log_mismatch("eval/runs/x_level2_m_m5.jsonl", True)


@pytest.mark.parametrize("name", ["compare_runs", "score_answers", "eval_retrieval", "run_answers"])
def test_each_usage_text_names_the_m5_flag(name):
    # PR #128 review, finding 6.
    assert "--m5-set" in script(name).__doc__


def test_retrieval_results_are_named_apart():
    er = script("eval_retrieval")
    assert er.results_name("2026-12-01", None, "m5") == "retrieval_2026-12-01_m5.json"
    assert er.results_name("2026-12-01", None, True) == "retrieval_2026-12-01_test.json"
