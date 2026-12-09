"""The agent swarm test (specs/007-search-tuning/swarm.md). Made-up reports, no database and no AWS call."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))


def _load(name="m8_swarm"):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_draw_keeps_the_kinds_in_proportion_and_never_changes():
    s = _load()
    questions = [{"qid": f"{k}-{i}", "answer_kind": k} for k in s.SHARES for i in range(60)]
    got = s.draw(questions)
    assert len(got) == 20 and {k: sum(q["answer_kind"] == k for q in got) for k in s.SHARES} == s.SHARES
    assert [q["qid"] for q in s.draw(list(reversed(questions)))] == [q["qid"] for q in got]


def test_a_table_is_never_cut_and_keeps_the_line_above_it():
    s = _load()
    lines = ["word " * 9] * 4 + ["Revenue by year (in millions)", "2025 | 2024", "Sales | 5 | 4", "Costs | 3 | 2"] + ["tail " * 9] * 4
    parts = s.parts("\n".join(lines), [(0, "8")], size=230)
    assert len(parts) > 1
    (table,) = [p for p in parts if "Sales | 5" in p]
    assert all(x in table for x in ("Revenue by year", "2025 | 2024", "Costs | 3"))


def test_every_item_has_its_marker_and_a_part_starts_with_one():
    s = _load()
    text = "\n".join(["first " * 10] * 3 + ["second " * 10] * 3)
    start = text.index("second")
    parts = s.parts(text, [(0, "1"), (start, "1A")], size=130)
    assert all(p.startswith("[Item ") for p in parts)
    assert any("[Item 1A]" in p for p in parts) and "".join(p for p in parts).count("first first") >= 3


def test_nothing_found_still_gives_one_entry_for_each_report():
    """An empty list would become "answer from your own knowledge"."""
    s = _load()
    reports = [{"accession": "a", "ticker": "AAPL", "fiscal_year": 2025}, {"accession": "b", "ticker": "AAPL", "fiscal_year": 2024}]
    rows = s.note_rows(reports, {"a": ["NONE", "none."], "b": ["[Item 1A]\nSales fell.", "NONE"]})
    assert [r["accession_id"] for r in rows] == ["a", "b"]
    assert "Nothing" in rows[0]["text"] and rows[1]["text"].startswith("[Item 1A]")
    assert all(k in rows[0] for k in ("chunk_id", "ticker", "fiscal_year", "item", "text"))


@pytest.mark.parametrize("note,nothing", [("NONE", True), ("[Item 15]\nNONE", True), ("[Item 8]", True), ("", True),
                                          ("[Item 1A]\nNone of our suppliers failed.", False), ("[Item 8]\nSales | 5", False)])
def test_a_marker_without_text_is_no_note(note, nothing):
    """Seen in the trial of 4 Dec 2026."""
    assert _load().is_none(note) is nothing


def test_a_note_that_was_cut_off_is_kept_and_reported():
    """It stopped the run of 4 Dec 2026 after 12 questions. The owner said to continue."""
    s = _load()
    rows = [{"prompt": "part/1", "qid": "q|a|0", "stop": "end_turn"}, {"prompt": "part/1", "qid": "p|a|0", "stop": "max_tokens"},
            {"prompt": "new/1", "qid": "x", "stop": "max_tokens"}, {"prompt": "part/1", "qid": "failed|a|0"}]
    assert s.cut_off(rows) == ["p"]


def test_the_limit_is_the_approved_one_and_a_paid_run_needs_the_flag():
    s = _load()
    assert s.CAP == 3.00
    assert s.parse_args([]).confirm_cost is False


def test_the_cost_of_a_question_adds_every_call_of_the_swarm():
    s = _load()
    rows = [{"prompt": "part/1", "qid": "q|a|0", "usd": 0.01}, {"prompt": "part/1", "qid": "q|a|1", "usd": 0.02},
            {"prompt": "lead/1", "qid": "q", "usd": 0.005}, {"prompt": "part/trial", "qid": "q|a|0", "usd": 9.0}]
    assert s.cost(rows, "swarm", ["q"]) == pytest.approx(0.035)


def test_the_design_names_every_version():
    s = _load()
    design = (ROOT / "specs" / "007-search-tuning" / "swarm.md").read_text(encoding="utf-8")
    assert all(f"| `{v}` |" in design for v in (*s.SEARCHES, "swarm"))
    json.dumps(s.SHARES)
