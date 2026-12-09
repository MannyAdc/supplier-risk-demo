"""How much text the search sends to the answer model at Level 2, and on the Level 2 path of Levels 3 and 4 (D110).

A question about exactly one company gets pieces in rank order, up to 24,000 characters. The final test on hidden questions
chose this amount (specs/007-search-tuning/confirm.md). Every other question gets the best `k` pieces, as before.
"""
from . import retrieve

LIMIT = 24_000                    # characters
CANDIDATES = 100                  # ranked pieces to choose from, as in the final test


def fit(rows: list, limit: int = LIMIT) -> list:
    """The pieces in rank order while they fit. One that does not fit is skipped (the same as searchlab.fill)."""
    out, used = [], 0
    for row in rows:
        if used + len(row["text"]) <= limit:
            out.append(row)
            used += len(row["text"])
    return out


def level2_text(conn, question: str, qvec: str, dimensions: int, k: int, aliases: dict, exact: bool = True) -> tuple:
    """The pieces for the answer model, and the filters."""
    if len(retrieve.search_filters(question, aliases).tickers) != 1:
        return retrieve.level2(conn, question, qvec, dimensions, k, aliases, exact=exact)
    rows, filters = retrieve.level2(conn, question, qvec, dimensions, CANDIDATES, aliases, exact=exact)
    return fit(rows), filters
