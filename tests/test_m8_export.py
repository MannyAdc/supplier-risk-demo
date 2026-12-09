"""The one export from the database that the offline tuning needs (M8 step 2). No database here: made-up rows."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import searchlab as lab  # noqa: E402


@pytest.fixture(scope="module")
def ex():
    spec = importlib.util.spec_from_file_location("m8_export", ROOT / "scripts" / "m8_export.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def q(qid, tickers, qtype="A", **extra):
    return {"qid": qid, "qtype": qtype, "question": "Q?", "tickers": tickers, "evidence": [{"accession": "x", "phrase": "y"}], **extra}


def test_only_one_company_questions_of_the_tuning_companies_are_used(ex):
    draft = [q("D1", ["AAPL"]), q("D2", ["AMD"]), q("D3", ["AAPL", "F"], "D"), q("D4", ["BA"], "R", evidence=[])]
    m5 = [q("N1", ["BA"], "level2"), q("N2", ["COST"], "level2"), q("N3", ["BA"], "two_years")]
    new = [{"id": "M8-T-01", "question": "Q?", "ticker": "BA", "fiscal_year": 2026, "answer_kind": "terms", "answer": ["x"],
            "alternatives": [], "key_check": "k", "needs": [[{"accession": "x", "phrase": "y"}]]}]
    got = ex.select({"draft": draft, "m5": m5, "m8": new}, tune=["AAPL", "BA", "F"])
    assert [x["qid"] for x in got] == ["D1", "N1", "M8-T-01"]
    assert got[-1]["tickers"] == ["BA"] and "needs" in got[-1] and got[0]["source"] == "draft"


def test_vectors_are_written_as_the_lab_reads_them(ex, tmp_path):
    chunks = [{"chunk_id": i, "accession": "A", "ticker": "AAPL", "fiscal_year": 2026, "item": "7", "text": f"text {i}"} for i in "ab"]
    (tmp_path / "chunks.jsonl").write_text("".join(json.dumps(c) + "\n" for c in chunks), encoding="utf-8")
    ex.write_vectors([("a", "[1,0]"), ("b", "[0,0.5]")], tmp_path)
    corpus = lab.Corpus.read(tmp_path)
    assert list(corpus.vectors["b"]) == [0.0, 0.5] and len(corpus.by_id) == 2


def test_an_empty_export_is_refused(ex, tmp_path):
    with pytest.raises(ValueError):
        ex.write_vectors([], tmp_path)


def test_a_missing_question_vector_stops_with_the_count(ex):
    with pytest.raises(SystemExit) as e:
        ex.question_vectors([q("D1", ["AAPL"])], {}, 1024)
    assert "1 question vector" in str(e.value)
