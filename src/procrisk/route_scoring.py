"""Scoring the Level 3 routes (M5 task S8, specs/004-ai-router/measurement-rules.md).

The rules were written before the unseal (PR #126). In short:
- The expected route is what router.build_route gives for a question's expected_path,
  expected_tickers and expected_fiscal_years, with refusal years from asked_years on the
  question text, as in the routers. A two-year label with no years means the company's two filings, if it holds
  exactly two with different years. A label build_route cannot build is disputed.
- A route is correct only when no fallback was used. On the Level 2 path, the path alone is
  compared. Otherwise the path and the filings (in any order) must be the same.
- Counts are given per kind, with a table of expected path against chosen path, the fallbacks,
  the fallbacks that still took the right path, and refusals on questions not expected to refuse.
- Each share gets a 95% Wilson interval. Two routers on the same questions are compared with an
  exact two-sided McNemar test (a binomial test on the questions where they differ).
"""
import json
import math
from pathlib import Path

from procrisk.agent.router import Route, build_route
from procrisk.retrieve import asked_years

PER_FILING = ("many", "two_years")
DISPUTED = object()   # the expected route cannot be built from the label (rules, section 1)

# The z value for a two-sided 95% interval: the point of the standard normal distribution with
# 2.5% of the probability above it (97.5% below). Rounded to six decimals, as statistics tables give it.
Z_95 = 1.959964


def load_filing_list(root: Path) -> list[dict]:
    """The 40 filings from data/filing_list.json, with the fiscal year from the report date.

    Route scoring does not read the filings table, so it needs no database. The list is enough:
    every answer run checks that the filings table matches this list before any model call
    (agent.wiring.check_filings, run_answers.py), and both take the fiscal year from the report
    date, so the routes and expected routes are the same as with the table. The measurement rules
    name the filings table. This list is the committed copy of it (PR #132 review)."""
    listed = json.loads((Path(root) / "data" / "filing_list.json").read_text(encoding="utf-8"))
    return [{"accession": f["accession"], "ticker": f["ticker"], "fiscal_year": int(f["report_date"][:4])}
            for f in listed]


def expected_route(q: dict, aliases: dict, filings: list[dict]):
    """The route the question's label asks for, or DISPUTED."""
    path = q["expected_path"]
    tickers = tuple(q.get("expected_tickers") or ())
    years = tuple(q.get("expected_fiscal_years") or ())
    if path == "level2":
        return Route("level2", "expected", 0, tickers, years)
    if path == "outside":
        return Route("outside", "expected", 0, tickers, years)
    if path == "two_years" and len(tickers) == 1 and not years:
        own = [f for f in filings if f["ticker"] == tickers[0]]
        if len(own) != 2 or own[0]["fiscal_year"] == own[1]["fiscal_year"]:
            return DISPUTED
        years = tuple(sorted(f["fiscal_year"] for f in own))
    refusal = tuple(asked_years(q["question"]))
    try:
        return build_route(path, tickers, years, filings, refusal_years=refusal, why="expected")
    except ValueError:
        return DISPUTED


def is_correct(expected, row: dict) -> bool:
    """Is the chosen route (a row with path, accessions and fallback) the expected one?"""
    if row.get("fallback"):
        return False
    if expected.path == "level2":
        return row["path"] == "level2"
    return row["path"] == expected.path and sorted(row["accessions"]) == sorted(expected.accessions)


def is_correct_as_written(q: dict, row: dict) -> bool:
    """For a disputed label (rules, sections 1 and 5): scored as written, so the path, companies and
    fiscal years must all be the label's, and no fallback was used."""
    return (not row.get("fallback") and row["path"] == q.get("expected_path")
            and sorted(row.get("tickers") or []) == sorted(q.get("expected_tickers") or [])
            and sorted(row.get("fiscal_years") or []) == sorted(q.get("expected_fiscal_years") or []))


def summarize(rows: list[dict]) -> dict:
    """Counts. The table, the fallbacks that took the right path and the refusals use the expected
    route's path, which build_route may make "outside" or "level2" (PR #132 review). For a disputed
    label that is the label's own path."""
    by_kind, confusion = {}, {}

    def expected(r):
        return r.get("expected_route_path") or r["expected_path"]
    for r in rows:
        k = by_kind.setdefault(r["kind"], {"correct": 0, "n": 0})
        k["n"] += 1
        k["correct"] += bool(r["correct"])
        confusion.setdefault(expected(r), {}).setdefault(r["path"], 0)
        confusion[expected(r)][r["path"]] += 1
    return {
        "n": len(rows), "correct": sum(bool(r["correct"]) for r in rows),
        "by_kind": by_kind, "confusion": confusion,
        "fallbacks": sum(1 for r in rows if r["fallback"]),
        "fallbacks_right_path": sum(1 for r in rows if r["fallback"] and r["path"] == expected(r)),
        "refusals_apart": sum(1 for r in rows if r["path"] == "outside" and expected(r) != "outside"),
        "disputed": [r["qid"] for r in rows if r["disputed"]],
    }


def wilson(k: int, n: int, z: float = Z_95) -> tuple[float, float]:
    """The 95% Wilson score interval for k successes in n.

    With p = k / n:
        denom  = 1 + z^2 / n
        centre = (p + z^2 / (2n)) / denom
        half   = z * sqrt(p(1 - p) / n + z^2 / (4n^2)) / denom
        interval = (centre - half, centre + half), kept inside 0 to 1
    Unlike the simple "p plus or minus 1.96 standard errors", it stays inside 0 to 1 and behaves
    well for small n and for shares near 0 or 1, which matters with 16 questions per kind.
    """
    if n == 0:
        return 0.0, 0.0
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def mcnemar(b: int, c: int) -> float:
    """Exact two-sided McNemar p value from the two counts of differing questions.

    With 5 or fewer differing questions, p can never be below 0.05 (rules, section 2)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def discordant(a_rows: list[dict], b_rows: list[dict]) -> tuple[int, int]:
    """(right in a and wrong in b, wrong in a and right in b), over the questions in both."""
    a = {r["qid"]: bool(r["correct"]) for r in a_rows}
    b = {r["qid"]: bool(r["correct"]) for r in b_rows}
    both = a.keys() & b.keys()
    return sum(1 for q in both if a[q] and not b[q]), sum(1 for q in both if b[q] and not a[q])


def regression_check(ai: dict, golden: dict) -> dict:
    """SC-003 in the spec's words, on the 50 old questions: no question the keyword router sent the
    Level 2 way goes down a per-filing path, and every per-filing question keeps its path. Other
    differences in the full route are listed, not failed (rules, section 2)."""
    moved, lost, other = [], [], []
    for qid, g in sorted(golden.items()):
        a = ai[qid]
        if g["path"] == "level2" and a["path"] in PER_FILING:
            moved.append(qid)
        elif g["path"] in PER_FILING and a["path"] != g["path"]:
            lost.append(qid)
        elif a["path"] != g["path"] or sorted(a["accessions"]) != sorted(g["accessions"]):
            other.append(qid)
    return {"level2_moved": moved, "per_filing_lost": lost, "other_differences": other,
            "passed": not moved and not lost}
