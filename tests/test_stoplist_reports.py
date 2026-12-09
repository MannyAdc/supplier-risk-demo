"""The test of the standard list in the other searches (specs/007-search-tuning/stoplist_reports.md). No database, no model call."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

_spec = importlib.util.spec_from_file_location("stoplist_reports", ROOT / "scripts" / "stoplist_reports.py")
sr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sr)

ALIASES = {"AAPL": ["Apple"], "MSFT": ["Microsoft"]}


def q(qid, question, qtype="many", evidence=None, **kw):
    return {"qid": qid, "question": question, "qtype": qtype,
            "evidence": [{"accession": "A1", "phrase": "p", "pattern": r"\btariffs?\b", "nocase": True}] if evidence is None else evidence, **kw}


def test_the_evidence_rule_follows_the_key_format():
    pattern = {"accession": "A1", "phrase": "p", "pattern": r"\bRed Sea\b", "nocase": True, "item": "7"}
    assert sr.evidence_rule(q("a", "x?"), pattern)["pattern"] == r"\bRed Sea\b"
    plain = {"accession": "A1", "phrase": "the exact sentence", "item": "7"}
    by_mention = sr.evidence_rule(q("b", "x?", mention_pattern=r"\bRed Sea\b", needs_meaning=False), plain)
    assert by_mention == {"accession": "A1", "pattern": r"\bRed Sea\b", "nocase": True}
    by_phrase = sr.evidence_rule(q("c", "x?", mention_pattern=r"\bRed Sea\b", needs_meaning=True), plain)
    assert by_phrase == {"accession": "A1", "phrase": "the exact sentence"}
    assert "item" not in sr.evidence_rule(q("d", "x?"), pattern)


def test_a_report_is_found_in_any_item_but_only_in_its_own_report():
    e = {"accession": "A1", "pattern": r"\btariffs?\b", "nocase": True}
    assert sr.key_found(e, [{"chunk_id": "c", "accession": "A1", "item": "1A", "text": "New Tariffs apply."}])
    assert not sr.key_found(e, [{"chunk_id": "c", "accession": "B2", "item": "1A", "text": "New tariffs apply."}])
    assert not sr.key_found(e, [{"chunk_id": "c", "accession": "A1", "item": "1A", "text": "Nothing here."}])


def test_the_questions_leave_out_only_neither_and_no_key():
    rows = [
        q("many", "Which companies mention tariffs?"),
        q("one", "Did Apple mention tariffs?", qtype="level2"),
        q("several", "Did Apple or Microsoft mention tariffs?", qtype="level2"),
        q("neither", "Did Apple mention tariffs in both years?", qtype="two_years", answer="neither"),
        q("nokey", "Which companies mention tariffs?", evidence=[]),
    ]
    assert [r["qid"] for r in sr.select(rows, ALIASES)] == ["many", "one", "several"]


def test_level_2_one_company_questions_are_left_out_of_c_only():
    rows = [q("one", "Did Apple mention tariffs?", qtype="level2"), q("many", "Which companies mention tariffs?")]
    assert [r["qid"] for r in rows if sr.in_c(r, ALIASES)] == ["many"]


def test_each_report_counts_once_per_question():
    e1 = {"accession": "A1", "phrase": "p1"}
    e2 = {"accession": "A1", "phrase": "p2"}
    e3 = {"accession": "B2", "phrase": "p3"}
    pairs = sr.pairs([q("x", "Which?", evidence=[e1, e2, e3])])
    assert [(p["qid"], p["accession"]) for p in pairs] == [("x", "A1"), ("x", "B2")]
    assert len(pairs[0]["rules"]) == 2


def test_the_second_search_is_level_3s_own():
    calls = []

    def keyword_search(query, accession):
        calls.append(query)
        return [{"chunk_id": "seen", "accession": accession, "item": "1A", "text": "old"},
                {"chunk_id": "new", "accession": accession, "item": "1A", "text": "tariffs here"}]
    new = sr.second_search(["q1", "q2"], "A1", ("seen",), keyword_search)
    assert calls == ["q1"] and [c["chunk_id"] for c in new] == ["new"]


@pytest.mark.parametrize("results, choice", [
    ({"A": (0, 0), "B": (0, 1), "C": (1, 2)}, "standard"),
    ({"A": (0, 5), "B": (0, 0), "C": (0, 0)}, "standard"),    # 5 losses, p = 0.0625: no clear harm
    ({"A": (0, 6), "B": (0, 0), "C": (0, 0)}, "old"),         # 6 losses, p = 0.031: clear harm
    ({"A": (0, 0), "B": (1, 8), "C": (0, 0)}, "old"),
    ({"A": (0, 0), "B": (0, 0), "C": (10, 22)}, "standard"),  # p = 0.050, not below
])
def test_the_standard_list_fails_only_on_clear_harm_in_any_search(results, choice):
    assert sr.decide_all({k: {"wins": w, "losses": l} for k, (w, l) in results.items()}) == choice


def test_a_table_row_counts_only_with_its_year():
    rule = {"accession": "A1", "phrase": "Total revenue | 1,234"}
    row = {"chunk_id": "c", "accession": "A1", "item": "8", "fiscal_year": 2025}
    assert sr.key_found(rule, [{**row, "text": "Fiscal 2025 | Total revenue | 1,234"}])
    assert not sr.key_found(rule, [{**row, "text": "Total revenue | 1,234"}])


def test_a_search_with_under_6_changed_pairs_is_too_few_to_judge():
    keys = [("q", f"A{i}") for i in range(4)]
    old = {k: True for k in keys}
    std = dict(old)
    std[keys[0]] = False
    found = {name: {s: (std if name == "standard" else old) for s in sr.SEARCHES} for name in sr.st.LISTS}
    lines = sr.report([{"qid": "q", "question": "Which companies mention tariffs?"}], found, ALIASES)
    assert any(l.startswith("A,") and "too few changes to judge" in l for l in lines)


def _no_real_run(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("the real test would run")
    for name in ("question_set", "run"):
        monkeypatch.setattr(sr, name, boom)
    monkeypatch.setattr(sr.config, "load_env", boom)


def test_the_test_runs_once(tmp_path, monkeypatch, capsys):
    _no_real_run(monkeypatch)
    monkeypatch.setattr(sr, "RESULT", tmp_path / "stoplist_reports_2026-12-06" / "result.txt")
    sr.RESULT.parent.mkdir()
    (sr.RESULT.parent / "result.txt").write_text("done\n", encoding="utf-8")
    assert sr.main([]) == 2
    assert "runs once" in capsys.readouterr().err


def test_the_result_has_one_fixed_place():
    assert sr.RESULT == ROOT / "eval" / "results" / "stoplist_reports_2026-12-06" / "result.txt"
