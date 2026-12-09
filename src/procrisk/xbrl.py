"""XBRL facts from the SEC companyfacts API (data.sec.gov, no key needed).

One JSON file per company holds every fact the company has reported. Only facts
reported in a 10-K (or 10-K/A) for fiscal years from MIN_FY on are kept: they are
the answer key for numeric questions about the 10-Ks in this corpus.
"""
from datetime import date

COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
FORMS = ("10-K", "10-K/A")
MIN_FY = 2022


def companyfacts_url(cik: int) -> str:
    return COMPANYFACTS_URL.format(cik=int(cik))


def _date(s):
    return date.fromisoformat(s) if s else None


def fact_rows(ticker: str, cik: int, data: dict, forms=FORMS, min_fy: int = MIN_FY):
    """Yield one dict per reported value, ready for the xbrl_facts table."""
    for taxonomy, concepts in data.get("facts", {}).items():
        for concept, body in concepts.items():
            for unit, values in body.get("units", {}).items():
                for v in values:
                    if v.get("form") not in forms or (v.get("fy") or 0) < min_fy:
                        continue
                    if "val" not in v or "end" not in v:
                        continue
                    yield {
                        "ticker": ticker, "cik": int(cik), "taxonomy": taxonomy,
                        "concept": concept, "label": body.get("label"), "unit": unit,
                        "value": v["val"], "period_start": _date(v.get("start")),
                        "period_end": _date(v["end"]), "fy": v.get("fy"), "fp": v.get("fp"),
                        "form": v.get("form"), "filed": _date(v.get("filed")),
                        "accession": v.get("accn"), "frame": v.get("frame"),
                    }


XBRL_COLS = ["ticker", "cik", "taxonomy", "concept", "label", "unit", "value", "period_start",
             "period_end", "fy", "fp", "form", "filed", "accession", "frame"]


def replace_company(conn, ticker: str, rows: list[dict]) -> int:
    """Swap one company's facts in a single transaction."""
    conn.execute("DELETE FROM xbrl_facts WHERE ticker = %s", (ticker,))
    sql = (f"INSERT INTO xbrl_facts ({', '.join(XBRL_COLS)}) "
           f"VALUES ({', '.join(['%s'] * len(XBRL_COLS))})")
    with conn.cursor() as cur:
        cur.executemany(sql, [tuple(r[c] for c in XBRL_COLS) for r in rows])
    conn.commit()
    return len(rows)
