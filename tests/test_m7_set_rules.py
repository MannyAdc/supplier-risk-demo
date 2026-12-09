"""M7 task 4: the rules for the new hidden set, written before the set (specs/006-judge-fix/plan.md).

The measurement rules, the writer's brief and format, the owner's set check with the unit rule, the
M7 set in testset, whether Git can track the approved M7 file after unsealing, and the
sealed-set rule in AGENTS.md. These checks make no model calls.
"""
import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "specs" / "006-judge-fix"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
from procrisk import testset  # noqa: E402


def _check():
    spec = importlib.util.spec_from_file_location("check_m7_set", ROOT / "scripts" / "check_m7_set.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _row(qid, kind, **extra):
    base = {"id": qid, "kind": kind, "expected_path": kind, "question": "A question?", "expected_tickers": [],
            "expected_fiscal_years": [], "needs_meaning": False, "answer_kind": "set", "answer": ["AAPL"],
            "alternatives": [], "options": [], "tolerance_abs": None, "yes_rule": "",
            "evidence": [{"accession": "A", "ticker": "AAPL", "phrase": "a phrase"}], "key_check": "k",
            "needs_review": True}
    if kind == "many_two_years":
        base.update(expected_relation=extra.pop("relation", "both"), not_compared=[])
    return {**base, **extra}


def _good():
    rel = ["both", "older_only", "newer_only", "either"] * 3
    rows = [_row(f"M7-B-{n:02d}", "many_two_years", relation=rel[n - 1]) for n in range(1, 13)]
    rows += [_row(f"M7-M-{n:02d}", "many") for n in range(1, 9)]
    rows += [_row("M7-L-01", "level2", answer_kind="number", answer=9226,
                  question="What was its net income in fiscal 2026, in millions of dollars?"),
             _row("M7-L-02", "level2", answer_kind="number", answer=164000,
                  question="How many employees did it have in fiscal 2026?"),
             _row("M7-L-03", "level2", answer_kind="change", answer={"change": -3674, "from": 10000, "to": 6326},
                  question="By how many millions of dollars did its net income change in fiscal 2025?"),
             _row("M7-L-04", "level2", answer_kind="number", answer=391035000000,
                  question="What were its net sales in fiscal 2025?")]
    return [json.dumps(r) for r in rows]


def _broken(fn):
    rows = [json.loads(x) for x in _good()]
    fn({r["id"]: r for r in rows})
    return _check().check([json.dumps(r) for r in rows])


def test_a_good_set_passes_and_prints_no_question_text():
    lines, passed = _check().check(_good())
    out = "\n".join(lines)
    assert passed and "check: pass" in out
    assert "A question?" not in out and "millions" not in out


def test_a_full_unit_key_under_a_unit_question_fails():
    rows = [json.loads(x) for x in _good()]
    rows[20]["answer"] = 9226000000                  # M7-L-01 says "in millions of dollars"
    lines, passed = _check().check([json.dumps(r) for r in rows])
    assert not passed and "full-unit key under a unit question: 1" in "\n".join(lines)


@pytest.mark.parametrize("breaker, message", [
    (lambda rows: rows.pop(), "ids ok: False"),
    (lambda rows: rows[0].update(expected_relation="all"), "bad relation: 1"),
    (lambda rows: rows[0].update(expected_relation="older_only"), "relation not used exactly 3 times"),
    (lambda rows: rows[20].update(answer_kind="set", answer=["AAPL"]), "level2 question that is not a number: 1"),
    (lambda rows: rows[0].update(needs_meaning=True), "needs_meaning without a yes_rule: 1"),
])
def test_each_broken_rule_fails(breaker, message):
    rows = [json.loads(x) for x in _good()]
    breaker(rows)
    lines, passed = _check().check([json.dumps(r) for r in rows])
    assert not passed and message in "\n".join(lines)


@pytest.mark.parametrize("breaker, message", [
    # PR #166 review finding 4: the unit rule, as the scorer reads it
    (lambda r: r["M7-L-04"].update(question="What were its net sales in fiscal 2025, in million dollars?",
                                   answer=391035), "unit word the scorer does not read: 1"),
    (lambda r: r["M7-L-02"].update(question="How many millions of dollars was it in fiscal 2026?", answer=164),
     "not exactly 2 figure questions with a unit"),
    # finding 5: key shapes the scorer would refuse or score wrong, caught by its own dry run
    (lambda r: r["M7-M-01"].update(alternatives=[1]), "scorer refuses the key: 1"),
    (lambda r: r["M7-L-03"].update(answer={"from": 1, "to": 2}), "scorer refuses the key: 1"),
    (lambda r: r["M7-L-02"].update(answer="164000"), "number key that is not a number: 1"),
    (lambda r: r["M7-L-02"].update(tolerance_abs=0.5, alternatives=[1]), "scorer refuses the key: 1"),
    (lambda r: r["M7-M-02"].update(evidence=[{"accession": "A", "phrase": "p", "pattern": "x", "nocase": True},
                                             {"accession": "B", "phrase": "q", "pattern": "y", "nocase": True}]),
     "set evidence with mixed patterns: 1"),
    (lambda r: r["M7-M-03"].update(answer_kind="number", answer=5), "set question without a set key: 1"),
    (lambda r: r["M7-M-04"].update(answer=["ZZZZ"]), "set key with an unknown ticker: 1"),
])
def test_each_key_shape_the_scorer_cannot_use_fails(breaker, message):
    lines, passed = _broken(breaker)
    assert not passed and message in "\n".join(lines)


def test_the_check_runs_the_scorer_on_a_made_up_right_reply_for_every_key():
    """PR #166 review finding 5: the scorer's own reading of each key, before the seal, counts only."""
    lines, passed = _check().check(_good())
    assert passed and "scorer dry run: 24 of 24 right" in "\n".join(lines)


def test_the_files_the_writer_runs_reveal_no_set_question_and_no_fix():
    """PR #166 review findings 1 and 2: the writer runs these files and calls check_quote, and must
    learn nothing of the M5 or M6 questions or of M7's changes from them."""
    from procrisk import wording_overlap as wo
    texts = [(ROOT / p).read_text(encoding="utf-8") for p in
             ("tests/test_m7_wording_overlap.py", "scripts/check_m7_set.py")]
    for t in texts:
        for s in ("one filing only", "JUDGE_NOTE", "check_quote_m7", "extend_short", "strip_page_headers"):
            assert s not in t, s
    quoted = [q for t in texts for q in wo.QUOTED.findall(t) if len(q.split()) >= 4]
    try:
        sets = [q["question"] for name in ("m5", "m6") for q in testset.load(ROOT, name)]
    except testset.SealError:
        pytest.skip("the M5 and M6 sets are git-ignored and not in this checkout")
    assert [q for q in quoted if any(wo.is_close(q, s) or wo.is_close(s, q) for s in sets)] == []


def test_testset_knows_the_m7_set_and_its_sealed_folder():
    assert testset.SEALS["m7"] == "eval/test_set_m7_seal.json"
    assert testset.SUFFIX["m7"] == "_m7" and testset.FLAG["m7"] == "--m7-set" and "m7" in testset.RENAMED
    assert testset.which(types.SimpleNamespace(m7_set=True)) == "m7"
    assert "eval/sealed_m7" in testset.SEALED_FOLDERS
    with pytest.raises(ValueError, match="sealed"):
        testset.load_question_file(ROOT / "eval" / "sealed_m7" / "questions_m7.jsonl", ROOT)


def test_the_approved_m7_question_file_can_be_tracked():
    seal = json.loads((ROOT / testset.SEALS["m7"]).read_text(encoding="utf-8"))
    assert seal["unsealed"] is True
    relative_path = seal["file"]
    assert (ROOT / relative_path).is_file()
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", "--quiet", "--", relative_path],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1, result.stderr or f"{relative_path} is ignored"


def test_the_measurement_rules_are_fixed_before_the_set():
    text = (SPEC / "measurement-rules.md").read_text(encoding="utf-8")
    for s in ("SC-A", "SC-B", "SC-C", "M7 passes", "LEVEL4_JUDGE=m6", "LEVEL4_JUDGE=m7", "asks again only what is missing",
              "20 many and many_two_years questions", "judge field", "unit rule", "after seeing the questions",
              "scripts/compare_m7_runs.py", "before the unseal", "not changed after the unseal without the owner's yes",
              # PR #166 review findings 5, 6, 7, 9, 10 and 12
              "made-up right replies", "flagged", "--drop", "`--router ai`",
              "src/procrisk/quotecheck.py", "scripts/check_m7_set.py", "scripts/harm_check_m6.py",
              "its `yes_rule` or its pattern", "every M7 run"):
        assert s in text, s
    freeze = text.split("## 7. The freeze")[1].split("\n## ")[0]
    for path in ("scripts/run_level4.py", "src/procrisk/agent/graph4.py", "src/procrisk/agent/wiring4.py",
                 "src/procrisk/agent/nodes.py", "src/procrisk/agent/assemble.py", "src/procrisk/agent/assemble4.py",
                 "src/procrisk/quotecheck.py", "scripts/score_answers.py", "scripts/grade_choices.py",
                 "scripts/compare_m7_runs.py", "scripts/harm_check_m6.py", "src/procrisk/testset.py",
                 "scripts/check_m7_set.py"):
        assert path in freeze, path


def test_the_writer_brief_keeps_the_writer_blind_to_the_fix_and_the_m6_misses():
    text = (SPEC / "writer-brief.md").read_text(encoding="utf-8")
    never = text.split("## What you must never read")[1].split("\n## ")[0]
    for s in ("specs/006-judge-fix/", "eval/sealed_m6/", "eval/results/", "eval/runs/", "data/processed/judge_probe",
              "docs/", "BUILD_LOG.md", "src/procrisk/agent/", "Save no memory", "src/procrisk/quotecheck.py",
              "tests/test_m7_wording_overlap.py", "scripts/check_m7_set.py"):
        assert s in never, s
    may = text.split("## What you may read")[1].split("\n## ")[0]
    assert "quotecheck.py" not in may.split("Call `check_quote`")[0]          # finding 2: call it, do not read it
    for s in ("24 questions", "12", "8", "4", "unit rule", "never prints a question or a key", "three times"):
        assert s in text, s
    # finding 3: the rule for every message comes first, and every subagent prompt carries it
    first = text.split("\n## ")[1]
    assert first.startswith("Every message") and "counts and pass or fail" in first
    assert "the rule for every message" in text


def test_the_freeze_runs_the_leak_check_on_the_judge_note():
    """PR #166 review finding 11: the one new prompt text of M7 is in the prompt-leak check."""
    src = (ROOT / "tests" / "test_answer.py").read_text(encoding="utf-8")
    assert '"graph4.JUDGE_NOTE": graph4.JUDGE_NOTE' in src


def test_the_writer_format_states_the_ids_and_the_unit_rule():
    text = (SPEC / "writer-format.md").read_text(encoding="utf-8")
    for s in ("M7-B-01", "M7-M-08", "M7-L-04", "eval/sealed_m7/questions_m7.jsonl", "in the unit the question names",
              "full units",
              # PR #166 review findings 4 and 14: the exact forms the scorer reads, and one year per figure
              "millions of dollars", "millions of US dollars", "millions of U.S. dollars", "in millions",
              "USD millions", "names one fiscal year"):
        assert s in text, s


def test_agents_md_has_the_m7_sealed_set_rule():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "**While the M7 test set is sealed**" in text
    para = text.split("**While the M7 test set is sealed**")[1].split("\n- **")[0]
    for s in ("eval/sealed_m7/", "eval/test_set_m7_seal.json", "tests/test_m7_wording_overlap.py",
              "M7_OVERLAP_QUESTIONS", "scripts/check_m7_set.py", "specs/006-judge-fix/writer-brief.md",
              "owner's own yes", "eight blocks", "as in D28"):          # finding 13
        assert s in para, s


def test_the_freeze_chain_records_task_4():
    from freeze_records import m7_changes, m7_problems
    for path in ("src/procrisk/testset.py", "src/procrisk/wording_overlap.py", "tests/test_answer.py"):
        assert any(s["task"] == "4" for s in m7_changes().get(path, [])), path
    assert m7_problems() == []
