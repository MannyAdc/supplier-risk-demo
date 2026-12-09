"""Build the standing_ratios table: five financial standing ratios per 10-K (M4 task 2).

Reads the filings and xbrl_facts tables in the local database and writes standing_ratios.
Free: no model call and no outside request. Safe to run again: each run replaces the whole
table in one transaction, so a failed run leaves the previous run's rows as they were. The
rules are in src/procrisk/standing.py and research R1.
"""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, standing  # noqa: E402


def main() -> int:
    config.load_env()
    with db.connect(config.db_conninfo()) as conn:
        db.apply_schema(conn)
        cur = conn.execute("SELECT ticker, fiscal_year, accession, report_date FROM filings "
                           "ORDER BY ticker, fiscal_year")
        cols = [d.name for d in cur.description]
        filings = [dict(zip(cols, row)) for row in cur.fetchall()]
        cur = conn.execute("SELECT ticker, concept, unit, value, period_start, period_end, accession "
                           "FROM xbrl_facts WHERE taxonomy = 'us-gaap' AND form = '10-K' AND unit = 'USD' "
                           "AND accession = ANY(%s) "
                           "ORDER BY ticker, concept, period_end, period_start, filed, value",
                           ([f["accession"] for f in filings],))
        cols = [d.name for d in cur.description]
        facts = {}
        for row in cur.fetchall():
            r = dict(zip(cols, row))
            facts.setdefault(r["ticker"], []).append(r)
        results = [(f, standing.for_filing(f, facts.get(f["ticker"], []))) for f in filings]
        standing.save_all(conn, results)
        counts = Counter()
        for f, ratios in results:
            line = []
            for r in ratios:
                counts[(r.ratio, r.status)] += 1
                line.append(f"{r.value:8.3f}" if r.status == "ok" else f"{r.status[:8]:>8s}")
            print(f"{f['ticker']:6s} {f['fiscal_year']}  " + "  ".join(line))
        stored = conn.execute("SELECT count(*) FROM standing_ratios").fetchone()[0]
    print(f"\nFilings: {len(filings)}. Rows in standing_ratios: {stored}.")
    print("Columns:", ", ".join(standing.RATIOS))
    for ratio in standing.RATIOS:
        print(f"  {ratio:20s}", dict(sorted((s, n) for (r, s), n in counts.items() if r == ratio)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
