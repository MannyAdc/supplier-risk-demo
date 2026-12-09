"""Download SEC companyfacts JSON for each company and load 10-K facts into Postgres.

One request per company that is not on disk yet (20 at most), through SecClient
(declared User-Agent, at most 5 requests per second). Stops at the first HTTP
error. Files go to data/raw/xbrl/ (git-ignored).

Needs REQUESTS_CA_BUNDLE on machines where antivirus re-signs HTTPS.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, xbrl  # noqa: E402
from procrisk.sec_client import SecClient  # noqa: E402


def main() -> int:
    config.load_env()
    filings = json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))
    companies = {}
    for f in filings:
        companies.setdefault(f["ticker"], int(f["cik"]))
    out = ROOT / "data" / "raw" / "xbrl"
    out.mkdir(parents=True, exist_ok=True)
    client = None
    start = time.monotonic()
    with db.connect(config.db_conninfo()) as conn:
        db.apply_schema(conn)
        for ticker, cik in companies.items():
            path = out / f"CIK{cik:010d}.json"
            if not path.exists():
                client = client or SecClient(config.sec_user_agent())
                data = client.get(xbrl.companyfacts_url(cik)).content
                tmp = path.with_name(path.name + ".part")
                tmp.write_bytes(data)
                tmp.replace(path)
            data = json.loads(path.read_text(encoding="utf-8"))
            n = xbrl.replace_company(conn, ticker, list(xbrl.fact_rows(ticker, cik, data)))
            print(f"{ticker:5} CIK {cik:>8} file {path.stat().st_size / 1e6:5.1f} MB, 10-K facts kept {n:>6,}")
        total = conn.execute("SELECT count(*) FROM xbrl_facts").fetchone()[0]
    requests = client.request_count if client else 0
    secs = time.monotonic() - start
    print(f"Requests: {requests}, time {secs:.1f} s, facts in table: {total:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
