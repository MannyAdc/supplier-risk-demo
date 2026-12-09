import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk.chunking import MAX_CHARS, TARGET_CHARS, chunk_sections, embed_input  # noqa: E402
from procrisk.items import Section  # noqa: E402


def make(lines, sections):
    text = "\n".join(lines)
    return text, chunk_sections(text, sections)


def test_chunks_never_cross_items_and_spans_match_text():
    lines = [f"Risk paragraph {i}. " + "x" * 300 for i in range(20)] + ["Item 7 text " + "y" * 300]
    secs = [Section("1A", "Risk Factors", 0, 20, "headings"), Section("7", "MD&A", 20, 21, "headings")]
    text, chunks = make(lines, secs)
    assert {c.item for c in chunks} == {"1A", "7"}
    for c in chunks:
        assert text[c.char_start:c.char_end] == c.text
        assert len(c.text) <= TARGET_CHARS
    assert all("y" not in c.text for c in chunks if c.item == "1A")
    assert [c.seq for c in chunks] == list(range(len(chunks)))


def test_every_line_is_in_some_chunk():
    lines = [f"Line number {i} with words." for i in range(500)]
    text, chunks = make(lines, [Section("1", "Business", 0, 500, "headings")])
    joined = "\n".join(c.text for c in chunks)
    assert all(line in joined for line in lines)


def test_short_last_line_is_repeated_as_overlap():
    lines = ["a" * 1500, "short bridge sentence.", "b" * 1500]
    _, chunks = make(lines, [Section("1", "Business", 0, 3, "headings")])
    assert len(chunks) == 2
    assert "short bridge sentence." in chunks[0].text and "short bridge sentence." in chunks[1].text


def test_long_line_split_at_sentences_within_limits():
    sentence = "The company faces significant competition in all markets. "
    line = (sentence * 200).strip()
    text, chunks = make([line], [Section("1A", "Risk Factors", 0, 1, "headings")])
    assert len(chunks) > 3
    for c in chunks:
        assert len(c.text) <= MAX_CHARS
        assert text[c.char_start:c.char_end] == c.text
        assert c.text.startswith("The company")


def test_huge_sentence_hard_cut():
    text, chunks = make(["z" * (MAX_CHARS * 2 + 5)], [Section("8", "FS", 0, 1, "headings")])
    assert all(len(c.text) <= MAX_CHARS for c in chunks)
    assert sum(len(c.text) for c in chunks) == MAX_CHARS * 2 + 5


def test_overlap_never_pushes_chunk_past_max():
    lines = ["a" * 1900, "short bridge.", "b" * 2995]
    _, chunks = make(lines, [Section("1", "Business", 0, 3, "headings")])
    assert all(len(c.text) <= MAX_CHARS for c in chunks)


def test_real_filing_spans_and_coverage():
    """Regression check on one real filing, when the processed data exists."""
    import json
    import pytest
    path = Path(__file__).resolve().parent.parent / "data" / "processed" / "filings.jsonl"
    if not path.exists():
        pytest.skip("run scripts/build_chunks.py first")
    from procrisk.items import split_items
    with open(path, encoding="utf-8") as f:
        filing = json.loads(next(line for line in f if '"MSFT"' in line))
    text = filing["text"]
    chunks = chunk_sections(text, split_items(text))
    covered = bytearray(len(text))
    for c in chunks:
        assert text[c.char_start:c.char_end] == c.text
        assert len(c.text) <= MAX_CHARS
        covered[c.char_start:c.char_end] = b"\x01" * (c.char_end - c.char_start)
    assert all(covered[i] or text[i].isspace() for i in range(len(text)))
    assert " | " in text      # table rows kept together (review finding, 25 Nov)


def test_embed_input_has_header_but_chunk_text_does_not():
    chunk = {"item": "1A", "item_title": "Risk Factors", "text": "Supply may be disrupted."}
    s = embed_input(chunk, "Apple Inc.", 2026)
    assert s.startswith("Apple Inc. | 10-K fiscal year 2026 | Item 1A Risk Factors\n")
    assert s.endswith("Supply may be disrupted.")
