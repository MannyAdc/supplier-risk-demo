"""scripts/compare_runs.py: a Level 3 log next to a Level 2 log (results file for T018, PR #28 review)."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("compare_runs", ROOT / "scripts" / "compare_runs.py")
cr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cr)

PRICE = {"input_per_million": 1.0, "output_per_million": 2.0}
KEYS = {
    "B-1": {"qid": "B-1", "qtype": "B", "answer_kind": "number", "answer": 100.0, "alternatives": []},
    "R-mention-X": {"qid": "R-mention-X", "qtype": "R", "answer_kind": "choice", "answer": "both",
                    "fiscal_years": [2024, 2025], "options": ["both", "only fiscal 2025", "only fiscal 2024", "neither"]},
    "R-mention-Y": {"qid": "R-mention-Y", "qtype": "R", "answer_kind": "choice", "answer": "only fiscal 2025",
                    "fiscal_years": [2024, 2025], "options": ["both", "only fiscal 2025", "only fiscal 2024", "neither"]},
}
L2 = [{"qid": "B-1", "qtype": "B", "reply": {"value": 100}, "input_tokens": 1000, "output_tokens": 10},
      {"qid": "R-mention-X", "qtype": "R", "reply": {"answer": "neither"}, "input_tokens": 2000, "output_tokens": 20},
      {"qid": "R-mention-Y", "qtype": "R", "reply": {"answer": "only fiscal 2025"}, "input_tokens": 500, "output_tokens": 5}]
L3 = [{"qid": "B-1", "qtype": "B", "path": "level2", "reply": {"value": 100}, "calls": 1, "cost_usd": 0.001,
       "input_tokens": 1000, "output_tokens": 10, "steps": []},
      {"qid": "R-mention-X", "qtype": "R", "path": "two_years", "reply": {"answer": "both"}, "calls": 3,
       "cost_usd": 0.004, "input_tokens": 3000, "output_tokens": 30,
       "steps": [{"kind": "judge", "outputs": {"model_chunk_id": "a:1 | X | fiscal year 2025 | Item 1A"}},
                 {"kind": "judge", "outputs": {"reason": "quote not found in the filing"}}]},
      {"qid": "R-mention-Y", "qtype": "R", "path": "two_years", "reply": {"answer": "only fiscal 2024"}, "calls": 2,
       "cost_usd": 0.002, "input_tokens": 2000, "output_tokens": 20, "steps": []}]


def test_correct_per_type():
    assert cr.correct_by_type(L3, KEYS) == {"B": (1, 1), "R": (1, 2)}


def test_questions_that_changed_against_the_base():
    assert cr.changed(L2, L3, KEYS) == [("R-mention-X", False, True), ("R-mention-Y", True, False)]


def test_sc001_counts_both_and_only_newer_questions():
    assert cr.sc001(L3, KEYS) == {"both": (1, 1), "only_newer": (0, 1)}


def test_cost_per_type_from_tokens_for_any_log():
    # Level 2 logs have no cost field, so cost always comes from the tokens and the price.
    assert cr.cost_by_type(L2, PRICE) == {"B": pytest.approx(0.00102), "R": pytest.approx(0.00255)}
    assert cr.cost_by_type(L3, PRICE) == {"B": pytest.approx(0.00102), "R": pytest.approx(0.0051)}


def test_paths_calls_and_judge_steps():
    assert cr.paths(L3) == {"level2": 1, "two_years": 2}
    assert cr.calls_by_type(L3) == {"B": 1, "R": 5}
    assert cr.judge_counts(L3) == {"cleaned": 1, "rejected": 1}


def test_report_lists_every_part(tmp_path):
    for name, rows in (("l2.jsonl", L2), ("l3.jsonl", L3)):
        (tmp_path / name).write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    text = cr.report(tmp_path / "l3.jsonl", tmp_path / "l2.jsonl", KEYS, PRICE)
    for part in ("Paths:", "Correct per type", "SC-001", "changed", "cleaned", "Cost per type", "Total"):
        assert part in text
