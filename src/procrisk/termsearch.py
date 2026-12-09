r"""The exact word search inside one filing, for Level 4 (M6, specs/005-level3-search research R2).

For each search term the model named, Postgres counts the matches in every chunk of one filing,
without regard to case. A term matches as a whole word or phrase:
- The word edges are lookarounds, `(?:^|(?<=\W))` before and `(?=\W|$)` after the term, not `\m`
  and `\M`, which need a word character at the edge. So a term that starts or ends with a sign, such
  as U.S. or C++, still matches. A lookaround uses up no character, so back-to-back repeats all
  count (PR #146 review).
- Signs inside a term are matched as written.
- The spaces inside a phrase match any run of spaces, a line break or a non-breaking space.

A term with no letter or digit is dropped, because it would match nearly every chunk, and so is a
repeat of a term in any case (PR #146 review). Whole words depend on the database locale: under
en_US.utf8, a letter outside ASCII is a word character (`tests/test_db_termsearch.py` checks it).

Chunks are ranked by the number of matches over all terms, then by their place in the filing. The
caller shows the first 4 to the judge, and the next 4 in the second search (research R3).

This is not the full-text search of `retrieve.py` (`websearch_to_tsquery`), which matches word stems
and drops stop words, so it is not exact (PR #138 review). `retrieve.py` is frozen, and changes only with a record.

`loose_count` counts one term in a whole filing text in Python, for the checked "no" (M6 task T7,
D81). It is looser than this word search on purpose, because a looser count can only make the "no"
rarer, never wrong (PR #151 review, findings 1 and 6). `tests/test_db_termsearch.py` checks that it
never counts less than Postgres on its cases.
"""
import re
from dataclasses import dataclass

FIRST = 4        # term hits shown to the judge in the first call (research R2)
SECOND = 4       # further term hits in the second search (research R3)
NBSP = " "


@dataclass(frozen=True)
class TermSearch:
    ranked: tuple            # chunk IDs with at least one match, best first
    term_hits: dict          # term -> number of chunks of the filing that match it


def _escape(word: str) -> str:
    """A word for a Postgres regular expression: every sign is matched as written."""
    return "".join(c if c.isalnum() else "\\" + c for c in word)


def term_pattern(term: str) -> str:
    """The Postgres regular expression for one term, as a whole word or phrase."""
    body = f"[\\s{NBSP}]+".join(_escape(w) for w in term.split())
    return f"(?:^|(?<=\\W)){body}(?=\\W|$)"


APOSTROPHES = str.maketrans({"\u2019": "'", "\u2018": "'", "\u02bc": "'"})
HYPHENS = "\\-\u2010\u2011\u2012\u2013"
LOOSE_GAP = rf"[\s{HYPHENS}]+"     # Python's \s holds the non-breaking space and other Unicode spaces


def loose_count(text: str, term: str) -> int:
    """The matches of one term in a text, counted loosely, without regard to case.

    - Curly apostrophes count as straight ones, in the text and in the term.
    - Between the words of a phrase, any run of spaces, line breaks or hyphens.
    - Any ending: "tariff" counts "tariffs" and "tariff-free", and a footnote digit stuck to a word.
    - A final y also counts as "ie", so "subsidiary" counts "subsidiaries".
    - The only edge: no letter just before the term, so "lithium" does not count "prelithium".
    """
    words = [w for w in re.split(LOOSE_GAP, term.translate(APOSTROPHES)) if w]
    if not words:
        return 0
    parts = [re.escape(w) for w in words]
    last = words[-1]
    if len(last) > 1 and last[-1] in "yY" and last[-2].isalpha():
        parts[-1] = re.escape(last[:-1]) + "(?:y|ie)"
    text = text.translate(APOSTROPHES)
    return sum(1 for m in re.finditer(LOOSE_GAP.join(parts), text, flags=re.IGNORECASE)
               if m.start() == 0 or not text[m.start() - 1].isalpha())


def usable(terms) -> list:
    """The terms that hold a letter or digit, without repeats in any case, in their first order."""
    out, seen = [], set()
    for t in terms:
        if any(ch.isalnum() for ch in t) and t.casefold() not in seen:
            seen.add(t.casefold())
            out.append(t)
    return out


def rank(rows, terms) -> TermSearch:
    """Rank chunks from rows of (chunk ID, place, matches per term)."""
    hits = {t: sum(1 for _, _, counts in rows if counts[i] > 0) for i, t in enumerate(terms)}
    found = sorted((r for r in rows if sum(r[2]) > 0), key=lambda r: (-sum(r[2]), r[1], r[0]))
    return TermSearch(tuple(r[0] for r in found), hits)


def search(conn, accession: str, terms) -> TermSearch:
    """Count each term's matches in every chunk of one filing, and rank the chunks."""
    terms = usable(terms)
    if not terms:
        return TermSearch((), {})
    counts = ", ".join("regexp_count(text, %s, 1, 'i')" for _ in terms)
    sql = f"SELECT chunk_id, seq, ARRAY[{counts}] FROM chunks WHERE accession = %s"
    rows = conn.execute(sql, [term_pattern(t) for t in terms] + [accession]).fetchall()
    return rank([(cid, seq, list(c)) for cid, seq, c in rows], terms)


def fetch(conn, ids) -> list[dict]:
    """The chunks with these IDs, in the order asked, in the shape the other searches return."""
    ids = list(ids)
    if not ids:
        return []
    rows = conn.execute("SELECT chunk_id, accession, ticker, fiscal_year, item, text FROM chunks "
                        "WHERE chunk_id = ANY(%s)", [ids]).fetchall()
    by_id = {r[0]: {"chunk_id": r[0], "accession": r[1], "ticker": r[2], "fiscal_year": r[3], "item": r[4],
                    "text": r[5], "score": 0.0, "source": "term"} for r in rows}
    return [by_id[i] for i in ids if i in by_id]


def pick(result: TermSearch, n: int, exclude=()) -> tuple:
    """The first `n` ranked chunks that are not in `exclude` (chunks already shown)."""
    skip = set(exclude)
    return tuple(c for c in result.ranked if c not in skip)[:n]
