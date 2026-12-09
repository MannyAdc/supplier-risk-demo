"""The core of the M8 search tuning (specs/007-search-tuning/plan.md, step 2): rank chunks offline, send the
same amount of text as today's search, and count the questions found.

Pure functions on lists and texts. No database, no model call and no new library, so a tuning run needs no
Docker. The baseline ("the old search") is not imitated here: scripts/m8_export.py records what the real
search in Postgres returns, and it is compared with the rankings made here.
"""
import json
import math
import re
from array import array
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from . import passages, retrieve, route_scoring
from .questions import chunk_matches

K1, B = 1.2, 0.75            # the usual BM25 constants
RRF_K = 60                   # as in retrieve.py
MIN_NET_WINS = 3             # a setting replaces the old one only with at least 3 more wins (plan.md)
_WORD = re.compile(r"[a-z0-9]+")
_COMMON = frozenset("""a an and any are as at be been by can did do does for from had has have how in into is it
its of on or our per s than that the their them there these they this those to us was we were what when where
which who why will with would year fiscal report annual""".split())


def words(text: str) -> list[str]:
    """Lower-case words without common words, with a plural s taken off."""
    out = []
    for w in _WORD.findall(text.lower()):
        if w in _COMMON or len(w) < 2:
            continue
        if len(w) > 3 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def bm25(texts: dict, query: str, k1: float = K1, b: float = B) -> list:
    """The IDs of the texts that hold at least one word of the query, best first (BM25)."""
    counts = {i: Counter(words(t)) for i, t in texts.items()}
    sizes = {i: sum(c.values()) for i, c in counts.items()}
    mean = sum(sizes.values()) / len(sizes) if sizes else 1.0
    scores: dict = {}
    for w in set(words(query)):
        holders = [i for i, c in counts.items() if w in c]
        if not holders:
            continue
        idf = math.log(1 + (len(counts) - len(holders) + 0.5) / (len(holders) + 0.5))
        for i in holders:
            f = counts[i][w]
            scores[i] = scores.get(i, 0.0) + idf * f * (k1 + 1) / (f + k1 * (1 - b + b * sizes[i] / mean))
    return sorted(scores, key=lambda i: (-scores[i], i))


def nearest(query_vector, vectors: dict) -> list:
    """The IDs of the vectors, closest first. Titan's vectors have length 1, so the dot product is the cosine."""
    score = {i: math.sumprod(query_vector, v) for i, v in vectors.items()}
    return sorted(score, key=lambda i: (-score[i], i))


def merge(lists, weights=None, k: int = RRF_K) -> list:
    """Reciprocal rank fusion, as in retrieve.py, with a weight for each list."""
    weights = weights or [1.0] * len(lists)
    score: dict = {}
    for lst, weight in zip(lists, weights, strict=True):
        for rank, i in enumerate(lst, start=1):
            score[i] = score.get(i, 0.0) + weight / (k + rank)
    return sorted(score, key=lambda i: (-score[i], i))


def fill(ranked, texts: dict, limit: int) -> list:
    """Take chunks in rank order while they fit in `limit` characters. A chunk that does not fit is skipped."""
    out, used = [], 0
    for i in ranked:
        if used + len(texts[i]) <= limit:
            out.append(i)
            used += len(texts[i])
    return out


@dataclass(frozen=True)
class Setting:
    """One way to search. The defaults are close to today's search, with BM25 in place of Postgres's ranking."""
    weights: tuple = (1.0, 1.0)      # the vector list and the keyword list
    candidates: int = 50             # rows taken from each list before merging, as in retrieve.py
    years: str = "fiscal"            # "fiscal": as today, only "fiscal 2025". "any": every year in the question

    def __post_init__(self):
        if self.years not in ("fiscal", "any"):
            raise ValueError(f"unknown years setting: {self.years}")


_ANY_YEAR = re.compile(r"\b(?:FY\s?)?(20\d\d)\b", re.I)


class Corpus:
    """Chunks with their vectors in memory, for offline searches."""

    def __init__(self, chunks: list[dict], vectors: dict):
        self.by_id = {c["chunk_id"]: c for c in chunks}
        missing = [i for i in self.by_id if i not in vectors]
        if missing:
            raise ValueError(f"{len(missing)} chunks have no vector")
        self.vectors = vectors
        self.texts = {i: c["text"] for i, c in self.by_id.items()}

    @classmethod
    def read(cls, *folders) -> "Corpus":
        """chunks.jsonl, vector_ids.json and vectors.f32 (32-bit numbers, one row per ID, in the same order),
        from one folder or from several that hold the same version of different reports."""
        chunks, vectors = [], {}
        for folder in map(Path, folders):
            with open(folder / "chunks.jsonl", encoding="utf-8") as f:
                chunks += [json.loads(line) for line in f if line.strip()]
            ids = json.loads((folder / "vector_ids.json").read_text(encoding="utf-8"))
            numbers = array("f")
            with open(folder / "vectors.f32", "rb") as f:
                numbers.frombytes(f.read())
            size = len(numbers) // len(ids)
            if size * len(ids) != len(numbers):
                raise ValueError("vectors.f32 does not match vector_ids.json")
            vectors.update({i: numbers[n * size:(n + 1) * size] for n, i in enumerate(ids)})
        return cls(chunks, vectors)

    def search(self, question: str, query_vector, aliases: dict, setting: Setting) -> list:
        """Chunk IDs, best first."""
        f = retrieve.extract_filters(question, aliases)
        years = f.fiscal_years
        if setting.years == "any":
            years = sorted({int(y) for y in _ANY_YEAR.findall(question)})
        scope = [i for i, c in self.by_id.items()
                 if (not f.tickers or c["ticker"] in f.tickers) and (not years or c["fiscal_year"] in years)]
        query = question
        for names in aliases.values():
            for name in names:
                query = re.sub(r"(?<![A-Za-z])" + re.escape(name) + r"(?![A-Za-z])", " ", query, flags=re.I)
        near = nearest(query_vector, {i: self.vectors[i] for i in scope})[:setting.candidates]
        word = bm25({i: self.texts[i] for i in scope}, re.sub(r"\b20\d\d\b", " ", query))[:setting.candidates]
        lists, weights = zip(*[(lst, w) for lst, w in zip((near, word), setting.weights) if w > 0])
        return merge(lists, weights)

    def rows(self, ids) -> list[dict]:
        return [self.by_id[i] for i in ids]


def run(questions, query_vectors: dict, old_search: dict, corpus: Corpus, aliases: dict, setting: Setting,
        base: Corpus | None = None, around: bool = False) -> dict:
    """What the old search and a new setting find for each question, with the same amount of text.

    `old_search` holds the chunk IDs the real search in Postgres sent (scripts/m8_export.py), and `base` the
    chunks they belong to, when `corpus` cuts the reports another way. The new setting gets no more text than
    the old search sent, question by question. With `around`, a small piece that is found brings the larger
    piece of `base` around it."""
    base = base or corpus
    old, new = {}, {}
    for q in questions:
        sent = old_search[q["qid"]]
        limit = sum(len(base.texts[i]) for i in sent)
        ranked = corpus.search(q["question"], query_vectors[q["qid"]], aliases, setting)
        source = corpus
        if around:
            source, ranked = base, list(dict.fromkeys(corpus.by_id[i]["parent"] for i in ranked))
        old[q["qid"]] = found(q, base.rows(sent))
        new[q["qid"]] = found(q, source.rows(fill(ranked, source.texts, limit)))
    return {"old": old, "new": new}


def fill_distinct(ranked, rows: dict, limit: int) -> list:
    """fill(), for pieces of several sizes: a piece is skipped when half of it or more is already sent."""
    out, used, sent = [], 0, []
    for i in ranked:
        c = rows[i]
        span = max(1, c["char_end"] - c["char_start"])
        covered = sum(max(0, min(c["char_end"], e) - max(c["char_start"], s)) for a, s, e in sent if a == c["accession"])
        if covered / span >= 0.5 or used + len(c["text"]) > limit:
            continue
        out.append(i)
        used += len(c["text"])
        sent.append((c["accession"], c["char_start"], c["char_end"]))
    return out


def run_sizes(questions, query_vectors: dict, old_search: dict, corpora: list, aliases: dict, setting: Setting,
              base: Corpus) -> dict:
    """run(), but the new search looks in several versions of the reports at once and keeps the best pieces."""
    rows = {i: c for corpus in corpora for i, c in corpus.by_id.items()}
    old, new = {}, {}
    for q in questions:
        sent = old_search[q["qid"]]
        ranked = merge([corpus.search(q["question"], query_vectors[q["qid"]], aliases, setting) for corpus in corpora])
        old[q["qid"]] = found(q, base.rows(sent))
        new[q["qid"]] = found(q, [rows[i] for i in fill_distinct(ranked, rows, sum(len(base.texts[i]) for i in sent))])
    return {"old": old, "new": new}


_BARE_NUMBER =re.compile(r"[\s$()%.,\d–-]+")


def _year_shown(phrase: str, chunk: dict) -> bool:
    """A table figure, or a number alone, is an answer only with its year: the piece must show the fiscal
    year of its filing, as a table heading does. A sentence needs no year of its own."""
    if "|" not in phrase and not _BARE_NUMBER.fullmatch(phrase):
        return True
    return "fiscal_year" not in chunk or str(chunk["fiscal_year"]) in chunk["text"]


def found(question: dict, chunks: list[dict]):
    """True when every fact of the question is in the chunks, False when one is not, None when the question
    has nothing to find. Each chunk has accession, item and text. An old question uses its old evidence."""
    if "needs" in question:
        return all(any(c["accession"] == p["accession"] and passages.found(c["text"], p["phrase"]) and _year_shown(p["phrase"], c)
                       for p in places for c in chunks) for places in question["needs"])
    if not question["evidence"]:
        return None
    return all(any(c["accession"] == e["accession"] and (not e.get("item") or c.get("item") == e["item"])
                   and chunk_matches(c["text"], e) and _year_shown(e.get("phrase") or "words", c) for c in chunks)
               for e in question["evidence"])


def compare(old: dict, new: dict) -> dict:
    """Two results, question ID to found, on the questions both can be scored on."""
    qs = [q for q in old if old[q] is not None and new.get(q) is not None]
    wins = sum(1 for q in qs if new[q] and not old[q])
    losses = sum(1 for q in qs if old[q] and not new[q])
    return {"n": len(qs), "old": sum(bool(old[q]) for q in qs), "new": sum(bool(new[q]) for q in qs),
            "wins": wins, "losses": losses, "p": route_scoring.mcnemar(wins, losses)}


def choose(result: dict) -> str:
    """"new" when the new setting wins at least MIN_NET_WINS more questions than it loses, else "old"."""
    return "new" if result["wins"] - result["losses"] >= MIN_NET_WINS else "old"
