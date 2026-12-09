"""M6 task T8: the measurement tools and rules, written before the unseal (research R8, plan.md).

Every question and log record here is made up. No test opens the real sealed folder: the loader
tests write their own set in a temporary folder, and the real seal is read only for its record,
which still says sealed.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import testset  # noqa: E402

RULES = ROOT / "specs" / "005-level3-search" / "measurement-rules.md"


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --- the M6 set in the loader -------------------------------------------------------------------

def make_m6(root, unsealed=True):
    rows = [{"id": "M6-B-01", "kind": "many_two_years", "question": "q1?", "expected_path": "many_two_years",
             "expected_tickers": [], "expected_fiscal_years": [2025, 2026], "expected_relation": "both",
             "needs_meaning": True, "answer_kind": "set", "answer": ["AAPL"], "not_compared": []},
            {"id": "M6-L-01", "kind": "level2", "question": "q2?", "expected_path": "level2",
             "expected_tickers": ["BA"], "expected_fiscal_years": [2025], "expected_relation": "",
             "needs_meaning": False, "answer_kind": "number", "answer": 5}]
    data = ("\n".join(json.dumps(r) for r in rows) + "\n").encode("utf-8")
    folder = root / "eval" / "sealed_m6"
    folder.mkdir(parents=True)
    (folder / "questions_m6.jsonl").write_bytes(data)
    seal = {"file": "eval/sealed_m6/questions_m6.jsonl", "sha256": hashlib.sha256(data).hexdigest(),
            "total": 2, "unsealed": unsealed}
    (root / "eval" / "test_set_m6_seal.json").write_text(json.dumps(seal), encoding="utf-8")
    return root


def test_the_loader_knows_the_m6_set_and_maps_its_names(tmp_path):
    assert testset.SEALS["m6"] == "eval/test_set_m6_seal.json"
    assert testset.SUFFIX["m6"] == "_m6" and testset.FLAG["m6"] == "--m6-set"
    qs = testset.load(make_m6(tmp_path), "m6")
    assert [q["qid"] for q in qs] == ["M6-B-01", "M6-L-01"]
    assert qs[0]["qtype"] == "many_two_years" and qs[0]["fiscal_years"] == [2025, 2026]
    assert qs[1]["tickers"] == ["BA"] and qs[0]["id"] == "M6-B-01"        # the original names stay


def test_a_sealed_m6_set_is_refused(tmp_path):
    with pytest.raises(testset.SealError, match="still sealed"):
        testset.load(make_m6(tmp_path, unsealed=False), "m6")
    # The real record only while it says sealed: after the unseal (D86), a test must not open the
    # real set at all, so this part is not run then (BUILD_LOG, 3 Dec 2026).
    real = json.loads((ROOT / "eval" / "test_set_m6_seal.json").read_text(encoding="utf-8"))
    if real["unsealed"] is False:
        with pytest.raises(testset.SealError, match="still sealed"):
            testset.load(ROOT, "m6")            # refused before the file is opened


def test_which_reads_the_m6_flag():
    import argparse
    assert testset.which(argparse.Namespace(m6_set=True, m5_set=False, test_set=False)) == "m6"
    assert testset.which(argparse.Namespace(m5_set=True, test_set=False)) == "m5"
    assert testset.which(argparse.Namespace(test_set=True)) is True


def test_a_log_of_another_set_is_refused_for_m6():
    assert "--m5-set" in testset.log_mismatch("eval/runs/x_level4_m_m5.jsonl", "m6")
    assert "--m6-set" in testset.log_mismatch("eval/runs/x_level4_m_m6.jsonl", "m5")
    assert testset.log_mismatch("eval/runs/x_level4_m_m6.jsonl", "m6") is None


# --- the flags ----------------------------------------------------------------------------------

@pytest.mark.parametrize("name,argv", [("run_level4", ["--m6-set", "--dry-run"]),
                                       ("score_answers", ["run_m6.jsonl", "--m6-set"]),
                                       ("grade_choices", ["run_m6.jsonl", "--m6-set", "--dry-run"]),
                                       ("eval_retrieval", ["--m6-set"]),
                                       ("compare_runs", ["a.jsonl", "b.jsonl", "--m6-set"])])
def test_the_scripts_take_the_m6_flag(name, argv):
    mod = script(name)
    args = mod.build_parser().parse_args(argv) if hasattr(mod, "build_parser") else mod.parse_args(argv)
    assert testset.which(args) == "m6"


@pytest.mark.parametrize("name", ["run_level4", "score_answers", "grade_choices", "eval_retrieval",
                                  "run_answers_m6", "compare_m6_runs"])
def test_each_usage_text_names_the_m6_flag_or_set(name):
    assert "--m6-set" in script(name).__doc__ or "M6 set" in script(name).__doc__


def test_the_level4_log_and_the_retrieval_file_are_named_apart():
    assert script("run_level4").log_name("20261203_1000", "deepseek.v3.2", "m6") == \
        "20261203_1000_level4_deepseek.v3.2_m6.jsonl"
    er = script("eval_retrieval")
    assert er.results_name("2026-12-03", None, "m6") == "retrieval_2026-12-03_m6.json"
    assert er.source_text("m6") == "eval/test_set_m6_seal.json (M6 set)"


def test_the_m6_set_needs_grades_and_compare_runs_refuses_it():
    sa = script("score_answers")
    assert sa.needs_grades("m6") and sa.needs_grades("m5") and not sa.needs_grades(True)
    assert "compare_m6_runs.py" in (ROOT / "scripts" / "compare_runs.py").read_text(encoding="utf-8")


# --- Level 2 and Level 3 on the M6 set, with run_answers.py's own code ---------------------------

def test_the_wrapper_adds_the_m6_flag_to_the_frozen_run_script():
    w = script("run_answers_m6")
    ap = w.build_parser()
    args = ap.parse_args(["--level", "3", "--router", "ai", "--m6-set", "--dry-run"])
    assert testset.which(args) == "m6"
    with pytest.raises(SystemExit):
        ap.parse_args(["--level", "2", "--m6-set", "--m5-set", "--dry-run"])
    ra = script("run_answers")
    assert ra.log_name("20261203_1000", 3, "deepseek.v3.2", "m6", router=ra.router_tag("m6", "ai")) == \
        "20261203_1000_level3_deepseek.v3.2_ai_m6.jsonl"
    assert ra.log_name("20261203_1000", 2, "deepseek.v3.2", "m6") == "20261203_1000_level2_deepseek.v3.2_m6.jsonl"


def test_the_wrapper_needs_the_m6_flag_and_changes_no_frozen_file():
    w = script("run_answers_m6")
    assert w.main(["--level", "2", "--dry-run"]) == 2           # without --m6-set it stops at once
    freeze = json.loads((ROOT / "eval" / "level3_freeze.json").read_text(encoding="utf-8"))
    # The wrapper is frozen in the M6 section only (T10, D85). The M2 and M5 records hold run_answers.py.
    # The chains of later changes ("m7") name both.
    old = json.dumps({k: v for k, v in freeze.items() if k != "m6"})
    assert "run_answers_m6" not in json.dumps({k: v for k, v in freeze.items() if k not in ("m6", "m7")}) and "scripts/run_answers_m6.py" in freeze["m6"]["files"]
    data = (ROOT / "scripts" / "run_answers.py").read_bytes().replace(b"\r\n", b"\n")
    assert "scripts/run_answers.py" in old and hashlib.sha256(data).hexdigest() in old


# --- the scorer: quote support on the new path --------------------------------------------------

LISTED = json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))


def two_filings():
    """A company with two filings: (ticker, older year, older accession, newer year, newer accession)."""
    by = {}
    for f in LISTED:
        by.setdefault(f["ticker"], []).append((f["report_date"], f["accession"]))
    t = sorted(by)[0]
    (d1, a1), (d2, a2) = sorted(by[t])
    return t, int(d1[:4]), a1, int(d2[:4]), a2


T, OLD, A_OLD, NEW, A_NEW = two_filings()


def new_path_key(relation, years=(OLD, NEW), **extra):
    return {"qid": "M6-B-01", "qtype": "many_two_years", "answer_kind": "set", "expected_path": "many_two_years",
            "expected_relation": relation, "fiscal_years": list(years), "answer": [T], "needs_meaning": True,
            "evidence": [], **extra}


def record(*accessions, companies=(T,)):
    return {"reply": {"answer": "x", "companies": list(companies), "refused": False, "format_error": False},
            "quotes": [{"chunk_id": f"{a}:00001", "quote": "A passage.", "status": "exact"} for a in accessions]}


@pytest.mark.parametrize("relation,quoted,want", [
    ("both", (A_OLD, A_NEW), "supported"), ("both", (A_NEW,), "unsupported"),
    ("older_only", (A_OLD,), "supported"), ("older_only", (A_NEW,), "unsupported"),
    ("newer_only", (A_NEW,), "supported"), ("newer_only", (A_OLD,), "unsupported"),
    ("either", (A_OLD,), "supported"), ("either", (A_NEW,), "supported"), ("either", (), "unsupported"),
])
def test_quote_support_follows_the_relation(relation, quoted, want):
    sa = script("score_answers")
    ranks, aliases = sa.filing_ranks(), sa._aliases()
    assert sa.quote_support(new_path_key(relation), record(*quoted), ranks, aliases) == want
    # With no year named, the two years are each company's older and newer filing.
    assert sa.quote_support(new_path_key(relation, years=()), record(*quoted), ranks, aliases) == want


def test_quote_support_on_the_new_path_names_nothing_or_skips():
    sa = script("score_answers")
    ranks, aliases = sa.filing_ranks(), sa._aliases()
    assert sa.quote_support(new_path_key("both"), record(companies=()), ranks, aliases) == "named nothing"
    refused = record(A_OLD)
    refused["reply"]["refused"] = True
    assert sa.quote_support(new_path_key("both"), refused, ranks, aliases) == "skipped"


def test_the_term_check_does_not_apply_to_an_m6_key_without_a_pattern():
    sa = script("score_answers")
    ranks, aliases = sa.filing_ranks(), sa._aliases()
    assert sa.quote_has_term(new_path_key("both"), record(A_OLD, A_NEW), ranks, aliases) is None
    # PR #152 review, finding 11: the label says "no pattern", for any M6 key without one
    source = (ROOT / "scripts" / "score_answers.py").read_text(encoding="utf-8")
    assert "with no pattern" in source and "questions about meaning)" not in source
    plain = new_path_key("both", needs_meaning=False)
    assert sa.quote_has_term(plain, record(A_OLD, A_NEW), ranks, aliases) is None
    old_key = {k: v for k, v in plain.items() if k != "needs_meaning"}        # an M2 or M5 key
    with pytest.raises(ValueError):
        sa.quote_has_term(old_key, record(A_OLD, A_NEW), ranks, aliases)


def test_the_term_check_on_the_new_path_follows_the_relation():
    sa = script("score_answers")
    ranks, aliases = sa.filing_ranks(), sa._aliases()
    key = new_path_key("older_only", needs_meaning=False,
                       evidence=[{"accession": A_OLD, "ticker": T, "phrase": "p", "pattern": "passage", "nocase": True}])
    assert sa.quote_has_term(key, record(A_OLD), ranks, aliases) == "term quoted"
    assert sa.quote_has_term(key, record(A_NEW), ranks, aliases) == "term missing"


# --- the comparison -----------------------------------------------------------------------------

KINDS = {"M": "many", "T": "two_years", "B": "many_two_years", "L": "level2"}


def m6_keys():
    keys = {}
    for letter, kind in KINDS.items():
        for n in range(1, 13):
            qid = f"M6-{letter}-{n:02d}"
            keys[qid] = {"qid": qid, "qtype": kind, "answer_kind": "number", "answer": 1, "question": qid}
    return keys


def log_of(right: set, keys, cost=0.01, seconds=2.0, path_of=None):
    return [{"qid": q, "qtype": k["qtype"], "reply": {"value": 1 if q in right else 2, "refused": False},
             "cost_usd": cost, "seconds": seconds, "path": (path_of or {}).get(q, k["qtype"]),
             "accessions": []} for q, k in keys.items()]


def test_sc001_needs_more_right_answers_and_a_small_p_on_the_36():
    cm = script("compare_m6_runs")
    keys = m6_keys()
    old36 = [q for q, k in keys.items() if k["qtype"] != "many_two_years"]
    ok4 = {q: q in old36[:20] for q in keys}
    ok3 = {q: q in old36[:8] for q in keys}
    s = cm.sc001(ok4, ok3, keys)
    assert (s["n"], s["level4"], s["level3"], s["only4"], s["only3"]) == (36, 20, 8, 12, 0)
    assert s["p"] < 0.05 and s["passed"]
    ok4 = {q: q in old36[:10] for q in keys}
    s = cm.sc001(ok4, ok3, keys)
    assert s["level4"] > s["level3"] and s["p"] >= 0.05 and not s["passed"]     # more, but p too big


def test_sc002_counts_the_new_kind_only_and_shows_level_2():
    cm = script("compare_m6_runs")
    keys = m6_keys()
    new12 = [q for q, k in keys.items() if k["qtype"] == "many_two_years"]
    ok4 = {q: q in new12[:7] for q in keys}
    ok3 = {q: q in new12[:2] or k["qtype"] == "many" for q, k in keys.items()}
    ok2 = {q: q in new12[:1] for q in keys}
    s = cm.sc002(ok4, ok3, ok2, keys)
    assert (s["n"], s["level4"], s["level3"], s["level2"], s["passed"]) == (12, 7, 2, 1, True)
    assert not cm.sc002(ok3, ok3, ok2, keys)["passed"]                # equal is not more


def test_every_result_is_given_with_and_without_the_apart_question():
    cm = script("compare_m6_runs")
    keys = m6_keys()
    assert cm.APART == "M6-L-12"
    assert "M6-L-12" not in cm.without_apart(keys) and len(cm.without_apart(keys)) == 47
    logs = {name: log_of(set(list(keys)[:n]), keys) for name, n in (("level4", 30), ("level3", 20), ("level2", 10))}
    text = cm.report(logs, keys, {name: {} for name in logs}, aliases={})
    assert "All 48 questions" in text and "Without M6-L-12 (47 questions)" in text
    # Each section gives its result, and one overall line gives the verdict (PR #152 review, finding 2)
    assert text.count("SC-001") == 3 and text.count("SC-002") == 3


def test_a_criterion_passes_only_when_it_passes_with_and_without_the_apart_question():
    # PR #152 review, finding 2: dropping M6-L-12 must never turn a fail into a pass.
    cm = script("compare_m6_runs")
    assert cm.overall(True, True) == "passed"
    assert cm.overall(False, True) == "failed (passed only without M6-L-12)"
    assert cm.overall(True, False) == "failed (passed only with M6-L-12)"
    assert cm.overall(False, False) == "failed"
    keys = m6_keys()
    old36 = [q for q, k in keys.items() if k["qtype"] != "many_two_years" and q != "M6-L-12"]
    right4 = set(old36[:9])                       # 9 right only with Level 4
    right3 = set(old36[20:21]) | {"M6-L-12"}      # 2 right only with Level 3, one of them M6-L-12
    logs = {"level4": log_of(right4, keys), "level3": log_of(right3, keys), "level2": log_of(set(), keys)}
    text = cm.report(logs, keys, {name: {} for name in logs}, aliases={})
    assert "Overall, SC-001: failed (passed only without M6-L-12)" in text


def test_sc004_holds_when_no_question_passes_the_cap():
    cm = script("compare_m6_runs")
    keys = m6_keys()
    logs = {"level4": log_of(set(), keys, cost=0.25, seconds=40), "level3": log_of(set(), keys, cost=0.05),
            "level2": log_of(set(), keys, cost=0.003)}
    s = cm.sc004(logs)
    assert s["passed"] and s["max_cost"]["level4"] == 0.25 and s["median_seconds"]["level4"] == 40
    logs["level4"][0]["cost_usd"] = 0.2501
    assert not cm.sc004(logs)["passed"]


def test_the_comparison_refuses_logs_that_do_not_cover_the_set():
    cm = script("compare_m6_runs")
    keys = m6_keys()
    logs = {name: log_of(set(), keys) for name in ("level4", "level3", "level2")}
    logs["level3"] = logs["level3"][1:]
    with pytest.raises(ValueError, match="level3 log: missing"):
        cm.report(logs, keys, {name: {} for name in logs}, aliases={})


def test_the_comparison_splits_differences_by_route():
    cm = script("compare_m6_runs")
    keys = m6_keys()
    b = [q for q, k in keys.items() if k["qtype"] == "many_two_years"]
    log4 = log_of(set(b[:2]), keys)
    log3 = log_of(set(), keys, path_of={b[0]: "level2"})
    ok4 = {q: q in b[:2] for q in keys}
    ok3 = {q: False for q in keys}
    split = cm.route_split(log3, log4, ok3, ok4)
    assert split == {"route_changed": [b[0]], "same_route": [b[1]]}


# --- the rules ----------------------------------------------------------------------------------

def test_the_rules_are_written_before_the_unseal_and_name_every_criterion():
    text = RULES.read_text(encoding="utf-8")
    for needle in ("SC-001", "SC-002", "SC-003", "SC-004", "SC-005", "M6-L-12", "McNemar", "Wilson",
                   "checked_no", "not_decided", "0 of 18", "before the unseal", "owner's yes",
                   "scripts/compare_m6_runs.py", "scripts/run_answers_m6.py", "20261202",
                   "M6-M-03", "M6-M-10", "M6-T-01", "M6-T-05", "M6-B-03", "M6-B-12", "M6-L-04", "M6-L-09",
                   "older_only", "either", "negative result"):
        assert needle in text, needle
    # The rules were merged in PR #152 while the set was sealed. Since the unseal (D86), the seal
    # record says when, and the rules must say they were written before it.
    seal = json.loads((ROOT / "eval" / "test_set_m6_seal.json").read_text(encoding="utf-8"))
    assert seal["unsealed"] is False or seal["unsealed_on"] >= seal["sealed"]      # pinned in test_m6_unseal.py
    assert "written before the unseal" in text


# --- PR #152 review fixes -----------------------------------------------------------------------

PRICES = {"deepseek.v3.2": {"input_per_million": 0.62, "output_per_million": 1.85}}


def level2_like(right: set, keys):
    """Level 2 records as run_answers.py writes them: no cost_usd, path or accessions (finding 1)."""
    return [{"qid": q, "qtype": k["qtype"], "level": 2, "model": "deepseek.v3.2", "input_tokens": 4000,
             "output_tokens": 100, "seconds": 1.5, "reply": {"value": 1 if q in right else 2, "refused": False},
             "quotes": [], "retrieved": [], "raw": "{}", "dims": 1024, "k": 8, "filters": {}}
            for q, k in keys.items()]


def test_a_level_2_log_is_priced_from_its_tokens():
    # Finding 1: Level 2 logs hold no cost, so SC-004 prices them from tokens.
    cm = script("compare_m6_runs")
    keys = m6_keys()
    logs = {"level4": log_of(set(), keys, cost=0.1), "level3": log_of(set(), keys, cost=0.02),
            "level2": level2_like(set(), keys)}
    s = cm.sc004(logs, PRICES)
    assert s["max_cost"]["level2"] == pytest.approx(4000 * 0.62 / 1e6 + 100 * 1.85 / 1e6)
    assert s["max_cost"]["level4"] == 0.1 and s["passed"]
    text = cm.report(logs, keys, {name: {} for name in logs}, aliases={}, prices=PRICES)
    assert "SC-004" in text and "priced from its tokens" in text


def test_sc002_prints_a_mcnemar_p_on_its_12_questions():
    # Finding 5
    cm = script("compare_m6_runs")
    keys = m6_keys()
    new12 = [q for q, k in keys.items() if k["qtype"] == "many_two_years"]
    s = cm.sc002({q: q in new12[:7] for q in keys}, {q: False for q in keys}, {q: False for q in keys}, keys)
    assert (s["only4"], s["only3"]) == (7, 0) and s["p"] == pytest.approx(0.015625)


def test_dropped_keys_are_left_out_and_named():
    # Finding 10: a key the owner rejects in the key check is left out of every result, by ID.
    cm = script("compare_m6_runs")
    keys = m6_keys()
    logs = {name: log_of(set(), keys) for name in ("level4", "level3", "level2")}
    text = cm.report(logs, keys, {name: {} for name in logs}, aliases={}, drop=["M6-M-03"])
    assert "Left out after the owner's key check: M6-M-03" in text and "All 47 questions" in text
    with pytest.raises(ValueError, match="not a question of the set"):
        cm.report(logs, keys, {name: {} for name in logs}, aliases={}, drop=["M6-X-99"])


def test_a_choice_question_with_no_grade_stops_and_a_checked_no_is_scored():
    # Finding 12
    cm = script("compare_m6_runs")
    keys = m6_keys()
    keys["M6-T-01"] = {**keys["M6-T-01"], "answer_kind": "choice", "answer": "no", "options": ["yes", "no"]}
    logs = {name: log_of(set(), keys) for name in ("level4", "level3", "level2")}
    for name in logs:
        logs[name][12]["reply"] = {"answer": "None of these words appear ...", "refused": False,
                                   "checked_no": True}
    with pytest.raises(ValueError, match="no grade"):
        cm.report(logs, keys, {name: {} for name in logs}, aliases={})
    grades = {name: {"M6-T-01": {"choice": "no", "source": "grader"}} for name in logs}
    assert "M6-T-01 two_years: right, right, right" in cm.report(logs, keys, grades, aliases={})


def test_the_comparison_main_refuses_a_wrong_log_name_and_an_existing_file(tmp_path):
    cm = script("compare_m6_runs")
    out = tmp_path / "out.txt"
    assert cm.main(["--level4", "a_m5.jsonl", "--level3", "b_m6.jsonl", "--level2", "c_m6.jsonl",
                    "--out", str(out)]) == 2
    out.write_text("x", encoding="utf-8")
    assert cm.main(["--level4", "a_m6.jsonl", "--level3", "b_m6.jsonl", "--level2", "c_m6.jsonl",
                    "--out", str(out)]) == 2


def test_the_wrapper_calls_the_frozen_main_and_puts_everything_back(monkeypatch):
    # Finding 12
    w = script("run_answers_m6")
    seen = {}

    def fake_main():
        args = w.run_answers.build_parser().parse_args(sys.argv[1:])
        seen.update(which=testset.which(args), max_calls=args.max_calls, argv0=Path(sys.argv[0]).name)
        return 0
    frozen, argv = w.run_answers.build_parser, list(sys.argv)
    monkeypatch.setattr(w.run_answers, "main", fake_main)
    assert w.main(["--level", "3", "--router", "ai", "--m6-set", "--dry-run"]) == 0
    assert seen == {"which": "m6", "max_calls": 48 * 31, "argv0": "run_answers.py"}     # finding 7
    assert w.run_answers.build_parser is frozen and sys.argv == argv


def test_a_named_year_the_company_does_not_hold_is_unsupported():
    # Finding 12: a listed company with no filing for a named year has no quote for it.
    sa = script("score_answers")
    ranks, aliases = sa.filing_ranks(), sa._aliases()
    key = new_path_key("both", years=(OLD - 5, NEW))
    assert sa.quote_support(key, record(A_OLD, A_NEW), ranks, aliases) == "unsupported"


def test_grade_choices_refuses_to_grade_a_log_again(tmp_path):
    # Finding 3: a grades file is written once.
    gc = script("grade_choices")
    log = tmp_path / "x_level4_m_m6.jsonl"
    log.write_text("", encoding="utf-8")
    assert gc.existing_grades_problem(log) is None
    gc.grades_path(log).write_text("{}", encoding="utf-8")
    assert "already graded" in gc.existing_grades_problem(log)


def test_agents_rule_6_names_the_wrapper():
    # Finding 6
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    rule6 = next(line for line in text.splitlines() if line.startswith("6. **Money.**"))
    assert "`scripts/run_answers_m6.py --confirm-cost`" in rule6 and "`run_answers_m6.py --dry-run` is free" in rule6


def test_the_rules_close_the_gaps_the_review_found():
    text = RULES.read_text(encoding="utf-8")
    for needle in ("first complete set of three", "passes both with and without M6-L-12",   # findings 3, 2
                   "holds only when it holds on both sets", "scripts/sc005_m6.py",            # finding 4
                   "scripts/harm_check_m6.py", "--max-calls 1488",                            # findings 4, 7
                   "top-level `files` section", "testset.py", "run_answers_m6.py",            # finding 8
                   "went from right to wrong or back", "9 of them", "14 of the 18",          # finding 9
                   "left out of every result", "--drop",                                      # finding 10
                   "priced from its tokens", "agent-team upper bound", "at most USD 0.25"):  # findings 1, 13
        assert needle in text, needle
    assert "in the M5 section" not in text and "0 of 18 changed their answer" not in text
    # D82 only, up to the next decision (later decisions may say "M5 sections", D85).
    d82 = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8").split("## D82.")[1].split("\n## D")[0]
    assert "M5 section" not in d82 and "went from right to wrong or back" in d82


# --- SC-005: passages not retrieved (finding 4) --------------------------------------------------

def sc005_record(qid, path, steps):
    return {"qid": qid, "path": path, "steps": steps}


def test_sc005_counts_each_evidence_filing_by_stage():
    s5 = script("sc005_m6")
    chunk_text = {"a1:1": "Passage about drought here.", "a1:t1": "Other text.", "a2:1": "Nothing."}
    keys = {"Q1": {"qid": "Q1", "evidence": [{"accession": "a1", "phrase": "about drought"},
                                             {"accession": "a2", "phrase": "water use"},
                                             {"accession": "a3", "phrase": "x"}]}}
    rec = sc005_record("Q1", "many", [
        {"kind": "search", "inputs": {"accession": "a1"}, "outputs": {"chunk_ids": ["a1:1"]}},
        {"kind": "terms", "inputs": {"accession": "a1"}, "outputs": {"shown": ["a1:t1"]}},
        {"kind": "judge", "inputs": {"accession": "a1"}, "outputs": {"verdict": "no"}},
        {"kind": "search", "inputs": {"accession": "a2"}, "outputs": {"chunk_ids": ["a2:1"]}},
        {"kind": "research", "inputs": {"accession": "a2"}, "outputs": {"chunk_ids": []}},
        {"kind": "judge", "inputs": {"accession": "a2"}, "outputs": {"verdict": "no"}}])
    t = s5.tally([rec], keys, chunk_text)
    assert t == {"retrieved, judged no": 1, "not retrieved (research ran)": 1, "filing not searched": 1}
    assert s5.rate(t) == (1, 2)          # not retrieved, of the searched evidence filings


def test_sc005_reads_word_search_hits_and_the_level_4_second_search():
    s5 = script("sc005_m6")
    keys = {"Q1": {"qid": "Q1", "evidence": [{"accession": "a1", "phrase": "the passage"}]}}
    for steps in ([{"kind": "terms", "inputs": {"accession": "a1"}, "outputs": {"shown": ["a1:t1"]}}],
                  [{"kind": "research", "inputs": {"accession": "a1"}, "outputs": {"chunk_ids": ["a1:t1"]}}]):
        t = s5.tally([sc005_record("Q1", "two_years", steps)], keys, {"a1:t1": "Here is The  Passage."})
        assert t == {"retrieved, judged no": 1}


def test_sc005_compares_on_questions_both_runs_took_per_filing():
    s5 = script("sc005_m6")
    l4 = [{"qid": "Q1", "path": "many"}, {"qid": "Q2", "path": "many_two_years"}, {"qid": "Q3", "path": "level2"}]
    l3 = [{"qid": "Q1", "path": "many"}, {"qid": "Q2", "path": "level2"}, {"qid": "Q3", "path": "level2"}]
    assert s5.shared_per_filing(l4, l3) == ["Q1"]
    assert s5.passed((2, 40), (6, 40)) and not s5.passed((6, 40), (6, 40))


# --- SC-003: the harm check (finding 4) ----------------------------------------------------------

def test_harm_check_fails_on_any_kind_with_fewer_right_answers_and_lists_the_losses():
    hc = script("harm_check_m6")
    keys = m6_keys()
    base = {q: k["qtype"] in ("many", "two_years") for q, k in keys.items()}
    new = dict(base)
    s = hc.compare(new, base, keys)
    assert s["passed"] and s["losses"] == []
    lost = next(q for q, k in keys.items() if k["qtype"] == "many")
    new[lost] = False
    s = hc.compare(new, base, keys)
    assert not s["passed"] and s["losses"] == [lost] and s["kinds_worse"] == ["many"]
    assert hc.overall([True, True]) and not hc.overall([True, False])        # both sets must hold


def test_the_eight_keys_come_from_the_recorded_seed():
    import random
    r = random.Random(20261202)
    drawn = [i for k in "MTBL" for i in sorted(r.sample([f"M6-{k}-{n:02d}" for n in range(1, 13)], 2))]
    assert drawn == ["M6-M-03", "M6-M-10", "M6-T-01", "M6-T-05", "M6-B-03", "M6-B-12", "M6-L-04", "M6-L-09"]
