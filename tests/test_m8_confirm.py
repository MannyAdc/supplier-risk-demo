"""Step 1 of the confirmation (specs/007-search-tuning/confirm.md): companies and questions the tuning never used.
Made-up data, no database and no AWS call."""
import importlib.util
import json
import sys
from array import array
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import searchlab as lab  # noqa: E402


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_versions_can_be_made_for_the_6_companies_only():
    v = _load("m8_variants")
    six = ["AMD", "CAT", "COST", "GOOGL", "INTC", "XOM"]
    assert [t for t in six + ["AAPL", "F"] if v.wanted(t, "confirm")] == six
    assert [t for t in six + ["AAPL", "F"] if v.wanted(t, "tune")] == ["AAPL", "F"]


def q(qid, tickers, qtype="A", phrase="Alpha earned 5 dollars in the year.", source_set="draft"):
    return {"qid": qid, "qtype": qtype, "question": f"{qid}?", "tickers": tickers,
            "evidence": [{"accession": "x", "phrase": phrase}]}


def test_group_a_and_group_d_take_only_unused_questions():
    c = _load("m8_confirm")
    sets = {"draft": [q("D1", ["AMD"]), q("D2", ["AAPL"])], "test": [q("T1", ["AMD"]), q("T2", ["BA"]), q("T3", ["AAPL", "F"])],
            "m5": [q("N1", ["XOM"], "level2"), q("N2", ["XOM"], "two_years")], "m6": []}
    a, d = c.groups(sets)
    assert [x["qid"] for x in a] == ["D1", "T1", "N1"]          # the 6 companies, all sets but many-company questions
    assert [x["qid"] for x in d] == ["T2"]                      # the M2 test questions about tuning companies


def test_questions_that_share_their_answer_passage_count_once():
    c = _load("m8_confirm")
    qs = [q("Q1", ["AMD"]), q("Q2", ["AMD"]), q("Q3", ["AMD"], phrase="Beta paid 7 dollars in the year.")]
    assert [x["qid"] for x in c.one_per_key(qs)] == ["Q1", "Q3"]


def test_two_folders_of_the_same_version_make_one_corpus(tmp_path):
    for name, i in (("a", "x1"), ("b", "x2")):
        f = tmp_path / name
        f.mkdir()
        (f / "chunks.jsonl").write_text(json.dumps({"chunk_id": i, "accession": name, "ticker": "AMD", "fiscal_year": 2026,
                                                    "item": "7", "text": "t"}) + "\n", encoding="utf-8")
        (f / "vector_ids.json").write_text(json.dumps([i]), encoding="utf-8")
        with open(f / "vectors.f32", "wb") as out:
            array("f", [1.0]).tofile(out)
    corpus = lab.Corpus.read(tmp_path / "a", tmp_path / "b")
    assert set(corpus.by_id) == {"x1", "x2"} and len(corpus.vectors) == 2


@pytest.mark.parametrize("aw,al,dw,dl,opens", [(4, 1, 1, 1, True), (1, 2, 5, 0, False), (2, 0, 0, 0, False), (3, 0, 0, 0, True)])
def test_the_gate_for_the_hidden_questions(aw, al, dw, dl, opens):
    c = _load("m8_confirm")
    r = lambda w, l: {"wins": w, "losses": l}  # noqa: E731
    assert c.gate(r(aw, al), r(dw, dl)) is opens
