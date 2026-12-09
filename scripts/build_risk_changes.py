"""Build the risk heading tables: Item 1A headings per 10-K and the year compare (M4 task 3).

Reads the filings and chunks tables (the Item 1A range) and the raw HTML in data/raw/. Writes
risk_headings, risk_changes and risk_compare_status in one transaction. Free: no model call and
no outside request. Each changed heading goes through the existing quote check. The rules are
in src/procrisk/riskheadings.py and research R2.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, riskheadings as rh  # noqa: E402
from procrisk.quotecheck import check_quote  # noqa: E402


def main() -> int:
    config.load_env()
    with db.connect(config.db_conninfo()) as conn:
        db.apply_schema(conn)
        cur = conn.execute(
            "SELECT f.ticker, f.fiscal_year, f.accession, f.url, f.text, min(c.char_start), max(c.char_end) "
            "FROM filings f JOIN chunks c ON c.accession = f.accession AND c.item = '1A' "
            "GROUP BY f.ticker, f.fiscal_year, f.accession, f.url, f.text ORDER BY f.ticker, f.fiscal_year")
        cols = ["ticker", "fiscal_year", "accession", "url", "text", "start", "end"]
        filings = [dict(zip(cols, row)) for row in cur.fetchall()]
        by_ticker = {}
        for f in filings:
            by_ticker.setdefault(f["ticker"], []).append(f)
        headings, changes, statuses = [], [], []
        for ticker, fs in by_ticker.items():
            found = {}
            for f in fs:
                raw = ROOT / "data" / "raw" / ticker / f["accession"].replace("-", "") / f["url"].rsplit("/", 1)[1]
                found[f["accession"]] = rh.find_headings(raw.read_bytes(), f["text"], f["start"], f["end"])
                headings += [{"ticker": ticker, "accession": f["accession"], "fiscal_year": f["fiscal_year"],
                              "position": h.position, "text": h.text} for h in found[f["accession"]]]
            if len(fs) != 2:
                statuses.append({"ticker": ticker, "status": "not_compared", "reason": f"{len(fs)} filings, not 2",
                                 "unchanged": 0, "total": 0})
                continue
            old, new = fs
            c = rh.compare([h.text for h in found[old["accession"]]], [h.text for h in found[new["accession"]]])
            statuses.append({"ticker": ticker, "status": c.status, "reason": c.reason,
                             "unchanged": c.unchanged, "total": c.total})
            for kind, items, f in (("added", c.added, new), ("removed", c.removed, old)):
                for x in items:
                    changes.append({"ticker": ticker, "kind": kind, "heading_text": x.text,
                                    "fiscal_year": f["fiscal_year"], "accession": f["accession"],
                                    "similarity": round(x.similarity, 3),
                                    "check_passed": check_quote(x.text, f["text"]).found})
            print(f"{ticker:6s} {old['fiscal_year']}->{new['fiscal_year']}  headings "
                  f"{len(found[old['accession']]):3d} -> {len(found[new['accession']]):3d}  unchanged {c.unchanged:3d}  "
                  f"{c.status:12s} +{len(c.added)} -{len(c.removed)}  {c.reason or ''}")
        rh.save_all(conn, headings, changes, statuses)
    passed = sum(c["check_passed"] for c in changes)
    print(f"\nFilings: {len(filings)}. Headings: {len(headings)}. Changes: {len(changes)} "
          f"(quote check passed: {passed}). Compared: {sum(s['status'] == 'compared' for s in statuses)} "
          f"of {len(statuses)} companies.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
