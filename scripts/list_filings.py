"""List the latest 10-K filings for the approved companies. Writes data/filing_list.json.

Makes 1 request for the ticker table plus 1 per company, and 1 more per older
history file when a company has fewer than two 10-Ks in its recent block.
Requests are spaced out. Prints no setting values.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk.config import load_env, sec_user_agent  # noqa: E402
from procrisk.filings import (cik_for_ticker, latest_10k_filings, newest,  # noqa: E402
                              older_files, tenk_rows)
from procrisk.sec_client import SecClient  # noqa: E402

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
HISTORY_URL = "https://data.sec.gov/submissions/{name}"


def filings_for(client, ticker, cik, name, count):
    subs = client.get_json(SUBMISSIONS_URL.format(cik=cik))
    name = subs.get("name") or name
    found = latest_10k_filings(subs, ticker, name, count)
    for file_name in older_files(subs):
        if len(found) >= count:
            break
        history = client.get_json(HISTORY_URL.format(name=file_name))
        found = newest(found + tenk_rows(history, cik, ticker, name), count)
    return found


def main() -> int:
    load_env()
    cfg = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))
    overrides = cfg.get("cik_overrides", {})
    count = cfg["filings_per_company"]
    client = SecClient(sec_user_agent())
    tickers_json = client.get_json(TICKERS_URL)

    out = []
    for ticker in cfg["tickers"]:
        cik, name = cik_for_ticker(tickers_json, ticker)
        if ticker in overrides:
            cik = int(overrides[ticker]["cik"])
        filings = filings_for(client, ticker, cik, name, count)
        out.extend(f.to_dict() for f in filings)
        dates = ", ".join(f"FY end {f.report_date} filed {f.filing_date}" for f in filings)
        flag = "" if len(filings) == count else "  <-- SHORT"
        print(f"{ticker:6} {filings[0].company[:28] if filings else name[:28]:28} {len(filings)}: {dates}{flag}")

    path = ROOT / "data" / "filing_list.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\n{len(out)} filings written to data/filing_list.json ({client.request_count} SEC requests)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
