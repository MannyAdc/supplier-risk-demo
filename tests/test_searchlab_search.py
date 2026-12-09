"""A whole offline search with changeable settings (M8 step 2). Made-up chunks and vectors, no database."""
import json
import sys
from array import array
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import searchlab as lab  # noqa: E402

ALIASES = {"AAA": ["Alpha"], "BBB": ["Beta"]}


def chunk(i, ticker, year, text):
    return {"chunk_id": i, "accession": f"{ticker}{year}", "ticker": ticker, "fiscal_year": year, "item": "7", "text": text}


CHUNKS = [chunk("a1", "AAA", 2025, "The dividend rose."), chunk("a2", "AAA", 2026, "The dividend fell."),
          chunk("a3", "AAA", 2026, "Stores opened in Spain."), chunk("b1", "BBB", 2026, "The dividend of Beta rose.")]
VECTORS = {"a1": [1.0, 0.0], "a2": [0.9, 0.1], "a3": [0.0, 1.0], "b1": [1.0, 0.0]}


def corpus():
    return lab.Corpus(CHUNKS, VECTORS)


def ids(question, **setting):
    return corpus().search(question, [1.0, 0.0], ALIASES, lab.Setting(**setting))


def test_the_company_and_the_fiscal_year_filter_the_chunks():
    assert set(ids("What about the dividend of Alpha in fiscal 2026?")) == {"a2", "a3"}


def test_a_year_without_the_word_fiscal_filters_only_with_the_new_setting():
    q = "What about the dividend of Alpha in 2026?"
    assert "a1" in ids(q)                                         # as today: no year filter
    assert set(ids(q, years="any")) == {"a2", "a3"}


def test_the_weights_and_the_keyword_search_can_change_the_order():
    q = "What about Spain at Alpha in fiscal 2026?"
    assert ids(q, weights=(1.0, 0.0))[0] == "a2"                  # the vector list alone
    assert ids(q, weights=(1.0, 5.0))[0] == "a3"                  # the word Spain counts more


def test_unknown_settings_are_refused():
    with pytest.raises(ValueError):
        lab.Setting(years="all")


def test_the_corpus_is_read_from_files(tmp_path):
    (tmp_path / "chunks.jsonl").write_text("".join(json.dumps(c) + "\n" for c in CHUNKS), encoding="utf-8")
    (tmp_path / "vector_ids.json").write_text(json.dumps(list(VECTORS)), encoding="utf-8")
    with open(tmp_path / "vectors.f32", "wb") as f:
        array("f", [x for v in VECTORS.values() for x in v]).tofile(f)
    c = lab.Corpus.read(tmp_path)
    assert c.search("What about the dividend of Alpha in fiscal 2026?", [1.0, 0.0], ALIASES, lab.Setting())[0] == "a2"


def test_a_chunk_without_a_vector_is_refused():
    with pytest.raises(ValueError):
        lab.Corpus(CHUNKS, {"a1": [1.0, 0.0]})


def test_run_measures_both_searches_with_the_same_text():
    """The new search gets no more text than the old search sent for the same question."""
    q = {"qid": "Q1", "question": "What about the dividend of Alpha in fiscal 2026?", "qtype": "A",
         "evidence": [{"accession": "AAA2026", "ticker": "AAA", "phrase": "Stores opened in Spain"}]}
    near = lab.Setting(weights=(1.0, 0.0))                        # the vector list alone: a3 ranks first
    old = {"Q1": ["a2"]}                                          # the old search sent one chunk of 18 characters
    result = lab.run([q], {"Q1": [0.0, 1.0]}, old, corpus(), ALIASES, near)
    assert result["old"] == {"Q1": False} and result["new"] == {"Q1": False}   # a3 has 23 characters: too long
    old = {"Q1": ["a2", "a1"]}
    result = lab.run([q], {"Q1": [0.0, 1.0]}, old, corpus(), ALIASES, near)
    assert result["new"] == {"Q1": True}                          # 36 characters: a3 fits
