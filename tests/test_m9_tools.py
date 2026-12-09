"""M9's tools: the L4-m9 run, F1 for list questions and the m9 comparison (specs/014-judge-year-check/spec.md,
FR-003 to FR-005 and the measurement rules). Made-up keys and answers: no sealed question is read, nothing is paid."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from test_m7_runs import MODEL, Runtime, answer_with, bench, question, tool  # noqa: E402,F401  (fixtures)
from test_compare_m7_runs import cm, load  # noqa: E402,F401  (fixture)
from procrisk import search_text  # noqa: E402

ALIASES = {"AAPL": ["Apple"], "F": ["Ford"], "TSLA": ["Tesla"]}


# FR-003: the run tool.

def test_m9_runs_only_when_asked_and_alone(tool):
    assert "L4-m9" not in tool.VARIANTS
    for which in ("m6", "m7", "m5", "test"):
        assert "L4-m9" not in tool.variants(which, False)
    assert tool.variants("m6", False, m9=True) == ("L4-m9",)
    assert tool.variants("m7", False, m9=True) == ("L4-m9",)


def test_the_m9_log_has_its_own_name_and_settings(tool, tmp_path):
    assert tool.log_path("L4-m9", "m6", tmp_path).name == "L4-m9_m6.jsonl"
    s = tool.settings("L4-m9", MODEL)
    assert s == {**tool.settings("L4-m7", MODEL), "judge": "m9"}
    assert s["one_company_text"] == search_text.LIMIT and s["router"] == "ai4" and s["level"] == 4


def test_m9_answers_with_the_m9_judge(tool, bench):
    b = bench(Runtime())
    got = answer_with(tool, b)("L4-m9", question(1))
    assert got["judge"] == "m9" and tool.matches(got, "L4-m9", MODEL)


def test_left_and_problems_cover_only_m9_when_asked(tool, tmp_path):
    qs = [question(1), question(2)]
    assert tool.left(qs, "m6", False, tmp_path, m9=True) == [(q, "L4-m9") for q in qs]
    file = tool.log_path("L4-m9", "m6", tmp_path)
    file.parent.mkdir(parents=True, exist_ok=True)
    good = {"qid": "M6-L-01", **tool.settings("L4-m9", MODEL), "reply": {}, "usd": 0.01}
    file.write_text(json.dumps(good) + "\n" + json.dumps({**good, "qid": "M6-L-02", "judge": "m7"}) + "\n")
    assert tool.left(qs, "m6", False, tmp_path, m9=True) == []
    assert tool.problems(qs, "m6", MODEL, False, tmp_path, m9=True) == ["L4-m9: 1 answers with other settings"]


def test_the_m9_flag_is_for_the_m6_and_m7_sets_only(tool):
    assert tool.parse_args(["--set", "m6", "--m9-judge"]).m9_judge
    assert tool.parse_args(["--set", "m7", "--m9-judge"]).m9_judge
    for argv in (["--set", "m5", "--m9-judge"], ["--set", "test", "--m9-judge"], ["--set", "m5", "--m9-judge", "--m7-judge"]):
        with pytest.raises(SystemExit):
            tool.parse_args(argv)


class _Conn:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql):
        return SimpleNamespace(fetchall=lambda: [])


def _fake_main(tool, monkeypatch, tmp_path, ran):
    """main() of m7_runs on fakes: one question, no database, no AWS. The saved logs of eval/runs/m7 are read only."""
    from procrisk.agent import wiring
    q = {**question(1), "qid": "M6-M-90", "qtype": "many"}         # a question no saved log holds
    vectors = tmp_path / "vectors.json"
    vectors.write_text(json.dumps({wiring.vector_key(tool.DIMS, q["question"]): [0.0]}))
    monkeypatch.setattr(tool.config, "load_env", lambda: None)
    monkeypatch.setattr(tool.config, "model", lambda name: MODEL)
    monkeypatch.setattr(tool.testset, "questions", lambda which, root: [q])
    monkeypatch.setattr(tool, "VECTORS", vectors)
    monkeypatch.setattr(tool.db, "connect", lambda info: _Conn())
    monkeypatch.setattr(tool.config, "db_conninfo", lambda: "")
    monkeypatch.setattr(tool.router, "load_filings", lambda conn: [])
    monkeypatch.setattr(tool.wiring, "check_filings", lambda filings, listed: [])
    monkeypatch.setattr(tool, "load_prices", lambda: {MODEL: {}})
    monkeypatch.setattr(tool, "frozen_problem", lambda conn: None)
    monkeypatch.setattr(tool, "run", lambda todo, bench, which: ran.append(list(todo)) or 0)
    import boto3
    monkeypatch.setattr(boto3, "Session", lambda **kw: SimpleNamespace(client=lambda *a, **k: None))
    return q


def test_main_with_the_m9_flag_estimates_and_runs_only_l4_m9(tool, monkeypatch, tmp_path, capsys):
    """Review 9: without m9 passed through main, a paid run would answer the other levels too."""
    ran = []
    q = _fake_main(tool, monkeypatch, tmp_path, ran)
    assert tool.main(["--set", "m6", "--m9-judge"]) == 0
    out = capsys.readouterr().out
    level_lines = [line for line in out.splitlines() if "answers left, likely" in line and not line.startswith("All:")]
    assert len(level_lines) == 1 and level_lines[0].startswith("L4-m9: 1 answers left")
    assert ran == []                                                # the dry run pays nothing
    assert tool.main(["--set", "m6", "--m9-judge", "--confirm-cost", "--cap", "100"]) == 0
    assert ran == [[(q, "L4-m9")]]
    assert "Not complete: 1 problems, the first: L4-m9: 1 answers missing." in capsys.readouterr().out


# FR-004: F1.

@pytest.fixture(scope="module")
def sa():
    return load("score_answers")


def k(answer, kind="many", answer_kind="set"):
    return {"qid": "Q", "qtype": kind, "answer_kind": answer_kind, "answer": answer}


@pytest.mark.parametrize("companies, answer, f1", [
    (["F"], ["F"], 1.0),
    (["Ford", "apple"], ["F", "AAPL"], 1.0),          # names and case through to_tickers
    (["F", "AAPL"], ["F"], 2 * 0.5 * 1 / 1.5),        # P 1/2, R 1
    (["F"], ["F", "AAPL", "TSLA"], 2 * 1 * (1 / 3) / (1 + 1 / 3)),
    (["AAPL"], ["F"], 0.0),
    ([], ["F"], 0.0),
    (["F"], [], 0.0),
    ([], [], 1.0),
    (None, ["F"], 0.0),
])
def test_f1_matches_hand_worked_cases(sa, companies, answer, f1):
    assert sa.set_f1(k(answer), {"companies": companies}, ALIASES) == pytest.approx(f1)


def test_a_refused_answer_is_an_empty_list(sa):
    assert sa.set_f1(k(["F"]), {"refused": True, "companies": ["F"]}, ALIASES) == 0.0
    assert sa.set_f1(k([]), {"refused": True}, ALIASES) == 1.0


def test_f1_is_none_for_other_answer_kinds(sa):
    assert sa.set_f1(k(5.0, "level2", "number"), {"value": 5.0}, ALIASES) is None


# FR-005 and the rules: the m9 comparison.

def keys_of(n_list=4, n_other=2):
    keys = {f"M6-M-{i:02d}": {"qid": f"M6-M-{i:02d}", "qtype": "many", "answer_kind": "set", "answer": ["F", "TSLA"],
                              "question": "q", "options": []} for i in range(1, n_list + 1)}
    keys |= {f"M6-L-{i:02d}": {"qid": f"M6-L-{i:02d}", "qtype": "level2", "answer_kind": "number", "answer": 5.0,
                               "question": "q", "options": []} for i in range(1, n_other + 1)}
    return keys


def rows_of(keys, companies, value=5.0, judge=None):
    """companies: qid -> list for list questions; every number question gets `value`."""
    return {q: {"qid": q, "qtype": kk["qtype"], "judge": judge, "cost_usd": 0.01, "steps": [], "quotes": [], "path": kk["qtype"],
                "reply": ({"answer": "x", "companies": companies[q], "refused": False} if kk["answer_kind"] == "set"
                          else {"answer": "x", "value": value, "refused": False})} for q, kk in keys.items()}


def test_company_errors_count_extra_and_missed(cm):
    keys = keys_of(2, 0)
    rows = rows_of(keys, {"M6-M-01": ["F", "AAPL"], "M6-M-02": []})
    assert cm.company_errors(rows, keys, ALIASES) == (1 + 1) + 2       # AAPL extra, TSLA missed; then both missed


def test_a_refused_answer_lists_no_company_in_the_company_errors(cm):
    keys = keys_of(1, 0)
    rows = rows_of(keys, {"M6-M-01": ["F", "TSLA"]})
    rows["M6-M-01"]["reply"]["refused"] = True
    assert cm.company_errors(rows, keys, ALIASES) == 2             # both key companies missed


def test_the_score_adds_f1_for_each_list_and_1_or_0_for_each_other_question(cm):
    """The README's score out of 23: part credit for a list, right or wrong for a number (the owner, 8 Dec 2026)."""
    keys = keys_of(2, 2)
    rows = rows_of(keys, {"M6-M-01": ["F", "TSLA"], "M6-M-02": ["F"]})
    rows["M6-L-02"]["reply"]["value"] = 99.0
    ok = cm.right("m6", rows, keys, {}, ALIASES)
    assert cm.score(ok, rows, keys, ALIASES) == pytest.approx(1 + 2 / 3 + 1 + 0)
    assert cm.score({q: False for q in keys}, rows_of(keys, {"M6-M-01": [], "M6-M-02": []}), keys, ALIASES) == 0.0


def test_mean_f1_with_no_list_question_is_0(cm):
    keys = keys_of(0, 2)
    assert cm.mean_f1(rows_of(keys, {}), keys, ALIASES) == 0.0


def test_mean_f1_is_over_list_questions_only(cm):
    keys = keys_of(2, 2)
    rows = rows_of(keys, {"M6-M-01": ["F", "TSLA"], "M6-M-02": ["AAPL"]}, value=99.0)
    assert cm.mean_f1(rows, keys, ALIASES) == pytest.approx(0.5)


def _practice(cm, m9_companies, m7_companies, m9_value=5.0):
    keys = keys_of(4, 2)
    rows = {"L4-m7": rows_of(keys, m7_companies, judge="m7"), "L4-m9": rows_of(keys, m9_companies, value=m9_value, judge="m9")}
    ok = {v: cm.right("m6", rows[v], keys, {}, ALIASES) for v in rows}
    return cm.practice_m9(ok, rows, keys, ALIASES)


BASE = {"M6-M-01": ["F", "TSLA"], "M6-M-02": ["F", "TSLA"], "M6-M-03": ["F", "TSLA", "AAPL"], "M6-M-04": ["F"]}


def test_the_practice_passes_with_as_many_exact_and_fewer_company_errors(cm):
    better = {**BASE, "M6-M-03": ["F", "TSLA"]}                    # exact 3 against 2, errors 1 against 2
    p = _practice(cm, better, BASE)
    assert p["passed"] and p["a"] == (3, 2) and p["b"] == (1, 2) and p["c"] == (2, 2)


HEAVY = {**BASE, "M6-M-04": ["AAPL"]}                               # exact 2, errors 1 + 3 = 4


def test_a_tie_on_exact_passes_with_fewer_company_errors(cm):
    tie = {**BASE, "M6-M-03": ["F"], "M6-M-04": ["F"]}              # exact 2, errors 2
    p = _practice(cm, tie, HEAVY)
    assert p["a"] == (2, 2) and p["b"] == (2, 4) and p["passed"]


def test_the_practice_fails_on_fewer_exact(cm):
    fewer = {**BASE, "M6-M-01": ["F"], "M6-M-03": ["F"], "M6-M-04": ["F"]}   # exact 1, errors 3
    p = _practice(cm, fewer, HEAVY)
    assert p["a"] == (1, 2) and p["b"] == (3, 4) and not p["passed"]


def test_the_practice_fails_when_other_questions_lose(cm):
    better = {**BASE, "M6-M-03": ["F", "TSLA"]}
    p = _practice(cm, better, BASE, m9_value=99.0)
    assert p["c"] == (0, 2) and not p["passed"]


def test_the_practice_fails_without_fewer_company_errors(cm):
    assert not _practice(cm, BASE, BASE)["passed"]


def _levels(cm, keys, m9_companies):
    names = ("L0", "L1", "L2", "L2-8", "L3", "L4-m6", "L4-m7")
    rows = {v: rows_of(keys, BASE, judge=v.removeprefix("L4-") if v.startswith("L4-") else None) for v in names}
    rows["L4-m9"] = rows_of(keys, m9_companies, judge="m9")
    return rows


def test_the_m6_report_shows_exact_and_f1_for_every_level_and_the_rule(cm):
    keys = keys_of(4, 2)
    rows = _levels(cm, keys, {**BASE, "M6-M-03": ["F", "TSLA"]})
    text = cm.m9_report("m6", rows, keys, {v: {} for v in rows}, ALIASES)
    for v in rows:
        assert f"{v}:" in text
    assert "mean F1" in text and "exact" in text
    assert "6 and 7 Dec 2026" in text
    assert "Practice rule: passed" in text


def m7_keys():
    """The made-up set plus M7-L-01, the question D124 leaves out of every M7 result."""
    keys = keys_of(4, 2)
    keys["M7-L-01"] = {**keys["M6-L-01"], "qid": "M7-L-01"}
    return keys


def test_the_m7_report_gives_the_paired_count_and_the_said_word(cm):
    keys = m7_keys()
    rows = _levels(cm, keys, {**BASE, "M6-M-03": ["F", "TSLA"]})
    rows["L4-m9"]["M7-L-01"]["cost_usd"] = 0.30                     # the left-out question decides nothing, also in SC-C
    text = cm.m9_report("m7", rows, keys, {v: {} for v in rows}, ALIASES, drop=("M7-L-01",))
    assert "Left out: M7-L-01" in text
    assert "SC-C: the most one L4-m9 question cost USD 0.0100 (limit 0.25): passed" in text
    assert "M9 on the m7 set (6 questions, 4 list questions)" in text
    assert "L4-m9: exact 5 of 6, list questions exact 3 of 4, number questions exact 2 of 2," in text
    assert "right only with m9 1, only with m7 0" in text and "Said: no clear difference" in text
    assert "Practice rule" not in text


@pytest.mark.parametrize("m9_right, m7_right, said", [
    (6, 0, "better"),                  # 6 gained, none lost: p = 0.031
    (5, 0, "no clear difference"),     # 5 gained, none lost: p = 0.0625
    (0, 1, "worse"),                   # fewer right
    (3, 3, "no clear difference"),     # a tie
], ids=["better", "gain_with_p_too_high", "worse", "tie"])
def test_the_m7_report_says_better_only_with_more_right_and_p_below_005(cm, m9_right, m7_right, said):
    keys = {f"M6-M-{i:02d}": {"qid": f"M6-M-{i:02d}", "qtype": "many", "answer_kind": "set", "answer": ["F"],
                              "question": "q", "options": []} for i in range(1, 7)}
    qs = sorted(keys)

    def companies(n):
        return {q: ["F"] if i < n else ["AAPL"] for i, q in enumerate(qs)}
    rows = {"L4-m7": rows_of(keys, companies(m7_right), judge="m7"), "L4-m9": rows_of(keys, companies(m9_right), judge="m9")}
    text = cm.m9_report("m7", rows, keys, {v: {} for v in rows}, ALIASES)
    assert f"Said: {said}." in text


def test_a_tie_with_different_questions_right_is_no_clear_difference(cm):
    keys = {f"M6-M-{i:02d}": {"qid": f"M6-M-{i:02d}", "qtype": "many", "answer_kind": "set", "answer": ["F"],
                              "question": "q", "options": []} for i in range(1, 7)}
    qs = sorted(keys)
    m7 = {q: ["F"] if i < 3 else ["AAPL"] for i, q in enumerate(qs)}
    m9 = {q: ["F"] if i >= 3 else ["AAPL"] for i, q in enumerate(qs)}
    rows = {"L4-m7": rows_of(keys, m7, judge="m7"), "L4-m9": rows_of(keys, m9, judge="m9")}
    text = cm.m9_report("m7", rows, keys, {v: {} for v in rows}, ALIASES)
    assert "right only with m9 3, only with m7 3" in text and "Said: no clear difference." in text


def test_each_level_line_gives_exact_numbers_f1_and_company_errors(cm):
    """FR-005: worked by hand. L4-m7: F1 per list question 1, 1, 0.8 (P 2/3, R 1) and 2/3 (P 1, R 1/2), mean 0.867,
    errors 2, one number question wrong. L4-m9: M6-M-03 right, mean F1 0.917, errors 1."""
    keys = keys_of(4, 2)
    rows = {"L4-m7": rows_of(keys, BASE, judge="m7"), "L4-m9": rows_of(keys, {**BASE, "M6-M-03": ["F", "TSLA"]}, judge="m9")}
    rows["L4-m7"]["M6-L-01"]["reply"]["value"] = 99.0
    lines = cm.m9_report("m6", rows, keys, {v: {} for v in rows}, ALIASES).splitlines()
    assert ("  L4-m7: exact 3 of 6, list questions exact 2 of 4, number questions exact 1 of 2, mean F1 0.867, "
            "company errors 2, score out of 6 4.47") in lines                 # 1 + 1 + 0.8 + 0.667 + 1 + 0
    assert ("  L4-m9: exact 5 of 6, list questions exact 3 of 4, number questions exact 2 of 2, mean F1 0.917, "
            "company errors 1, score out of 6 5.67") in lines                 # 1 + 1 + 1 + 0.667 + 1 + 1


def test_the_paired_count_covers_the_list_questions_only(cm):
    """Spec rule 5: the paired count and p are over the list questions. A number question decides nothing there."""
    keys = keys_of(4, 2)
    rows = {"L4-m7": rows_of(keys, BASE, value=99.0, judge="m7"), "L4-m9": rows_of(keys, BASE, judge="m9")}
    text = cm.m9_report("m7", rows, keys, {v: {} for v in rows}, ALIASES)
    assert "right only with m9 0, only with m7 0" in text and "Said: no clear difference." in text


def test_the_m6_report_says_when_the_practice_fails(cm):
    keys = keys_of(4, 2)
    rows = _levels(cm, keys, BASE)                                  # L4-m9 = L4-m7: no fewer company errors
    text = cm.m9_report("m6", rows, keys, {v: {} for v in rows}, ALIASES)
    assert "Practice rule: failed." in text and "Practice rule: passed" not in text


def test_the_practice_fails_on_one_other_question_lost(cm):
    better = {**BASE, "M6-M-03": ["F", "TSLA"]}
    keys = keys_of(4, 2)
    rows = {"L4-m7": rows_of(keys, BASE, judge="m7"), "L4-m9": rows_of(keys, better, judge="m9")}
    rows["L4-m9"]["M6-L-02"]["reply"]["value"] = 99.0
    ok = {v: cm.right("m6", rows[v], keys, {}, ALIASES) for v in rows}
    p = cm.practice_m9(ok, rows, keys, ALIASES)
    assert p["c"] == (1, 2) and not p["passed"]


def test_the_report_shows_a_question_over_the_cost_limit(cm):
    keys = keys_of(4, 2)
    rows = _levels(cm, keys, {**BASE, "M6-M-03": ["F", "TSLA"]})
    last = sorted(keys)[-1]
    rows["L4-m9"][last]["cost_usd"] = 0.30
    text = cm.m9_report("m6", rows, keys, {v: {} for v in rows}, ALIASES)
    sc_c = next(line for line in text.splitlines() if line.startswith("SC-C"))
    assert "USD 0.3000" in sc_c and "failed" in sc_c and last in sc_c


def test_the_m7_report_stops_unless_m7_l_01_is_left_out(cm):
    """Spec rule 5: scored on 23, as in D125. Running without --drop M7-L-01 would score 24."""
    keys = m7_keys()
    rows = _levels(cm, keys, BASE)
    with pytest.raises(ValueError, match="M7-L-01"):
        cm.m9_report("m7", rows, keys, {v: {} for v in rows}, ALIASES)
    with pytest.raises(ValueError, match="M7-L-01"):
        cm.m9_report("m7", rows, keys, {v: {} for v in rows}, ALIASES, drop=("M6-L-02",))


def test_the_m6_report_also_shows_the_number_questions(cm):
    keys = keys_of(4, 2)
    rows = _levels(cm, keys, BASE)
    text = cm.m9_report("m6", rows, keys, {v: {} for v in rows}, ALIASES)
    assert "L4-m9: exact 4 of 6, list questions exact 2 of 4, number questions exact 2 of 2," in text


def test_the_m9_report_refuses_a_wrong_judge_field_or_an_unknown_drop(cm):
    keys = keys_of(4, 2)
    rows = _levels(cm, keys, BASE)
    rows["L4-m9"]["M6-M-01"]["judge"] = "m7"
    with pytest.raises(ValueError):
        cm.m9_report("m6", rows, keys, {v: {} for v in rows}, ALIASES)
    rows = _levels(cm, keys, BASE)
    with pytest.raises(ValueError):
        cm.m9_report("m7", rows, keys, {v: {} for v in rows}, ALIASES, drop=("NOPE",))


def test_the_m9_command_is_parsed(cm):
    a = cm.parse_args(["m9", "--set", "m7", "--out", "x.txt", "--drop", "M7-L-01"])
    assert (a.what, a.set, a.drop) == ("m9", "m7", ["M7-L-01"])
    with pytest.raises(SystemExit):
        cm.parse_args(["m9", "--out", "x.txt"])                      # m9 needs --set
    with pytest.raises(SystemExit):
        cm.parse_args(["new-set", "--set", "m6", "--out", "x.txt"])  # --set goes only with m9


def test_answers_puts_an_m9_log_through_the_settings_check(cm, monkeypatch, tmp_path):
    """Design check finding 8: a saved L4-m9 answer with other settings is refused, as for every other level."""
    runs = cm.runs
    qs = [{"qid": "M6-L-01"}, {"qid": "M6-L-02"}]
    monkeypatch.setattr(cm.testset, "questions", lambda which, root: qs)
    file = runs.log_path(runs.M9, "m6", tmp_path)
    good = {**runs.settings(runs.M9, "deepseek.v3.2"), "reply": {}, "usd": 0.01}
    file.write_text(json.dumps({**good, "qid": "M6-L-01"}) + "\n" + json.dumps({**good, "qid": "M6-L-02"}) + "\n")
    assert set(cm.answers("m6", runs.M9, "deepseek.v3.2", tmp_path)) == {"M6-L-01", "M6-L-02"}
    file.write_text(json.dumps({**good, "qid": "M6-L-01"}) + "\n" + json.dumps({**good, "qid": "M6-L-02", "judge": "m7"}) + "\n")
    with pytest.raises(ValueError, match="other settings"):
        cm.answers("m6", runs.M9, "deepseek.v3.2", tmp_path)


@pytest.mark.parametrize("which", ["m6", "m7"])
def test_the_m9_command_reads_every_level_of_the_set_and_writes_its_report(cm, monkeypatch, tmp_path, which):
    from procrisk import config
    keys = m7_keys() if which == "m7" else keys_of(4, 2)
    rows = _levels(cm, keys, {**BASE, "M6-M-03": ["F", "TSLA"]})
    asked = []
    monkeypatch.setattr(config, "load_env", lambda: None)
    monkeypatch.setattr(config, "model", lambda name: "deepseek.v3.2")
    monkeypatch.setattr(cm.testset, "questions", lambda w, root: list(keys.values()))
    monkeypatch.setattr(cm, "answers", lambda w, v, model: asked.append((w, v)) or rows[v])
    monkeypatch.setattr(cm, "grades_of", lambda path: {})
    out = tmp_path / "out.txt"
    drop = ["--drop", "M7-L-01"] if which == "m7" else []
    assert cm.main(["m9", "--set", which, "--out", str(out)] + drop) == 0
    assert asked == [(which, v) for v in rows]
    text = out.read_text(encoding="utf-8")
    assert text.startswith(f"scripts/compare_m7_runs.py m9 --set {which}" + (" --drop M7-L-01" if which == "m7" else "") + "\n")
    assert ("Practice rule: passed" in text) == (which == "m6") and ("Said:" in text) == (which == "m7")
