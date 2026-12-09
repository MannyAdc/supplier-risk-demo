"""Other ways to cut the reports (M8 step 3): made once, embedded once, stopped at the first error or the
cost limit, and never paid for twice. Made-up texts and a fake embedder, no database and no AWS call."""
import importlib.util
import json
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import searchlab as lab  # noqa: E402
from procrisk.items import Section  # noqa: E402


@pytest.fixture(scope="module")
def v():
    spec = importlib.util.spec_from_file_location("m8_variants", ROOT / "scripts" / "m8_variants.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


TEXT = "\n".join(["Heading", "P1 " + "a" * 400, "P2 " + "b" * 300, "x | 1", "y | 2", "P3 " + "c" * 300])
SECTIONS = [Section(item="7", title="MD&A", start=0, end=6, method="m")]


def test_one_paragraph_is_one_piece_and_a_heading_stays_with_its_paragraph(v):
    texts = [c.text for c in v.paragraph_chunks(TEXT, SECTIONS)]
    assert texts[0].startswith("Heading\nP1") and texts[1].startswith("P2")
    assert "x | 1\ny | 2" in texts                                # a table stays in one piece
    assert len(texts) == 4


def test_a_heading_stays_with_its_table_and_small_leftovers_join_the_piece_before(v):
    text = "\n".join(["P0 " + "z" * 300, "Net sales by region", "Europe | 5", "Asia | 7", "(in millions)", "P1 " + "a" * 300, "End."])
    texts = [c.text for c in v.paragraph_chunks(text, [Section(item="7", title="t", start=0, end=7, method="m")])]
    assert "Net sales by region\nEurope | 5\nAsia | 7" in texts
    assert texts[-1].endswith("End.") and all(len(t) > 30 for t in texts)


def test_a_label_line_inside_a_table_does_not_end_it(v):
    """The design check of 3 Dec 2026: AMD's income statement lost its years this way."""
    text = "\n".join(["P0 " + "z" * 300, "December 27, 2025 | December 28, 2024", "(In millions)", "Net revenue | $ | 34,639 | $ | 25,785", "P1 " + "a" * 300])
    texts = [c.text for c in v.paragraph_chunks(text, [Section(item="7", title="t", start=0, end=5, method="m")])]
    assert "December 27, 2025 | December 28, 2024\n(In millions)\nNet revenue | $ | 34,639 | $ | 25,785" in texts


def test_a_long_table_repeats_its_heading_rows_in_every_part(v):
    rows_ = [f"Row {i} of the long table with words | {i},500 | {i},400" for i in range(80)]
    text = "\n".join(["2026 | 2025"] + rows_)
    chunks = v.paragraph_chunks(text, [Section(item="8", title="t", start=0, end=81, method="m")])
    assert len(chunks) > 1 and all(c.text.startswith("2026 | 2025\n") for c in chunks)
    assert all(len(c.text) <= v.MAX_PIECE + 20 for c in chunks)
    assert sum(c.text.count("Row ") for c in chunks) == 80                     # no row is lost or repeated


def test_pieces_know_the_piece_of_today_that_holds_them(v):
    today = [{"chunk_id": "A:1", "char_start": 0, "char_end": 500}, {"chunk_id": "A:2", "char_start": 450, "char_end": 900}]
    assert v.parent_of(today, 100, 200) == "A:1"
    assert v.parent_of(today, 460, 520) == "A:2"                  # the later piece holds all of it
    assert v.parent_of(today, 880, 1000) == "A:2"                 # the largest overlap when none holds all


class Fake:
    """Counts calls and fails on request."""
    def __init__(self, fail_at=None, tokens=100):
        self.calls, self.fail_at, self.tokens, self.lock = 0, fail_at, tokens, threading.Lock()

    def embed(self, text, dims):
        with self.lock:
            self.calls += 1
            if self.calls == self.fail_at:
                raise RuntimeError("ThrottlingException")
        return [float(len(text))] + [0.0] * (dims - 1), self.tokens


def rows(n):
    return [{"chunk_id": f"A:{i}", "text": "t" * (i + 1)} for i in range(n)]


def test_an_error_stops_the_run_and_a_second_run_pays_only_for_the_rest(v, tmp_path):
    first = Fake(fail_at=4)
    with pytest.raises(RuntimeError):
        v.embed_rows(rows(10), lambda c: c["text"], first, tmp_path, dims=2, usd_per_token=1e-9, cap=1.0, workers=1)
    second = Fake()
    used = v.embed_rows(rows(10), lambda c: c["text"], second, tmp_path, dims=2, usd_per_token=1e-9, cap=1.0, workers=2)
    assert second.calls == 7 and used == 700                      # 3 of 10 were paid for in the first run
    v.finish(rows(10), tmp_path)
    ids = json.loads((tmp_path / "vector_ids.json").read_text(encoding="utf-8"))
    (tmp_path / "chunks.jsonl").write_text("".join(json.dumps({"chunk_id": r["chunk_id"], "accession": "A", "ticker": "T",
                                                               "fiscal_year": 2026, "item": "7", "text": r["text"]}) + "\n"
                                                   for r in rows(10)), encoding="utf-8")
    corpus = lab.Corpus.read(tmp_path)
    assert len(ids) == 10 and corpus.vectors["A:4"][0] == 5.0     # each row is at its own place


def test_the_run_stops_before_the_cost_limit(v, tmp_path):
    with pytest.raises(v.CostLimit):
        v.embed_rows(rows(10), lambda c: c["text"], Fake(tokens=1000), tmp_path, dims=2, usd_per_token=1e-4, cap=0.35, workers=1)
    assert 3 <= len((tmp_path / "rows.ids").read_text().split()) <= 4


def test_a_stopped_run_counts_its_spending_against_the_next_one(v, tmp_path):
    """PR #172 review, finding 4: the cost limit covers all runs of a version, not each run alone."""
    v.embed_rows(rows(3), lambda c: c["text"], Fake(tokens=1000), tmp_path, dims=2, usd_per_token=1e-4, cap=1.0, workers=1)
    again = Fake(tokens=1000)
    with pytest.raises(v.CostLimit):
        v.embed_rows(rows(10), lambda c: c["text"], again, tmp_path, dims=2, usd_per_token=1e-4, cap=0.35, workers=1)
    assert again.calls == 0 and v.tokens_spent(tmp_path) == 3000


def test_the_parts_of_a_cut_table_have_their_own_places(v):
    """PR #172 review, finding 8: a part's span must not cover the parts after it."""
    rows_ = [f"Row {i} of the long table with words | {i},500 | {i},400" for i in range(80)]
    text = "\n".join(["P0 " + "z" * 300, "2026 | 2025"] + rows_ + ["P1 " + "a" * 300])
    chunks = v.paragraph_chunks(text, [Section(item="8", title="t", start=0, end=83, method="m")])
    parts = [c for c in chunks if "|" in c.text]
    assert len(parts) > 2
    for a, b in zip(parts, parts[1:]):
        assert a.char_end <= b.char_start                        # no overlap, in order
    for c in parts:
        last_row = c.text.split("\n")[-1]
        assert text[c.char_start:c.char_end].endswith(last_row)


def test_an_unfinished_version_cannot_be_used(v, tmp_path):
    v.embed_rows(rows(3), lambda c: c["text"], Fake(), tmp_path, dims=2, usd_per_token=1e-9, cap=1.0, workers=1)
    with pytest.raises(ValueError):
        v.finish(rows(4), tmp_path)


def test_small_pieces_can_bring_the_larger_piece_around_them():
    big = {"chunk_id": "A:1", "accession": "A", "ticker": "AAA", "fiscal_year": 2026, "item": "7", "text": "The dividend fell. Stores opened in Spain."}
    small = [{**big, "chunk_id": "A:1s1", "text": "The dividend fell.", "parent": "A:1"},
             {**big, "chunk_id": "A:1s2", "text": "Stores opened in Spain.", "parent": "A:1"}]
    base = lab.Corpus([big], {"A:1": [1.0, 0.0]})
    corpus = lab.Corpus(small, {"A:1s1": [1.0, 0.0], "A:1s2": [0.0, 1.0]})
    q = {"qid": "Q1", "question": "What fell at Alpha in fiscal 2026?", "qtype": "A",
         "evidence": [{"accession": "A", "ticker": "AAA", "phrase": "Stores opened in Spain"}]}
    args = ([q], {"Q1": [1.0, 0.0]}, {"Q1": ["A:1"]}, corpus, {"AAA": ["Alpha"]}, lab.Setting(candidates=1, weights=(1.0, 0.0)))
    assert lab.run(*args, base=base)["new"] == {"Q1": False}                  # the small piece alone
    assert lab.run(*args, base=base, around=True)["new"] == {"Q1": True}      # with its surrounding piece
