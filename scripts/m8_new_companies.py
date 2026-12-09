"""Pick 4 companies the project has never used, by a seeded draw, and cut up their 10-Ks (M8 step 1).

Usage:
    python scripts/m8_new_companies.py

No model calls and no database. It makes free SEC requests through SecClient (5 per second at most).
The rule (written in this file before the run, D98):
- the first TOP names of the SEC's company_tickers.json, one row per company (CIK), without the 20
  companies in use
- shuffled with SEED, then taken in that order
- a company is kept when it has two plain 10-Ks and our parser finds Items 1A, 7 and 8 of real size in
  both. A skipped company is recorded with the reason.

Writes config/m8_new_companies.json (committed, with the ticker list the draw used, so it can be repeated.
The search names in "aliases" are added by hand before any question exists) and, git-ignored, data/raw/m8_new/ and
data/processed/m8_new/ (filings.jsonl and chunks.jsonl, the same format as the main ones).
"""
import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk.chunking import chunk_sections  # noqa: E402
from procrisk.config import load_env, sec_user_agent  # noqa: E402
from procrisk.download import download_all, target_path  # noqa: E402
from procrisk.filings import latest_10k_filings, newest, older_files, tenk_rows  # noqa: E402
from procrisk.htmltext import html_to_text  # noqa: E402
from procrisk.items import split_items  # noqa: E402
from procrisk.sec_client import SecClient  # noqa: E402

# The same addresses as scripts/list_filings.py.
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
HISTORY_URL = "https://data.sec.gov/submissions/{name}"
HISTORY_FILES = 3
SEED = 20261203
TOP = 150
WANTED = 4
MIN_ITEM_CHARS = {"1A": 5_000, "7": 5_000, "8": 5_000}
CAP_BYTES = 500 * 1_000_000
RESULT = ROOT / "config" / "m8_new_companies.json"


def candidates(tickers_json: dict, taken: set, top: int = TOP, seed: int = SEED) -> list:
    """(ticker, cik, name) in the seeded order. The second share class of a company is left out."""
    seen, pool = set(), []
    for row in list(tickers_json.values())[:top]:
        cik = int(row["cik_str"])
        if cik in taken or cik in seen:
            continue
        seen.add(cik)
        pool.append((row["ticker"], cik, row["title"]))
    random.Random(seed).shuffle(pool)
    return pool


def items_problem(item_chars: dict) -> str | None:
    for item, least in MIN_ITEM_CHARS.items():
        if item_chars.get(item, 0) < least:
            return f"Item {item} has {item_chars.get(item, 0)} characters"
    return None


def two_tenks(client, ticker: str, cik: int, name: str):
    """(the two newest plain 10-Ks, None), or ([], the reason). A company that files 20-F or 40-F has no
    10-K, so its history is not read. At most HISTORY_FILES older files are read for the others."""
    subs = client.get_json(SUBMISSIONS_URL.format(cik=cik))
    name = subs.get("name") or name
    found = latest_10k_filings(subs, ticker, name, 2)
    forms = set(subs["filings"]["recent"]["form"])
    foreign = sorted(forms & {"20-F", "40-F"})
    if len(found) < 2 and foreign:
        return [], f"files {', '.join(foreign)}, not 10-K"
    for file_name in older_files(subs)[:HISTORY_FILES]:
        if len(found) >= 2:
            break
        found = newest(found + tenk_rows(client.get_json(HISTORY_URL.format(name=file_name)), cik, ticker, name), 2)
    if len(found) < 2:
        return found, f"{len(found)} plain 10-K filings found, 2 needed"
    return found, None


def cut_up(raw_dir: Path, filing: dict):
    """(filing record, chunk records, problem) in the format of scripts/build_chunks.py."""
    raw = target_path(raw_dir, filing).read_bytes()
    text = html_to_text(raw)
    sections = split_items(text)
    lines = text.split("\n")
    sizes = {}
    for s in sections:
        sizes[s.item] = sizes.get(s.item, 0) + len("\n".join(lines[s.start:s.end]))
    year = int(filing["report_date"][:4])
    record = {**filing, "fiscal_year": year, "sha256": hashlib.sha256(raw).hexdigest(), "text": text}
    chunks = [{"chunk_id": f"{filing['accession']}:{c.seq:05d}", "accession": filing["accession"],
               "ticker": filing["ticker"], "fiscal_year": year, **c.to_dict()}
              for c in chunk_sections(text, sections)]
    return record, chunks, items_problem(sizes)


def main() -> int:
    if RESULT.exists():
        print(f"Stopped: {RESULT.relative_to(ROOT)} exists. The draw is made once.", file=sys.stderr)
        return 2
    load_env()
    used = json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))
    client = SecClient(sec_user_agent())
    table = client.get_json(TICKERS_URL)
    tickers = {f["ticker"] for f in used}
    taken = {f["cik"] for f in used} | {int(r["cik_str"]) for r in table.values() if r["ticker"] in tickers}
    raw_dir, out = ROOT / "data" / "raw" / "m8_new", ROOT / "data" / "processed" / "m8_new"
    kept, skipped, records, chunks = [], [], [], []
    for ticker, cik, name in candidates(table, taken):
        if len(kept) == WANTED:
            break
        found, reason = two_tenks(client, ticker, cik, name)
        if reason:
            skipped.append({"ticker": ticker, "reason": reason})
            continue
        filings = [f.to_dict() for f in found]
        download_all(client, filings, raw_dir, CAP_BYTES)
        parts = [cut_up(raw_dir, f) for f in filings]
        problem = next((p for _, _, p in parts if p), None)
        if problem:
            skipped.append({"ticker": ticker, "reason": f"parser: {problem}"})
            continue
        kept.append({"ticker": ticker, "company": filings[0]["company"], "cik": cik, "aliases": [],
                     "filings": [{k: f[k] for k in ("accession", "filing_date", "report_date", "url")} for f in filings]})
        records += [r for r, _, _ in parts]
        chunks += [c for _, cs, _ in parts for c in cs]
    if len(kept) < WANTED:
        print(f"Stopped: only {len(kept)} companies fit the rule.", file=sys.stderr)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    for path, rows in ((out / "filings.jsonl", records), (out / "chunks.jsonl", chunks)):
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    rows = [[r["ticker"], int(r["cik_str"])] for r in list(table.values())[:TOP]]
    RESULT.write_text(json.dumps({"seed": SEED, "top": TOP, "companies": kept, "skipped": skipped,
                                  "ticker_list": rows}, indent=2) + "\n", encoding="utf-8")
    print(f"Kept {[c['ticker'] for c in kept]}, skipped {len(skipped)}. {len(records)} filings, {len(chunks):,} chunks, "
          f"{client.request_count} SEC requests.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
