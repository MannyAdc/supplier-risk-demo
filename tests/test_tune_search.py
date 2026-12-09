"""The tuning runner (M8 step 2): it runs named settings on the tuning questions and prints one fair table."""
import importlib.util
import json
import sys
from array import array
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture(scope="module")
def ts():
    spec = importlib.util.spec_from_file_location("tune_search", ROOT / "scripts" / "tune_search.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture
def folder(tmp_path):
    """Two chunks: the question's fact is in the one that only the words find."""
    chunks = [{"chunk_id": "a", "accession": "A26", "ticker": "AAPL", "fiscal_year": 2026, "item": "7", "text": "Sales grew again in Europe."},
              {"chunk_id": "b", "accession": "A26", "ticker": "AAPL", "fiscal_year": 2026, "item": "7", "text": "The lawsuit ended now."}]
    for n, c in enumerate(chunks):
        c.update(char_start=100 * n, char_end=100 * n + len(c["text"]))
    (tmp_path / "chunks.jsonl").write_text("".join(json.dumps(c) + "\n" for c in chunks), encoding="utf-8")
    (tmp_path / "vector_ids.json").write_text(json.dumps(["a", "b"]), encoding="utf-8")
    with open(tmp_path / "vectors.f32", "wb") as f:
        array("f", [1.0, 0.0, 0.0, 1.0]).tofile(f)
    q = {"qid": "Q1", "qtype": "A", "question": "How did the Apple lawsuit end in fiscal 2026?", "tickers": ["AAPL"], "source": "m5",
         "evidence": [{"accession": "A26", "ticker": "AAPL", "phrase": "The lawsuit ended"}]}
    for name, data in (("questions", [q]), ("question_vectors", {"Q1": [1.0, 0.0]}), ("old_search", {"Q1": ["a"]})):
        (tmp_path / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    return tmp_path


def test_the_table_shows_each_setting_against_todays_search(ts, folder):
    text = ts.report(folder, {"words only": ts.lab.Setting(weights=(0.0, 1.0)), "vectors only": ts.lab.Setting(weights=(1.0, 0.0))},
                     today=folder)
    lines = text.splitlines()
    words_only = next(l for l in lines if l.startswith("words only"))
    vectors = next(l for l in lines if l.startswith("vectors only"))
    assert "0 -> 1 of 1" in words_only and "wins 1, losses 0" in words_only
    assert "0 -> 0 of 1" in vectors and "keep old" in vectors
    assert "Q1" not in text                                        # no question text or ID list in the table


def test_another_version_is_compared_with_todays_search(ts, folder, tmp_path):
    """The old search's pieces belong to today's version, the new setting's pieces to the other one."""
    other = tmp_path / "small"
    other.mkdir()
    small = {"chunk_id": "b1", "accession": "A26", "ticker": "AAPL", "fiscal_year": 2026, "item": "7", "text": "The lawsuit ended now.", "parent": "b"}
    (other / "chunks.jsonl").write_text(json.dumps(small) + "\n", encoding="utf-8")
    (other / "vector_ids.json").write_text(json.dumps(["b1"]), encoding="utf-8")
    with open(other / "vectors.f32", "wb") as f:
        array("f", [1.0, 0.0]).tofile(f)
    for name in ("questions", "question_vectors", "old_search"):
        (other / f"{name}.json").write_bytes((folder / f"{name}.json").read_bytes())
    one = {"small": ts.lab.Setting()}
    text = ts.report(other, one, today=folder)
    assert "small: 0 -> 1 of 1" in text
    assert "small, with the text around it: 0 -> 1 of 1" in text


def test_a_mix_of_versions_is_compared_with_todays_search(ts, folder):
    text = ts.mixes(folder.parent, [folder.name], today=folder)
    assert text.startswith("1 tuning questions, versions ") and "vector weight 2, 200 candidates" in text
    assert "of 1, wins" in text


def test_the_named_settings_cover_the_free_ones_of_the_plan(ts):
    names = " ".join(ts.SETTINGS)
    for s in ("BM25", "any year", "weight", "candidates"):
        assert s in names, s
