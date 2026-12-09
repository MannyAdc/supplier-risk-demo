"""Download 10-K documents listed in data/filing_list.json.

Safe to re-run: files already on disk are skipped (no request is made).
Each file is written to a temporary name first and renamed when complete, so an
interrupted run never leaves a half file that a later run would skip.
Stops at once on any HTTP error. Stops before the next request once the size cap
is reached (so the total can pass the cap by at most one file).
"""
import hashlib
import re
import time
from pathlib import Path

# Names come from SEC JSON. Treat them as untrusted: no folders, no "..".
_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_SAFE_ACCESSION = re.compile(r"^\d{10}-\d{2}-\d{6}$")


class SizeCapReached(RuntimeError):
    pass


def target_path(raw_dir: Path, filing: dict) -> Path:
    ticker, doc, acc = filing["ticker"], filing["primary_document"], filing["accession"]
    if not (_SAFE_NAME.match(ticker) and _SAFE_NAME.match(doc) and ".." not in doc
            and _SAFE_ACCESSION.match(acc)):
        raise ValueError(f"Unsafe file name in filing list: {ticker!r} {acc!r} {doc!r}")
    return raw_dir / ticker / acc.replace("-", "") / doc


def download_all(client, filings: list, raw_dir: Path, cap_bytes: int, clock=time.monotonic):
    """Download each filing once. Returns (manifest rows, stats)."""
    manifest = []
    total = 0
    fetched = 0
    start = clock()
    for f in filings:
        path = target_path(raw_dir, f)
        if path.exists():
            data = path.read_bytes()
        else:
            if total >= cap_bytes:
                raise SizeCapReached(f"Stopped before {f['ticker']} {f['accession']}: "
                                     f"{total / 1e6:.1f} MB downloaded, cap {cap_bytes / 1e6:.0f} MB")
            data = client.get(f["url"]).content
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".part")
            tmp.write_bytes(data)
            tmp.replace(path)
            fetched += 1
            total += len(data)
        manifest.append({
            "ticker": f["ticker"],
            "accession": f["accession"],
            "report_date": f["report_date"],
            "path": path.relative_to(raw_dir).as_posix(),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        })
    seconds = clock() - start
    stats = {
        "requests": fetched,
        "downloaded_mb": round(total / 1e6, 1),
        "seconds": round(seconds, 1),
        "requests_per_second": round(fetched / seconds, 2) if seconds > 0 else 0.0,
    }
    return manifest, stats
