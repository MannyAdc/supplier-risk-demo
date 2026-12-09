"""A search over several ways to cut the same reports at once (M8, the owner's "test number 2 too", 3 Dec 2026):
the best pieces of any size, and never the same text twice. Made-up pieces, no database."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import searchlab as lab  # noqa: E402

ALIASES = {"AAA": ["Alpha"]}


def piece(i, start, end, text, accession="A26"):
    return {"chunk_id": i, "accession": accession, "ticker": "AAA", "fiscal_year": 2026, "item": "7",
            "char_start": start, "char_end": end, "text": text}


BIG = [piece("big1", 0, 100, "Stores opened. The dividend fell. " + "x" * 60), piece("big2", 100, 200, "Nothing here. " + "y" * 80)]
SMALL = [piece("small1", 15, 33, "The dividend fell."), piece("small2", 0, 14, "Stores opened.")]


def test_a_piece_whose_text_is_already_sent_is_skipped():
    rows = {c["chunk_id"]: c for c in BIG + SMALL}
    assert lab.fill_distinct(["small1", "big1", "small2"], rows, 1000) == ["small1", "big1"]       # small2 is inside big1
    assert lab.fill_distinct(["big1", "small1", "big2"], rows, 1000) == ["big1", "big2"]
    assert lab.fill_distinct(["big1", "small1"], rows, 50) == ["small1"]                          # the limit still holds


def test_pieces_of_other_filings_never_overlap():
    other = piece("o1", 0, 100, "z" * 90, accession="B26")
    rows = {"big1": BIG[0], "o1": other}
    assert lab.fill_distinct(["big1", "o1"], rows, 1000) == ["big1", "o1"]


def test_the_search_takes_the_best_pieces_of_every_size():
    big = lab.Corpus(BIG, {"big1": [1.0, 0.0], "big2": [0.0, 1.0]})
    small = lab.Corpus(SMALL, {"small1": [0.9, 0.1], "small2": [0.2, 0.9]})
    q = {"qid": "Q1", "question": "What fell at Alpha in fiscal 2026?", "qtype": "A",
         "evidence": [{"accession": "A26", "ticker": "AAA", "phrase": "The dividend fell"}]}
    out = lab.run_sizes([q], {"Q1": [0.9, 0.1]}, {"Q1": ["big2"]}, [big, small], ALIASES, lab.Setting(), base=big)
    assert out == {"old": {"Q1": False}, "new": {"Q1": True}}
