"""Level 3 router: rules only, from the question text (specs/001 research R3, FR-011).

Four paths:
- `outside`: a mention question (two-year or many-companies wording) names a fiscal year that
  no filing of the named companies has (or no filing at all, when no company is named). The
  answer is a refusal, with no call (spec edge case, task T016). Other questions keep Level 2's
  search, where a year with no filing finds no excerpts and gets a refusal with no call.
- `two_years`: one company, two fiscal years, and wording like "Which of <company>'s 10-Ks ... mention".
- `many`: "which companies" or "which of the companies", with no single company named.
- `level2`: everything else, answered exactly as Level 2 does. This includes numeric change
  questions, which name one company and two years but do not ask which filings mention something.

Companies and years come from the question text. The filings to search come from the filings
table. Nothing stored with a question (answer, evidence, options, tickers, years) is read here.

M5 (specs/004-ai-router research R4): `route` is the keyword router. It picks the path, companies
and years from the text, and `build_route` builds the route. The AI router will share
`build_route`, so a comparison of the two measures only how the path is chosen.
`tests/test_router_split.py` checks that `route` gives the same route as before the split for
all 198 questions.
"""
import re
from dataclasses import dataclass

from procrisk.agent.budget import CALL_CAPS
from procrisk.retrieve import asked_years, extract_filters, no_filing_for_year

TWO_YEAR_WORDING = re.compile(r"\bwhich of\b.*\b10-Ks\b.*\bmention", re.I | re.S)
MANY_WORDING = re.compile(r"\bwhich (?:of the )?companies\b", re.I)


@dataclass(frozen=True)
class Route:
    path: str                 # "outside", "level2", "two_years" or "many"
    reason: str               # the rule that chose the path
    call_cap: int             # model calls allowed for this question (research R6)
    tickers: tuple = ()       # companies named in the text
    years: tuple = ()         # fiscal years named in the text
    accessions: tuple = ()    # filings to search, from the filings table (empty on level2)


def load_filings(conn) -> list[dict]:
    """Accession, ticker and fiscal year of every filing in the filings table."""
    rows = conn.execute("SELECT accession, ticker, fiscal_year FROM filings ORDER BY ticker, fiscal_year, accession").fetchall()
    return [{"accession": a, "ticker": t, "fiscal_year": y} for a, t, y in rows]


def why_no_filing(conn, filters) -> str:
    """Why a search found nothing, when it is the year of one company that has no filing. Empty otherwise, with no query."""
    if len(filters.tickers) != 1 or not filters.fiscal_years:
        return ""
    return no_filing_for_year(load_filings(conn), filters)


def _level2(reason: str, tickers=(), years=()) -> Route:
    return Route("level2", reason, CALL_CAPS["level2"], tuple(tickers), tuple(years))


def route(question_text: str, aliases: dict, filings: list[dict]) -> Route:
    """The keyword router: choose the path for one question from its text, then build_route."""
    if type(question_text) is not str:
        raise TypeError(f"route takes the question text as a plain str, not {type(question_text).__name__}")
    f = extract_filters(question_text, aliases)
    tickers, years = tuple(f.tickers), tuple(f.fiscal_years)
    two = TWO_YEAR_WORDING.search(question_text)
    many = MANY_WORDING.search(question_text)

    if two and len(tickers) == 1 and len(years) == 2:
        path = "two_years"
    elif many and len(tickers) != 1:
        path = "many"
    else:
        path = "level2"
    # Only mention questions need the filing itself. A figure can sit in a later 10-K as a
    # comparative, so other questions keep Level 2's search (PR #26 review).
    refusal_years = tuple(asked_years(question_text)) if (two or many) else ()
    return build_route(path, tickers, years, filings, refusal_years=refusal_years, why="no multi-filing wording")


def build_route(path: str, tickers, years, filings: list[dict], *, refusal_years=(), why: str = "") -> Route:
    """Build the route for a chosen path (specs/004-ai-router research R4).

    Shared by the keyword router and, later, the AI router, so both build routes the same way.
    - `refusal_years`: years named in the question that, if no filing of the companies holds
      them, give the "outside" refusal with no call. The caller decides which years and when:
      the keyword router passes the text's years for any mention wording, even when the path
      is "level2". The AI router decides this its own way (research R2), so the two routers
      can refuse different questions.
    - `why`: the reason given when `path` is "level2".
    This function may return a different path than the one asked for: "outside" for a refused
    year, and "level2" for a many-companies route with more than one year, a missing or extra
    filing, or no filing that matches. A caller records the path of the returned route.
    A route this function cannot build raises ValueError: the caller chooses what to do instead.
    """
    tickers, years = tuple(tickers), tuple(years)
    if path not in ("two_years", "many", "level2"):
        raise ValueError(f"unknown path {path!r}")
    if path == "two_years" and (len(tickers) != 1 or len(years) != 2):
        raise ValueError(f"a two-year route needs one company and two years, not {list(tickers)} {list(years)}")
    if path == "many" and len(tickers) == 1:
        raise ValueError("a many-companies route cannot name exactly one company")

    held = {x["fiscal_year"] for x in filings if not tickers or x["ticker"] in tickers}
    outside = [y for y in refusal_years if y not in held]
    if outside:
        who = ", ".join(tickers) if tickers else "any company"
        missing = ", ".join(str(y) for y in outside)
        return Route("outside", f"fiscal {missing} is outside the filings held for {who}", 0, tickers, years)

    if path == "level2":
        return _level2(why, tickers, years)

    if path == "two_years":
        found = sorted((x["fiscal_year"], x["accession"]) for x in filings
                       if x["ticker"] == tickers[0] and x["fiscal_year"] in years)
        missing = [y for y in years if y not in {fy for fy, _ in found}]
        if missing:
            return _level2(f"two-year wording, but no {tickers[0]} filing for fiscal {missing}", tickers, years)
        if len(found) != 2:
            return _level2(f"two-year wording, but {len(found)} {tickers[0]} filings for fiscal {list(years)}, "
                           "not 2", tickers, years)
        return Route("two_years", f"two-year mention wording, one company ({tickers[0]}), years {list(years)}",
                     CALL_CAPS["two_years"], tickers, years, tuple(acc for _, acc in found))

    if len(years) > 1:
        # Two named years would give two filings per company, which the many-companies answer
        # cannot hold. Level 2 answers it, before any judge call (PR #20 review).
        return _level2(f"many-companies wording with more than one year {list(years)}", tickers, years)

    # The many-companies path. Sort first, so the choice never depends on the order of the rows.
    pool = sorted((x for x in filings if not tickers or x["ticker"] in tickers),
                  key=lambda x: (x["ticker"], x["fiscal_year"], x["accession"]))
    if years:
        chosen = [x for x in pool if x["fiscal_year"] in years]
        how = f"fiscal {list(years)}"
    else:
        newest = {}
        for x in pool:   # the last row per company wins: newest year, then highest accession
            newest[x["ticker"]] = x
        chosen = list(newest.values())
        how = "newest filing of each company"
    if not chosen:
        return _level2(f"many-companies wording, but no filing matches {how}", tickers, years)
    who = list(tickers) if tickers else "all companies"
    reason = f"many-companies wording, {who}, {how}"
    wanted = set(tickers) if tickers or not years else {x["ticker"] for x in filings}      # a year also leaves out companies that were not named
    absent = sorted(wanted - {x["ticker"] for x in chosen})
    if absent:
        reason += f", no filing for {', '.join(absent)}"
    return Route("many", reason, CALL_CAPS["many"], tickers, years, tuple(x["accession"] for x in chosen))
