"""Download the 10-K documents in data/filing_list.json into data/raw/ (git-ignored).

One request per missing file, at most 5 per second (SecClient). Stops at the
first HTTP error and before going over 500 MB. Writes data/download_manifest.json
(sizes and SHA-256 hashes, public information only). Prints no setting values.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk.config import load_env, sec_user_agent  # noqa: E402
from procrisk.download import download_all  # noqa: E402
from procrisk.sec_client import SecClient  # noqa: E402

CAP_BYTES = 500 * 1_000_000


def main() -> int:
    load_env()
    filings = json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))
    client = SecClient(sec_user_agent())
    manifest, stats = download_all(client, filings, ROOT / "data" / "raw", CAP_BYTES)
    (ROOT / "data" / "download_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    sizes = sorted(manifest, key=lambda m: m["bytes"])
    print(f"Files: {len(manifest)}, new requests: {stats['requests']}, new data: {stats['downloaded_mb']} MB")
    print(f"Time: {stats['seconds']} s, measured rate: {stats['requests_per_second']} requests per second (SEC limit 10)")
    print(f"Smallest: {sizes[0]['ticker']} {sizes[0]['bytes'] / 1e6:.1f} MB, "
          f"largest: {sizes[-1]['ticker']} {sizes[-1]['bytes'] / 1e6:.1f} MB, "
          f"total on disk: {sum(m['bytes'] for m in manifest) / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
