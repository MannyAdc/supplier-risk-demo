"""M7's decision tools: compare_m7_runs.py and compare_levels.py (specs/006-judge-fix/measurement-rules.md, section 3).
Made-up keys and answers: no sealed question is read here, and nothing is paid."""
import importlib.util
import inspect
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

ALIASES = {"AAPL": ["Apple"], "F": ["Ford"], "TSLA": ["Tesla"]}


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def cm():
    return load("compare_m7_runs")


@pytest.fixture(scope="module")
def cl():
    return load("compare_levels")


def key(qid, kind, answer=None, kind_of_answer="set"):
    return {"qid": qid, "qtype": kind, "question": "Which companies mention tariffs?", "answer_kind": kind_of_answer,
            "answer": answer if answer is not None else ["F"], "options": [], "expected_path": kind}


def row(qid, kind, ok, judge=None, cost=0.01, path=None, steps=()):
    reply = {"answer": "x", "companies": ["F"] if ok else ["AAPL"], "refused": False}
    return {"qid": qid, "qtype": kind, "reply": reply, "quotes": [], "steps": list(steps), "cost_usd": cost, "seconds": 1.0,
            "path": path or kind, "judge": judge}


def new_set(n7, n6):
    """20 list questions (12 two-year, 8 many) and 4 number questions. n7 and n6: question IDs each judge gets right."""
    keys = {f"M7-B-{i:02d}": key(f"M7-B-{i:02d}", "many_two_years") for i in range(1, 13)}
    keys |= {f"M7-M-{i:02d}": key(f"M7-M-{i:02d}", "many") for i in range(1, 9)}
    keys |= {f"M7-L-{i:02d}": key(f"M7-L-{i:02d}", "level2", 5.0, "number") for i in range(1, 5)}
    rows = {v: {q: row(q, k["qtype"], q in (n7 if v == "L4-m7" else n6), v.removeprefix("L4-") if v.startswith("L4-") else None)
                for q, k in keys.items()} for v in ("L0", "L1", "L2", "L2-8", "L3", "L4-m6", "L4-m7")}
    return keys, rows


def test_sc_a_needs_more_right_and_fewer_on_neither_kind(cm):
    keys, _ = new_set(set(), set())
    two = [q for q in keys if "-B-" in q]
    many = [q for q in keys if "-M-" in q]
    ok = lambda right: {q: q in right for q in keys}          # noqa: E731
    a = cm.sc_a(ok(two[:6] + many[:3]), ok(two[:4] + many[:3]), keys)
    assert a["passed"] and a["said"] == "no clear difference" and (a["m7"], a["m6"]) == (9, 7)
    a = cm.sc_a(ok(two[:8] + many[:1]), ok(two[:4] + many[:3]), keys)
    assert not a["passed"], "more in total but fewer on one kind fails"
    a = cm.sc_a(ok(two[:6] + many[:3]), ok(many[:3]), keys)
    assert a["passed"] and a["said"] == "better" and a["p"] < 0.05     # 6 wins, 0 losses
    assert cm.sc_a(ok(two[:4]), ok(two[:4]), keys)["passed"] is False      # a tie is no pass


def test_sc_c_fails_on_a_dear_question_or_a_cost_stop(cm):
    ok = {"L3": {"A": row("A", "many", True, cost=0.10)}}
    assert cm.sc_c(ok)["passed"]
    assert not cm.sc_c({"L3": {"A": row("A", "many", True, cost=0.2501)}})["passed"]
    assert not cm.sc_c({"L4-m7": {"A": row("A", "many", True, cost=0.05, steps=[{"kind": "cost_stop"}])}})["passed"]


def test_the_new_set_report_checks_the_judge_field_and_the_drops(cm):
    keys, rows = new_set({"M7-B-01", "M7-B-02"}, {"M7-B-01"})
    text = cm.new_set_report(rows, keys, {v: {} for v in rows}, ALIASES)
    assert "SC-A (20 list questions): M7 judge 2, M6 judge 1" in text and "passed" in text
    assert "Number questions, apart (4)" in text and "SC-C on the new set" in text
    assert text.count("\n  M7-") == 24
    with pytest.raises(ValueError, match="judge field"):
        cm.new_set_report({**rows, "L4-m7": {q: {**r, "judge": "m6"} for q, r in rows["L4-m7"].items()}}, keys, {v: {} for v in rows}, ALIASES)
    with pytest.raises(ValueError, match="not a question"):
        cm.new_set_report(rows, keys, {v: {} for v in rows}, ALIASES, drop=["M7-X-01"])
    assert "SC-A (19 list questions)" in cm.new_set_report(rows, keys, {v: {} for v in rows}, ALIASES, drop=["M7-B-03"])


def test_the_allowance_is_the_smallest_that_a_harmless_change_passes_9_times_in_10(cm):
    groups = {("m5", "many"): 16, ("m5", "two_years"): 16, ("m5", "level2"): 2, ("test", "R"): 12, ("test", "D"): 6}
    # The rules (section 3): with no loss allowed, a harmless change fails about 4 times in 10 if 1 percent of answers are lost.
    assert 1 - cm.pass_share(groups, 0.02, 0, trials=4000) == pytest.approx(0.4, abs=0.08)
    n = cm.allowance(groups, 0.05)
    assert cm.pass_share(groups, 0.05, n) >= 0.9 > cm.pass_share(groups, 0.05, n - 1)
    assert cm.allowance(groups, 0.10) >= n


def test_noise_counts_at_least_one_change_on_per_filing_questions(cm):
    keys = {q: key(q, "many") for q in ("A", "B", "C")}
    base = {q: row(q, "many", True) for q in keys}
    new = {**base, "C": row("C", "many", False, path="level2")}           # another path: left out
    nz = cm.noise(new, base, keys, {}, {}, ALIASES)
    assert (nz["n"], nz["changed"], nz["rate"]) == (2, 0, 0.5)
    nz = cm.noise({**base, "B": row("B", "many", False)}, base, keys, {}, {}, ALIASES)
    assert (nz["changed"], nz["rate"]) == (1, pytest.approx(1 / 3))


def test_the_harm_check_decides_only_on_questions_both_judges_send_to_a_per_filing_path(cm):
    keys = {q: key(q, "many") for q in ("A", "B", "C", "D")}
    r6 = {q: row(q, "many", q in "ABC", "m6") for q in keys}
    r7 = {q: row(q, "many", q in "AB", "m7") for q in keys}                  # loses C
    r7["D"] = row("D", "many", True, "m7", path="level2")                     # wins D, but on another path
    r3 = {q: row(q, "many", True) for q in keys}
    per_set = {"m5": (r7, r6, r3, keys, {"L4-m7": {}, "L4-m6": {}, "L3": {}}, ALIASES)}
    text = cm.harm_report(per_set, 0)
    assert "SC-B on 3 questions" in text and "Total: M6 judge minus M7 judge 1: failed" in text and "m5:C" in text
    assert "Shown apart, decides nothing: 1 questions" in text
    assert "Total: M6 judge minus M7 judge 1: passed" in cm.harm_report(per_set, 1)


def test_the_outside_refusal_is_no_per_filing_path(cm):
    """Round 1 review: "outside" refuses with no search and no judge, so it cannot decide SC-B or the noise."""
    assert [cm.per_filing({"path": p}) for p in ("many", "two_years", "many_two_years", "level2", "outside", "")] == [True] * 3 + [False] * 3


def test_the_harm_check_also_gives_the_rest_of_sc_c(cm):
    """Round 1 review: the rules give SC-C on the harm-check runs too (sections 2 and 3)."""
    keys = {q: key(q, "many") for q in ("A", "B")}
    r6 = {q: row(q, "many", True, "m6") for q in keys}
    r7 = {q: row(q, "many", True, "m7") for q in keys}
    per_set = {"m5": (r7, r6, r6, keys, {"L4-m7": {}, "L4-m6": {}, "L3": {}}, ALIASES)}
    assert "SC-C on the harm-check runs" in cm.harm_report(per_set, 0) and "(limit 0.25): passed" in cm.harm_report(per_set, 0)
    r7["B"] = row("B", "many", True, "m7", cost=0.30)
    assert "(limit 0.25): failed [('m5 L4-m7', 'B')]" in cm.harm_report(per_set, 0)


def test_a_dropped_question_decides_nothing_also_in_sc_c(cm):
    keys, rows = new_set(set(), set())
    rows["L3"]["M7-B-01"]["cost_usd"] = 0.30
    assert "failed" in cm.new_set_report(rows, keys, {v: {} for v in rows}, ALIASES).split("SC-C")[1].split("\n")[0]
    assert ": passed" in cm.new_set_report(rows, keys, {v: {} for v in rows}, ALIASES, drop=["M7-B-01"]).split("SC-C")[1].split("\n")[0]


def test_the_lenient_reading_is_shown_and_decides_nothing(cm):
    keys, rows = new_set({"M7-B-01"}, set())
    text = cm.new_set_report(rows, keys, {v: {} for v in rows}, ALIASES)
    assert "Shown next to the scorer, decides nothing: right_or_stated takes" in text and "L4-m7 1" in text.split("right_or_stated")[1]


def test_the_route_logs_give_the_planned_groups(cm):
    groups = cm.harm_groups({w: cm.c5.read_log(ROOT / p) for w, p in cm.ROUTE_LOGS.items()})
    assert sum(n for (w, _), n in groups.items() if w == "m5") == 34
    assert sum(n for (w, _), n in groups.items() if w == "test") == 18


def test_the_practice_test_checks_each_judge_filing_by_filing(cm):
    keys = {"A": {**key("A", "many_two_years"), "evidence": "[{'accession': 'F-1', 'ticker': 'F', 'phrase': 'x'}]"}}

    def judged(verdicts):
        return [{"kind": "judge", "inputs": {"accession": a}, "outputs": {"final_verdict": v}, "ok": True} for a, v in verdicts.items()]
    rows = {v: {"A": row("A", "many_two_years", True, v.removeprefix("L4-") if v.startswith("L4-") else None)} for v in ("L3", "L4-m6", "L4-m7")}
    rows["L4-m6"]["A"]["steps"] = judged({"F-1": "no", "T-1": "no"})
    rows["L4-m7"]["A"]["steps"] = judged({"F-1": "yes", "T-1": "yes"})
    assert cm.filing_check(rows["L4-m6"], keys) == {"evidence": (0, 1), "other": (0, 1)}
    assert cm.filing_check(rows["L4-m7"], keys) == {"evidence": (1, 1), "other": (1, 1)}
    text = cm.practice_report(rows, keys, {v: {} for v in rows}, ALIASES)
    assert "decides nothing" in text and "at least as many right" in text
    rows["L4-m7"]["A"]["reply"] = {"answer": "x", "companies": ["AAPL"], "refused": False}
    assert "the owner decides before the unseal" in cm.practice_report(rows, keys, {v: {} for v in rows}, ALIASES)


def test_made_up_answers_score_as_expected_over_every_kind(cm):
    keys = {"S": key("S", "many", ["F", "TSLA"]), "N": {**key("N", "level2", 9226.0, "number"), "question": "What was revenue, in millions of dollars?"},
            "C": {**key("C", "many", "yes", "choice"), "options": ["yes", "no"]}}
    assert cm.made_up_check(keys, ALIASES) == []


def test_the_levels_table_shows_every_level_by_kind_and_no_overall_winner(cm, cl):
    keys, rows = new_set({"M7-M-01"}, set())
    text = cl.report("m7", {"m7": (rows, keys, {v: {} for v in rows}, ALIASES)})
    assert text.count("| Level 4, M7 judge |") == 3 and "new hidden set, kind many: 8 questions" in text
    assert "many (8): right only with Level 4 (M7 judge) 1, only with Level 3 0" in text and "no clear difference" in text
    assert "Level 3 has no path for these questions" in text
    older = cl.report("older", {"m6": (rows, keys, {v: {} for v in rows}, ALIASES)})
    assert "Level 4, M7 judge" not in older and "no fresh test (D111)" in older and "beats" not in older


def test_the_levels_table_leaves_out_a_dropped_question(cm, cl):
    """Rules, section 5: a rejected key is left out of every result by ID."""
    keys, rows = new_set({"M7-M-01"}, set())
    text = cl.report("m7", {"m7": (rows, keys, {v: {} for v in rows}, ALIASES)}, drop=["M7-M-01"])
    assert "Left out after the owner's checks: M7-M-01" in text and "kind many: 7 questions" in text
    assert "many (7): right only with Level 4 (M7 judge) 0" in text
    with pytest.raises(ValueError, match="not a question"):
        cl.report("m7", {"m7": (rows, keys, {v: {} for v in rows}, ALIASES)}, drop=["M7-X-01"])
    assert cl.parse_args(["--set", "m7", "--out", "x", "--drop", "M7-M-01"]).drop == ["M7-M-01"]


def test_the_lenient_reading_is_shown_in_every_report(cm, cl):
    """Round 2 review: rules, section 2, show right_or_stated next to the scorer, not only on the new set."""
    keys, rows = new_set({"M7-B-01"}, set())
    assert "right_or_stated takes" in cl.report("m7", {"m7": (rows, keys, {v: {} for v in rows}, ALIASES)})
    small = {"A": key("A", "many")}
    r = {v: {"A": row("A", "many", True, v.removeprefix("L4-") if v.startswith("L4-") else None)} for v in ("L3", "L4-m6", "L4-m7")}
    assert "right_or_stated takes" in cm.practice_report(r, small, {v: {} for v in r}, ALIASES)
    per_set = {"m5": (r["L4-m7"], r["L4-m6"], r["L3"], small, {"L4-m7": {}, "L4-m6": {}, "L3": {}}, ALIASES)}
    assert "right_or_stated takes m5 L4-m7 1, m5 L4-m6 1" in cm.harm_report(per_set, 0)


def test_the_lenient_reading_never_takes_less_than_the_scorer(cm):
    """Round 3 review: without the grades, a free-text choice answer was read by keywords, so the lenient count could be lower."""
    keys = {"C": {**key("C", "many", "yes", "choice"), "options": ["yes", "no"]},
            "N": {**key("N", "level2", 5.0, "number"), "question": "How many plants?"}}
    rows = {"C": {"reply": {"answer": "The filing says so, in its own words.", "refused": False}},
            "N": {"reply": {"answer": "It had 5 plants.", "value": None, "refused": False}}}
    assert cm.lenient(rows, keys, "m6", {"C": True, "N": False}) == 2      # the grade decides C, the text gives N
    assert cm.lenient(rows, keys, "m6", {"C": False, "N": False}) == 1


def test_the_allowance_is_refused_after_the_unseal(cm, monkeypatch, tmp_path, capsys):
    """Round 2 review: rules, section 3, fix the allowance before the unseal."""
    seal = tmp_path / "seal.json"
    seal.write_text(json.dumps({"unsealed": False}))
    assert cm.still_sealed(seal)
    seal.write_text(json.dumps({"unsealed": True}))
    assert not cm.still_sealed(seal)
    monkeypatch.setattr(cm, "still_sealed", lambda: False)
    from procrisk import config
    monkeypatch.setattr(config, "load_env", lambda: None)
    monkeypatch.setattr(config, "model", lambda name: "deepseek.v3.2")
    assert cm.main(["allowance", "--out", str(tmp_path / "out.txt")]) == 2
    assert "unsealed" in capsys.readouterr().err and not (tmp_path / "out.txt").exists()


def test_sc_b_reads_its_allowance_only_from_the_file_written_before_the_unseal(cm, monkeypatch, tmp_path):
    """Round 4 review: a number typed after the answers were seen could pass SC-B. Now the allowance step writes it once,
    while the set is sealed, and SC-B reads only that file, as committed."""
    file = tmp_path / "m7_allowance.json"
    with pytest.raises(ValueError, match="missing"):
        cm.read_allowance(file, committed=lambda: True)
    monkeypatch.setattr(cm, "still_sealed", lambda: True)
    cm.write_allowance({"allowance": 2}, file)
    assert cm.read_allowance(file, committed=lambda: True) == 2
    with pytest.raises(ValueError, match="committed"):
        cm.read_allowance(file, committed=lambda: False)
    with pytest.raises(ValueError, match="fixed once"):
        cm.write_allowance({"allowance": 9}, file)
    file.write_text(json.dumps({"allowance": 9}))
    with pytest.raises(ValueError, match="before the unseal"):
        cm.read_allowance(file, committed=lambda: True)
    monkeypatch.setattr(cm, "still_sealed", lambda: False)
    with pytest.raises(ValueError, match="unsealed"):
        cm.write_allowance({"allowance": 1}, tmp_path / "other.json")
    with pytest.raises(SystemExit):
        cm.parse_args(["harm", "--out", "x"])          # SC-B runs through harm_check_m6.py --m7 only


def test_the_m6_harm_check_tool_gives_m7s_sc_b(monkeypatch, tmp_path, capsys):
    """The rules name scripts/harm_check_m6.py as SC-B's tool, with new baselines and allowance. M6's own use stays."""
    hc = load("harm_check_m6")
    assert hc.parse_args(["--m7", "--out", "x"]).m7
    assert hc.parse_args(["--set", "m5", "--new", "a_m5.jsonl", "--out", "x"]).set == "m5"
    for argv in (["--m7", "--set", "m5", "--out", "x"], ["--out", "x"]):
        with pytest.raises(SystemExit):
            hc.parse_args(argv)
    from procrisk import config                          # CI has no .env: the settings are made up here
    monkeypatch.setattr(config, "load_env", lambda: None)
    monkeypatch.setattr(config, "model", lambda name: "deepseek.v3.2")
    # A stand-in comparison module, so the test does not depend on which logs the repository holds today: a ValueError
    # from harm_text (a missing log or allowance) stops the tool, and a report is written only when it succeeds.
    fake = tmp_path / "repo"
    (fake / "scripts").mkdir(parents=True)
    (fake / "config").mkdir()
    (fake / "config" / "companies.json").write_text(json.dumps({"aliases": {}}), encoding="utf-8")
    (fake / "scripts" / "compare_m7_runs.py").write_text(
        "def harm_text(model, aliases):\n    raise ValueError('the allowance file is missing')\n", encoding="utf-8")
    monkeypatch.setattr(hc, "ROOT", fake)
    assert hc.main(["--m7", "--out", str(tmp_path / "out.txt")]) == 2
    assert "Stopped: the allowance file is missing" in capsys.readouterr().err and not (tmp_path / "out.txt").exists()
    (fake / "scripts" / "compare_m7_runs.py").write_text("def harm_text(model, aliases):\n    return 'SC-B report'\n", encoding="utf-8")
    assert hc.main(["--m7", "--out", str(tmp_path / "out.txt")]) == 0
    assert (tmp_path / "out.txt").read_text(encoding="utf-8").startswith("scripts/harm_check_m6.py --m7\n\nSC-B report")


def test_the_harm_check_tool_fits_the_real_compare_module(cm):
    """PR #220 round 4 review: the stand-in above has harm_text(model, aliases), and main_m7 calls it that way. Here the real
    module, at the path main_m7 loads, takes the same call, so a change to its signature fails a test."""
    hc = load("harm_check_m6")
    assert (hc.ROOT / "scripts" / "compare_m7_runs.py").resolve() == (ROOT / "scripts" / "compare_m7_runs.py").resolve()
    assert "cm.harm_text(config.model(\"ANSWER_MODEL\"), aliases)" in inspect.getsource(hc.main_m7)
    inspect.signature(cm.harm_text).bind("deepseek.v3.2", ALIASES)


def test_the_real_harm_text_refuses_a_missing_or_incomplete_log(cm, monkeypatch, tmp_path):
    """PR #220 round 2 review: the stand-in above skips compare_m7_runs.harm_text, so its refusal is tested here on a
    temporary folder with made-up questions, not on the repository's logs."""
    monkeypatch.setattr(cm.testset, "questions", lambda which, root: [{"qid": "A"}, {"qid": "B"}])
    with pytest.raises(ValueError, match="the L4-m7 log of the m5 set cannot be compared: L4-m7: 2 answers missing"):
        cm.harm_text("deepseek.v3.2", ALIASES, folder=tmp_path)
    log = cm.runs.log_path("L4-m7", "m5", tmp_path)
    log.write_text(json.dumps({"qid": "A"}) + "\n" + json.dumps({"qid": "B", "failed": True}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="the L4-m7 log of the m5 set cannot be compared: L4-m7: 1 answers missing"):
        cm.harm_text("deepseek.v3.2", ALIASES, folder=tmp_path)


def test_an_incomplete_m7_log_is_not_graded(monkeypatch, tmp_path):
    """Round 2 review: a log is graded once, so an M7 log is graded only when every question has an answer."""
    gc = load("grade_choices")
    monkeypatch.setattr(gc, "ROOT", tmp_path)
    folder = tmp_path / "eval" / "runs" / "m7"
    folder.mkdir(parents=True)
    log = folder / "L3_m6.jsonl"
    log.write_text(json.dumps({"qid": "A"}) + "\n" + json.dumps({"qid": "B", "failed": True}) + "\n")
    questions = [{"qid": "A"}, {"qid": "B"}]
    assert "lacks 1 answers" in gc.m7_incomplete_problem(log, questions)
    log.write_text(log.read_text() + json.dumps({"qid": "B"}) + "\n")
    assert gc.m7_incomplete_problem(log, questions) is None
    other = tmp_path / "x_m6.jsonl"
    other.write_text(json.dumps({"qid": "A"}) + "\n")
    assert gc.m7_incomplete_problem(other, questions) is None          # older logs are not checked


def test_score_answers_and_the_grader_know_the_m7_set():
    sa, gc, er = load("score_answers"), load("grade_choices"), load("eval_retrieval")
    assert sa.needs_grades("m7") and sa.parse_args(["x_m7.jsonl", "--m7-set", "--grades", "g"]).m7_set
    assert gc.parse_args(["x_m7.jsonl", "--m7-set"]).m7_set
    assert er.parse_args(["--m7-set"]).m7_set and "M7 set" in er.source_text("m7")
