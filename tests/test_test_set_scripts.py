"""The --test-set flag in eval_retrieval.py, score_answers.py and compare_runs.py (M2, D29).

Each script picks its questions through testset.questions(test_set, root). The flag takes no
path. These tests use the development file or fakes. None opens the real test file.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import testset  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fake_questions(seen):
    def questions(test_set, root):
        seen.append((test_set, root))
        return [{"qid": "T-1" if test_set else "A-1", "qtype": "A", "question": "q?"}]
    return questions


# --- the shared helper --------------------------------------------------------------------

def test_questions_gives_the_development_set_without_the_flag():
    assert len(testset.questions(False, ROOT)) == 148


def test_questions_goes_through_the_seal_check_with_the_flag(tmp_path):
    data = (json.dumps({"qid": "T-1", "qtype": "A", "question": "q?"}) + "\n").encode("utf-8")
    (tmp_path / "eval" / "sealed").mkdir(parents=True)
    (tmp_path / "eval" / "sealed" / "questions_test.jsonl").write_bytes(data)
    (tmp_path / "eval" / "test_set_seal.json").write_text(json.dumps({
        "file": "eval/sealed/questions_test.jsonl", "sha256": hashlib.sha256(data).hexdigest(),
        "total": 1, "unsealed": True}), encoding="utf-8")
    assert [q["qid"] for q in testset.questions(True, tmp_path)] == ["T-1"]


# --- score_answers.py ---------------------------------------------------------------------

def test_score_answers_takes_a_log_and_an_optional_test_set_flag():
    script = load("score_answers")
    assert script.parse_args(["run.jsonl"]).test_set is False
    args = script.parse_args(["run.jsonl", "--test-set"])
    assert args.log == "run.jsonl" and args.test_set is True


def test_score_answers_keys_come_from_the_chosen_set(monkeypatch):
    script = load("score_answers")
    seen = []
    monkeypatch.setattr(script.testset, "questions", fake_questions(seen))
    assert list(script.load_keys(True)) == ["T-1"] and seen == [(True, script.ROOT)]


# --- compare_runs.py ----------------------------------------------------------------------

def test_compare_runs_takes_two_logs_and_an_optional_test_set_flag():
    script = load("compare_runs")
    args = script.parse_args(["l3.jsonl", "l2.jsonl", "--test-set"])
    assert (args.level3_log, args.level2_log, args.test_set) == ("l3.jsonl", "l2.jsonl", True)
    assert script.parse_args(["l3.jsonl", "l2.jsonl"]).test_set is False


def test_compare_runs_keys_come_from_the_chosen_set(monkeypatch):
    script = load("compare_runs")
    seen = []
    monkeypatch.setattr(script.testset, "questions", fake_questions(seen))
    assert list(script.load_keys(False)) == ["A-1"] and seen == [(False, script.ROOT)]


# --- the log-name guard (PR #31 review, finding 1) ------------------------------------------

def test_log_mismatch_flags_a_test_log_without_the_flag_and_the_other_way_round():
    assert testset.log_mismatch("eval/runs/x_level3_m_test.jsonl", True) is None
    assert testset.log_mismatch("eval/runs/x_level3_m.jsonl", False) is None
    assert "--test-set" in testset.log_mismatch("eval/runs/x_level3_m_test.jsonl", False)
    assert "_test.jsonl" in testset.log_mismatch("eval/runs/x_level3_m.jsonl", True)


def write_log(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return str(path)


KEY = {"qid": "A-1", "qtype": "A", "answer_kind": "number", "answer": 100.0, "alternatives": [], "tickers": ["AAPL"]}
ROW = {"qid": "A-1", "qtype": "A", "model": "deepseek.v3.2", "path": "level2", "reply": {"value": 100},
       "quotes": [], "input_tokens": 1000, "output_tokens": 10, "calls": 1, "steps": []}


def test_score_answers_refuses_a_test_log_without_the_flag(monkeypatch, tmp_path, capsys):
    script = load("score_answers")
    log = write_log(tmp_path / "x_level2_m_test.jsonl", [ROW])
    monkeypatch.setattr(sys, "argv", ["score_answers.py", log])
    assert script.main() == 2 and "--test-set" in capsys.readouterr().err


def test_score_answers_main_scores_against_the_chosen_keys(monkeypatch, tmp_path, capsys):
    script = load("score_answers")
    log = write_log(tmp_path / "x_level2_m_test.jsonl", [ROW])
    seen = []
    monkeypatch.setattr(script.testset, "questions", lambda test_set, root: seen.append(test_set) or [KEY])
    monkeypatch.setattr(sys, "argv", ["score_answers.py", log, "--test-set"])
    assert script.main() == 0 and seen == [True]
    assert "A        1     1.00" in capsys.readouterr().out


def test_compare_runs_refuses_logs_from_different_sets(monkeypatch, tmp_path, capsys):
    script = load("compare_runs")
    l3 = write_log(tmp_path / "x_level3_m_test.jsonl", [ROW])
    l2 = write_log(tmp_path / "x_level2_m.jsonl", [ROW])
    monkeypatch.setattr(sys, "argv", ["compare_runs.py", l3, l2, "--test-set"])
    assert script.main() == 2 and "_test.jsonl" in capsys.readouterr().err


def test_compare_runs_main_reports_on_the_chosen_keys(monkeypatch, tmp_path, capsys):
    script = load("compare_runs")
    l3 = write_log(tmp_path / "x_level3_m_test.jsonl", [ROW])
    l2 = write_log(tmp_path / "x_level2_m_test.jsonl", [ROW])
    seen = []
    monkeypatch.setattr(script.testset, "questions", lambda test_set, root: seen.append(test_set) or [KEY])
    monkeypatch.setattr(sys, "argv", ["compare_runs.py", l3, l2, "--test-set"])
    assert script.main() == 0 and seen == [True]
    assert "Correct per type (Level 3): A 1 of 1" in capsys.readouterr().out


# --- SC-001 picks questions by their fields (PR #31 review, finding 2) ------------------------

def test_sc001_finds_two_year_questions_whatever_their_ids():
    script = load("compare_runs")
    options = ["both", "only fiscal 2025", "only fiscal 2024", "neither"]
    keys = {"T-07": {"qid": "T-07", "qtype": "R", "answer_kind": "choice", "answer": "both",
                     "fiscal_years": [2024, 2025], "options": options},
            "T-08": {"qid": "T-08", "qtype": "R", "answer_kind": "choice", "answer": "only fiscal 2025",
                     "fiscal_years": [2024, 2025], "options": options},
            "T-09": {"qid": "T-09", "qtype": "R", "answer_kind": "number", "answer": 60.0, "alternatives": []}}
    log = [{"qid": "T-07", "qtype": "R", "reply": {"answer": "both"}},
           {"qid": "T-08", "qtype": "R", "reply": {"answer": "neither"}},
           {"qid": "T-09", "qtype": "R", "reply": {"value": 60}}]
    assert script.sc001(log, keys) == {"both": (1, 1), "only_newer": (0, 1)}


# --- eval_retrieval.py --------------------------------------------------------------------

def test_eval_retrieval_takes_an_optional_tag_and_test_set_flag():
    script = load("eval_retrieval")
    args = script.parse_args([])
    assert args.tag is None and args.test_set is False
    args = script.parse_args(["rerun", "--test-set"])
    assert args.tag == "rerun" and args.test_set is True


def test_eval_retrieval_names_test_set_results_apart():
    script = load("eval_retrieval")
    assert script.results_name("2026-11-25", None, False) == "retrieval_2026-11-25.json"
    assert script.results_name("2026-11-25", "rerun", False) == "retrieval_2026-11-25_rerun.json"
    assert script.results_name("2026-11-25", None, True) == "retrieval_2026-11-25_test.json"
