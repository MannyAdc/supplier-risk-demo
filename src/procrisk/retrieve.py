"""Retrieval levels over the chunks table.

Level 1: vector search only. Embed the question, return the top-k chunks by
         cosine distance. No filters.
Level 2: hybrid. Filters for company and fiscal year are read from the question
         by simple rules. Within the filter, a vector list and a Postgres
         full-text list are fused by reciprocal rank fusion (RRF).

exact=True forces an exact scan (no HNSW index), so the 256 against 1024 test
compares the vectors themselves, not the approximate index. With about 11,000
chunks an exact scan takes milliseconds.
"""
import re
from dataclasses import dataclass, field

RRF_K = 60          # the usual constant in reciprocal rank fusion
CANDIDATES = 50     # rows taken from each list before fusing


@dataclass
class Filters:
    tickers: list = field(default_factory=list)
    fiscal_years: list = field(default_factory=list)
    accessions: list = field(default_factory=list)   # evaluation only: limit the corpus

    def empty(self) -> bool:
        return not (self.tickers or self.fiscal_years or self.accessions)


_FISCAL = r"(?:fiscal(?:\s+year)?\s+)"       # not "fiscal years": the plural was never a filter, and later filings show those years
_JOIN = r"\s*(?:,\s*(?:and|or)\b|,|and\b|or\b|to\b|through\b|until\b|vs\b\.?|versus\b|&|/|-|\u2013)\s*"
_YEAR_LIST = re.compile(rf"\b{_FISCAL}20\d\d(?:{_JOIN}{_FISCAL}?20\d\d)*(?!\d)", re.I)
# Spellings that the approved list in config/companies.json does not hold, and tickers that are not ordinary words (not CAT, COST, PG or F).
_OTHER_NAMES = {"JPM": ["JP Morgan", "J.P. Morgan"]}
_WORD_TICKERS = {"BA", "CAT", "COST", "F", "PG"}


def _names(aliases: dict) -> dict:
    return {t: [*names, *_OTHER_NAMES.get(t, [])] for t, names in aliases.items()}


def asked_years(question: str) -> list[int]:
    """The years right after the word "fiscal". Only these can refuse a question, because other years can belong to the topic."""
    return sorted({int(y) for y in re.findall(r"\bfiscal(?: year)?\s+(20\d\d)\b", question, re.I)})


def _spellings(aliases: dict, ticker: str) -> list[str]:
    """Patterns for the company: its names in any case, and its ticker in capitals."""
    return [f"(?i:{re.escape(n)})" for n in _names(aliases)[ticker]] + ([re.escape(ticker)] if ticker not in _WORD_TICKERS else [])


def extract_filters(question: str, aliases: dict) -> Filters:
    """Company and fiscal-year filters from the question text (rules, no model)."""
    tickers = [t for t in aliases if re.search(rf"(?<![A-Za-z])(?:{'|'.join(_spellings(aliases, t))})(?![A-Za-z])", question)]
    years = {int(y) for m in _YEAR_LIST.finditer(question) for y in re.findall(r"20\d\d", m.group(0))}
    return Filters(sorted(tickers), sorted(years))


def is_topic(question: str, aliases: dict, ticker: str) -> bool:
    """Is the company what the question asks companies to mention, as in "Which companies mention Apple?"?"""
    verb = (r"\b(?i:compan(?:y|ies)|firms?|business(?:es)?|corporations?|filers?)\s+(?i:also\s+|that\s+)?"
            r"(?i:(?:mention|cite|name|discuss|describe|list)(?:s|es|d|ed)?|refer(?:s|red)? to|talk(?:s|ed)? about)")
    return bool(re.search(rf"{verb}\s+(?:{'|'.join(_spellings(aliases, ticker))})(?![A-Za-z])", question))


def _many_topic(question: str, aliases: dict, ticker: str) -> bool:
    """is_topic, with a plural as the subject of the verb: "Which companies mention Apple?", not "Which company".
    The company may not be named before the plural: "Which Alphabet businesses describe Google Cloud?" is about
    Alphabet itself."""
    names = "|".join(_spellings(aliases, ticker))
    verb = (r"\b(?i:companies|firms|businesses|corporations|filers)\s+(?i:also\s+|that\s+)?"
            r"(?i:(?:mention|cite|name|discuss|describe|list)(?:s|es|d|ed)?|refer(?:s|red)? to|talk(?:s|ed)? about)")
    m = re.search(rf"{verb}\s+(?:{names})(?![A-Za-z])", question)
    return bool(m) and not re.search(rf"(?<![A-Za-z])(?:{names})(?![A-Za-z])", question[:m.start()])


def search_filters(question: str, aliases: dict) -> Filters:
    """The filters Level 2 searches with. A question about many companies whose one named company is only the
    topic ("Which companies mention Apple?") searches every company (whole-project check, 6 Dec 2026). The idea
    of the AI router's drop_topic, with a plural subject of the verb standing in for its many-companies path."""
    f = extract_filters(question, aliases)
    if len(f.tickers) == 1 and _many_topic(question, aliases, f.tickers[0]):
        return Filters([], f.fiscal_years)
    return f


def no_filing_for_year(filings: list, filters: Filters) -> str:
    """Why a question about one company finds nothing, when that company has no filing for the years it names. Empty otherwise."""
    if len(filters.tickers) != 1 or not filters.fiscal_years:
        return ""
    ticker = filters.tickers[0]
    held = sorted({f["fiscal_year"] for f in filings if f["ticker"] == ticker})
    if not held or any(y in held for y in filters.fiscal_years):
        return ""
    asked, has = (" and ".join(map(str, ys)) for ys in (filters.fiscal_years, held))
    also = " These also show earlier figures, so ask about one of them." if min(filters.fiscal_years) < min(held) else ""
    return f"{ticker} has no filing for fiscal {asked} in this demo. It has filings for fiscal {has}.{also}"


def _where(filters: Filters, params: list) -> str:
    clauses = []
    if filters.tickers:
        clauses.append("ticker = ANY(%s)")
        params.append(filters.tickers)
    if filters.fiscal_years:
        clauses.append("fiscal_year = ANY(%s)")
        params.append(filters.fiscal_years)
    if filters.accessions:
        clauses.append("accession = ANY(%s)")
        params.append(filters.accessions)
    return (" WHERE " + " AND ".join(clauses)) if clauses else ""


def _column(dimensions: int) -> str:
    if dimensions not in (256, 1024):
        raise ValueError("dimensions must be 256 or 1024")
    return f"emb_{dimensions}"


COLS = "chunk_id, accession, ticker, fiscal_year, item, text"


def vector_search(conn, qvec: str, dimensions: int, k: int, filters: Filters | None = None,
                  exact: bool = False) -> list[dict]:
    col = _column(dimensions)
    params: list = [qvec]
    where = _where(filters or Filters(), params)
    where = (where + " AND " if where else " WHERE ") + f"{col} IS NOT NULL"
    dist = f"({col} <=> %s::vector)" + (" + 0" if exact else "")
    sql = (f"SELECT {COLS}, {col} <=> %s::vector AS distance FROM chunks{where} "
           f"ORDER BY {dist}, chunk_id LIMIT %s")
    rows = conn.execute(sql, [qvec] + params[1:] + [qvec, k]).fetchall()
    return [_row(r, "vector") for r in rows]


def keyword_search(conn, question: str, k: int, filters: Filters | None = None) -> list[dict]:
    params: list = [question]
    where = _where(filters or Filters(), params)
    where = (where + " AND " if where else " WHERE ") + "tsv @@ q"
    sql = (f"SELECT {COLS}, ts_rank_cd(tsv, q) AS rank "
           f"FROM chunks, websearch_to_tsquery('english', %s) AS q{where} "
           # chunk_id breaks ties: many chunks share a rank, and without it
           # Postgres returns tied rows in storage order, which changes when
           # rows are rewritten (found 25 Nov after the 1024 vectors were added).
           f"ORDER BY rank DESC, chunk_id LIMIT %s")
    rows = conn.execute(sql, params + [k]).fetchall()
    return [_row(r, "keyword") for r in rows]


def _row(r, source) -> dict:
    return {"chunk_id": r[0], "accession": r[1], "ticker": r[2], "fiscal_year": r[3],
            "item": r[4], "text": r[5], "score": float(r[6]), "source": source}


def rrf(lists: list[list[dict]], k: int) -> list[dict]:
    """Reciprocal rank fusion: score = sum of 1 / (RRF_K + rank) over the lists."""
    scores, rows = {}, {}
    for lst in lists:
        for rank, row in enumerate(lst, start=1):
            scores[row["chunk_id"]] = scores.get(row["chunk_id"], 0.0) + 1.0 / (RRF_K + rank)
            rows.setdefault(row["chunk_id"], row)
    ranked = sorted(scores, key=lambda c: (-scores[c], c))[:k]
    return [{**rows[c], "score": scores[c], "source": "rrf"} for c in ranked]


def level1(conn, qvec: str, dimensions: int, k: int, exact: bool = False,
           corpus: list | None = None) -> list[dict]:
    """corpus: optional list of accessions to search in (evaluation on a subset)."""
    return vector_search(conn, qvec, dimensions, k, Filters(accessions=corpus or []), exact=exact)


def level2(conn, question: str, qvec: str, dimensions: int, k: int, aliases: dict,
           exact: bool = False, corpus: list | None = None) -> tuple[list[dict], Filters]:
    """One filing in `corpus` needs no other filter: a company that is only the topic, or another year, would empty the search."""
    filters = search_filters(question, aliases)
    filters.accessions = corpus or []
    if len(filters.accessions) == 1:
        filters = Filters(accessions=filters.accessions)
    vec = vector_search(conn, qvec, dimensions, CANDIDATES, filters, exact=exact)
    kw = keyword_search(conn, _keyword_query(question, aliases), CANDIDATES, filters)
    return rrf([vec, kw], k), filters


# Words the keyword search leaves out, on top of Postgres's own English stop words: common English words, words
# common in 10-K filings, and endings of company names. A 51-word version was tested against Postgres's list
# alone (D117, D118), and D119 took out 11 of its words, most of them from the draft questions' wording.
_STOP = re.compile(r"\b(what|which|how|did|does|was|were|is|the|of|in|its|their|for|by|much|many|"
                   r"report|reported|to|10-k|fiscal|year|us|dollars|companies|company|"
                   r"this|most|from|and|a|an|"
                   r"inc|corp|co|com|ltd|plc|holdings)\b", re.I)


def _keyword_query(question: str, aliases: dict) -> str:
    """Words for full-text search: the question minus question words and the
    company names already used as filters. Joined with OR, so a chunk does not
    need every word (websearch syntax)."""
    q = question
    for ticker, names in aliases.items():
        for name in [] if is_topic(question, aliases, ticker) else names:            # a topic company stays in the words
            q = re.sub(r"(?<![A-Za-z])" + re.escape(name) + r"(?![A-Za-z])", " ", q, flags=re.I)
    q = re.sub(r"\b20\d\d\b", " ", q)
    q = _STOP.sub(" ", q)
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z0-9\-]+", q) if len(w) > 2]
    return " or ".join(words) if words else question
