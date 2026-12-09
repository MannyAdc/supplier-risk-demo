"""scripts/compare_m5_runs.py: the S9 comparison of three runs on the M5 set (measurement-rules.md,
sections 2, 4 and 6). Made-up questions only: CI has no copy of the M5 question file."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("compare_m5_runs", ROOT / "scripts" / "compare_m5_runs.py")
cm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cm)

import sys  # noqa: E402
sys.path.insert(0, str(ROOT / "src"))
from procrisk import route_scoring as rs  # noqa: E402

ALIASES = json.loads((ROOT / "config/companies.json").read_text(encoding="utf-8"))["aliases"]
FILINGS = rs.load_filing_list(ROOT)
BA = sorted(f["accession"] for f in FILINGS if f["ticker"] == "BA")
OPTIONS = ["both", "only fiscal 2025", "only fiscal 2024", "neither"]
KEYS = {
    "C-1": {"qid": "C-1", "qtype": "two_years", "question": "Did Boeing mention tariffs in both years?",
            "answer_kind": "choice", "answer": "both", "options": OPTIONS,
            "expected_path": "two_years", "expected_tickers": ["BA"], "expected_fiscal_years": [2024, 2025]},
    "T-1": {"qid": "T-1", "qtype": "level2", "question": "What does Boeing say about engines?",
            "answer_kind": "text", "answer": "engines", "expected_path": "level2",
            "expected_tickers": ["BA"], "expected_fiscal_years": []},
    "S-1": {"qid": "S-1", "qtype": "many", "question": "Which companies mention tariffs?",
            "answer_kind": "set", "answer": ["BA", "F"], "expected_path": "many",
            "expected_tickers": [], "expected_fiscal_years": []},
}


def row(qid, reply, path="level2", accessions=(), fallback="", seconds=10.0, steps=(), cost=0.01):
    return {"qid": qid, "qtype": KEYS[qid]["qtype"], "reply": reply, "path": path, "accessions": list(accessions),
            "fallback": fallback, "seconds": seconds, "steps": list(steps), "cost_usd": cost,
            "input_tokens": 1000, "output_tokens": 10}


def route_step(seconds, cost):
    return {"kind": "route", "seconds": seconds, "cost_usd": cost, "ok": True}


def test_a_graded_choice_answer_is_scored_by_its_grade():
    log = [row("C-1", {"answer": "The filings for both years say so, I think."})]
    assert cm.results(log, KEYS, {"C-1": {"choice": "both", "source": "grader"}}, ALIASES) == {"C-1": True}
    assert cm.results(log, KEYS, {"C-1": {"choice": "unclear", "source": "grader"}}, ALIASES) == {"C-1": False}


def test_a_choice_answer_without_a_grade_stops_the_comparison():
    log = [row("C-1", {"answer": "both"})]
    with pytest.raises(ValueError, match="C-1"):
        cm.results(log, KEYS, {}, ALIASES)


def test_a_refused_choice_answer_needs_no_grade_and_is_wrong():
    """grade_choices.py skips refusals and format errors: they count as wrong (rules, section 3)."""
    log = [row("C-1", {"refused": True, "answer": None}), row("C-1", {"format_error": True})]
    assert cm.results(log[:1], KEYS, {}, ALIASES) == {"C-1": False}
    assert cm.results(log[1:], KEYS, {}, ALIASES) == {"C-1": False}


def test_counts_per_kind():
    ok = {"C-1": True, "T-1": False, "S-1": True}
    log = [row(q, {}) for q in ok]
    assert cm.by_kind(log, ok) == {"level2": (0, 1), "many": (1, 1), "two_years": (1, 1)}


def test_sc002_needs_at_least_as_many_and_more_on_the_two_kinds():
    kw = {"level2": (8, 16), "many": (1, 16), "two_years": (8, 16)}
    ai = {"level2": (8, 16), "many": (8, 16), "two_years": (11, 16)}
    s = cm.sc002(kw, ai)
    assert (s["keyword_total"], s["ai_total"], s["keyword_two_kinds"], s["ai_two_kinds"], s["passed"]) == (17, 27, 9, 19, True)
    fewer = {"level2": (0, 16), "many": (9, 16), "two_years": (8, 16)}
    assert cm.sc002(kw, fewer)["passed"] is True      # 17 >= 17 and 17 > 9
    fewer["many"] = (1, 16)
    assert cm.sc002(kw, fewer)["passed"] is False      # 9 < 17
    same_two = {"level2": (16, 16), "many": (1, 16), "two_years": (8, 16)}
    assert cm.sc002(kw, same_two)["passed"] is False   # more in all, but not more on the two kinds


def test_paired_counts_and_exact_mcnemar():
    a = {"x": True, "y": False, "z": False, "w": True}
    b = {"x": False, "y": True, "z": True, "w": True}
    only_a, only_b, p = cm.pair(a, b)
    assert (only_a, only_b) == (1, 2) and p == rs.mcnemar(1, 2)


def test_differences_split_into_route_changed_and_run_noise():
    kw = [row("C-1", {}, "level2"), row("T-1", {}, "level2"), row("S-1", {}, "many", BA)]
    ai = [row("C-1", {}, "two_years", BA), row("T-1", {}, "level2"), row("S-1", {}, "many", list(reversed(BA)))]
    kw_ok = {"C-1": False, "T-1": True, "S-1": False}
    ai_ok = {"C-1": True, "T-1": False, "S-1": True}
    assert cm.noise_split(kw, ai, kw_ok, ai_ok) == {"route_changed": ["C-1"], "run_noise": ["S-1", "T-1"]}


def test_routing_scored_again_from_the_run_and_against_s8():
    ai = [row("C-1", {}, "two_years", BA), row("T-1", {}, "many", [BA[1]]), row("S-1", {}, "level2", fallback="unknown path")]
    s8 = [{"qid": "C-1", "path": "two_years", "accessions": BA}, {"qid": "T-1", "path": "level2", "accessions": []},
          {"qid": "S-1", "path": "level2", "accessions": []}]
    r = cm.route_rescore(ai, KEYS, ALIASES, FILINGS, s8)
    assert r["correct"] == 1 and r["n"] == 3 and r["disputed"] == []
    assert r["differs_from_s8"] == ["T-1"]


def test_sc005_uses_the_router_steps_medians():
    ai = [row("C-1", {}, steps=[route_step(0.5, 0.0005)], seconds=20.0),
          row("T-1", {}, steps=[route_step(0.9, 0.0007)], seconds=10.0),
          row("S-1", {}, steps=[route_step(6.0, 0.0020)], seconds=30.0)]
    kw = [row(q, {}, seconds=s) for q, s in (("C-1", 8.0), ("T-1", 9.0), ("S-1", 12.0))]
    s = cm.sc005(ai, kw)
    assert s["router_seconds_median"] == 0.9 and s["router_cost_median"] == pytest.approx(0.0007)
    assert s["ai_seconds_median"] == 20.0 and s["keyword_seconds_median"] == 9.0
    assert s["passed"] is True
    slow = [row("C-1", {}, steps=[route_step(5.0, 0.0001)])]
    assert cm.sc005(slow, kw)["passed"] is False       # under 5 seconds means below 5.0
    dear = [row("C-1", {}, steps=[route_step(1.0, 0.001)])]
    assert cm.sc005(dear, kw)["passed"] is False       # under USD 0.001 means below 0.001


def test_a_question_without_a_router_step_stops_sc005():
    with pytest.raises(ValueError, match="T-1"):
        cm.sc005([row("T-1", {})], [row("T-1", {})])


# PR #134 review findings 1 to 5 and its test gaps.

def full():
    return [row("C-1", {"answer": "both"}), row("T-1", {"answer": "engines"}), row("S-1", {"companies": ["BA", "F"]})]


def test_each_log_must_hold_every_question_once():
    cm.check_logs({"ai": full()}, KEYS)                                  # complete: no error
    with pytest.raises(ValueError, match="ai.*S-1"):
        cm.check_logs({"ai": full()[:2]}, KEYS)                          # a run that stopped early
    with pytest.raises(ValueError, match="keyword.*T-1"):
        cm.check_logs({"keyword": full() + [row("T-1", {})]}, KEYS)     # a duplicate row
    failed = full()
    failed[1]["failed"] = True
    with pytest.raises(ValueError, match="level2.*T-1"):
        cm.check_logs({"level2": failed}, KEYS)                          # a failed record


def test_a_level2_route_is_compared_by_its_path_alone():
    """Rules, section 1: the Level 2 path uses its own filters, so its filings are not compared."""
    kw = [row("T-1", {}, "level2", [BA[0]])]
    ai = [row("T-1", {}, "level2", [BA[1]])]
    assert cm.noise_split(kw, ai, {"T-1": True}, {"T-1": False}) == {"route_changed": [], "run_noise": ["T-1"]}
    s8 = [{"qid": "T-1", "path": "level2", "accessions": [BA[0]]}]
    assert cm.route_rescore(ai, KEYS, ALIASES, FILINGS, s8)["differs_from_s8"] == []


def test_a_disputed_label_is_scored_as_written():
    """Rules, sections 1 and 5. A two-year label with two companies cannot be built."""
    keys = {"D-1": {"qid": "D-1", "qtype": "two_years", "question": "Did Boeing and Ford both mention it?",
                    "answer_kind": "choice", "answer": "both", "options": OPTIONS, "expected_path": "two_years",
                    "expected_tickers": ["BA", "F"], "expected_fiscal_years": [2024, 2025]},
            "D-2": {"qid": "D-2", "qtype": "two_years", "question": "Did Boeing and Ford both mention that?",
                    "answer_kind": "choice", "answer": "both", "options": OPTIONS, "expected_path": "two_years",
                    "expected_tickers": ["BA", "F"], "expected_fiscal_years": [2024, 2025]}}

    def drow(qid, tickers):
        out = {"path": "two_years", "tickers": tickers, "fiscal_years": [2024, 2025], "fallback": "", "accessions": []}
        return {"qid": qid, "qtype": "two_years", "path": "two_years", "accessions": [], "fallback": "",
                "steps": [{"kind": "route", "outputs": out, "seconds": 1.0, "cost_usd": 0.0005}]}
    r = cm.route_rescore([drow("D-1", ["F", "BA"]), drow("D-2", ["BA"])], keys, ALIASES, FILINGS, [])
    assert r["disputed"] == ["D-1", "D-2"] and r["correct"] == 1


def test_each_level3_run_is_checked_against_level2():
    kinds = {"level2": {"many": (10, 16)}, "keyword": {"many": (9, 16)}, "ai": {"many": (12, 16)}}
    assert cm.worse_than_level2(kinds) == ["keyword"]
    kinds["ai"] = {"many": (3, 16)}
    assert cm.worse_than_level2(kinds) == ["keyword", "ai"]


def test_every_share_gets_a_wilson_interval():
    lo, hi = rs.wilson(8, 16)
    tlo, thi = rs.wilson(9, 32)
    line = cm._kinds_line("X", {"many": (8, 16), "two_years": (1, 16)})
    assert f"many 8 of 16 ({lo:.2f} to {hi:.2f})" in line and f"9 of 32 ({tlo:.2f} to {thi:.2f})" in line


def test_each_row_is_priced_at_its_own_model():
    prices = {"a": {"input_per_million": 1.0, "output_per_million": 2.0},
              "b": {"input_per_million": 10.0, "output_per_million": 20.0}}
    log = [dict(row("T-1", {}), model="a"), dict(row("C-1", {}), model="b")]
    assert cm.token_cost(log, prices) == pytest.approx((1000 * 1 + 10 * 2 + 1000 * 10 + 10 * 20) / 1e6)
    with pytest.raises(KeyError):
        cm.token_cost([dict(row("T-1", {}), model="unknown")], prices)


def test_main_writes_the_result_once_and_never_overwrites(tmp_path, monkeypatch):
    monkeypatch.setattr(cm.testset, "questions", lambda which, root: list(KEYS.values()))
    steps = [{"kind": "route", "seconds": 0.8, "cost_usd": 0.0006, "outputs": {}}]
    files = {}
    for name in ("level2", "keyword", "ai"):
        rows = [dict(r, model="deepseek.v3.2", steps=steps if name == "ai" else []) for r in full()]
        log = tmp_path / f"20261201_0000_{name}_m5.jsonl"
        log.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        (tmp_path / f"20261201_0000_{name}_m5.grades.json").write_text(
            json.dumps({"model": "deepseek.v3.2", "grades": {"C-1": {"choice": "both", "source": "exact"}}}),
            encoding="utf-8")
        files[name] = str(log)
    s8 = tmp_path / "routing.json"
    s8.write_text(json.dumps({"rows": []}), encoding="utf-8")
    out = tmp_path / "compare.txt"
    argv = ["compare_m5_runs.py", "--keyword", files["keyword"], "--ai", files["ai"], "--level2", files["level2"],
            "--s8", str(s8), "--out", str(out)]
    monkeypatch.setattr(sys, "argv", argv)
    assert cm.main() == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith("scripts/compare_m5_runs.py --keyword") and "SC-002" in text and "C-1 two_years" in text
    assert cm.main() == 2 and out.read_text(encoding="utf-8") == text


def test_compare_runs_refuses_the_m5_set():
    """compare_runs.py reads choice answers without the grades, so it must not score the M5 set (D66)."""
    spec2 = importlib.util.spec_from_file_location("compare_runs", ROOT / "scripts" / "compare_runs.py")
    cr = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(cr)
    import sys as _s
    old = _s.argv
    _s.argv = ["compare_runs.py", "a.jsonl", "b.jsonl", "--m5-set"]
    try:
        assert cr.main() == 2
    finally:
        _s.argv = old
