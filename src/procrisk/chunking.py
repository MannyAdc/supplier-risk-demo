"""Cut each Item section into chunks for retrieval.

A chunk never crosses an Item boundary, so every chunk has exactly one Item.
Lines (paragraphs or table rows) are packed together up to TARGET_CHARS. A line
longer than MAX_CHARS is split at sentence ends. The last line of a chunk is
repeated at the start of the next one when it is short, so a sentence that sits
on a boundary is found from both sides.

Each chunk keeps its character span in the filing text. The span lets the quote
check and the API point back to the exact place in the filing.
"""
import re
from dataclasses import asdict, dataclass

from .items import Section

TARGET_CHARS = 2000
MAX_CHARS = 3000
OVERLAP_MAX_CHARS = 400

_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+(?=[A-Z(\"'])")


@dataclass
class Chunk:
    seq: int
    item: str
    item_title: str
    item_method: str
    char_start: int
    char_end: int
    text: str

    def to_dict(self) -> dict:
        return asdict(self)


def _pieces(line: str, start: int):
    """Yield (char_start, text) pieces of one line, each at most MAX_CHARS."""
    if len(line) <= MAX_CHARS:
        yield start, line
        return
    # Positions where a sentence starts, plus the end of the line.
    cuts = [m.end() for m in _SENTENCE_END.finditer(line)] + [len(line)]
    piece_start = prev = 0
    for cut in cuts:
        if cut - piece_start > TARGET_CHARS and prev > piece_start:
            yield start + piece_start, line[piece_start:prev].rstrip()
            piece_start = prev
        while cut - piece_start > MAX_CHARS:   # one huge "sentence": hard cut
            yield start + piece_start, line[piece_start:piece_start + MAX_CHARS]
            piece_start += MAX_CHARS
        prev = cut
    if piece_start < len(line):
        yield start + piece_start, line[piece_start:]


def chunk_sections(text: str, sections: list[Section]) -> list[Chunk]:
    lines = text.split("\n")
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line) + 1)
    chunks: list[Chunk] = []

    for sec in sections:
        units = [p for i in range(sec.start, sec.end) for p in _pieces(lines[i], offsets[i])]
        group: list[tuple[int, str]] = []

        def flush():
            start = group[0][0]
            end = group[-1][0] + len(group[-1][1])
            chunks.append(Chunk(len(chunks), sec.item, sec.title, sec.method,
                                start, end, text[start:end]))

        for unit in units:
            size = (group[-1][0] + len(group[-1][1]) - group[0][0]) if group else 0
            if group and size + 1 + len(unit[1]) > TARGET_CHARS:
                flush()
                last = group[-1]
                group = [last] if len(last[1]) <= OVERLAP_MAX_CHARS and len(group) > 1 else []
                if group and len(last[1]) + 1 + len(unit[1]) > MAX_CHARS:
                    group = []      # the overlap would push the chunk past MAX_CHARS
            group.append(unit)
        if group:
            flush()
    return chunks


def embed_input(chunk: dict, company: str, fiscal_year: int) -> str:
    """Text sent to the embedding model: a short header plus the chunk.

    The header puts the company, year and Item into the vector, since a chunk of
    risk-factor text often never names the company. The stored chunk text has no
    header, so quotes are taken from the filing text only.
    """
    return (f"{company} | 10-K fiscal year {fiscal_year} | "
            f"Item {chunk['item']} {chunk['item_title']}\n{chunk['text']}")
