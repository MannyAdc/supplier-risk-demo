"""Create the tables and load data/processed/filings.jsonl and chunks.jsonl.

Usage:
    python scripts/load_db.py            # add missing rows, keep embeddings
    python scripts/load_db.py --rebuild  # empty filings and chunks first
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db  # noqa: E402


def read_jsonl(path: Path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def main() -> int:
    config.load_env()
    processed = ROOT / "data" / "processed"
    filings = read_jsonl(processed / "filings.jsonl")
    chunks = read_jsonl(processed / "chunks.jsonl")
    with db.connect(config.db_conninfo()) as conn:
        db.apply_schema(conn)
        print(db.load(conn, filings, chunks, rebuild="--rebuild" in sys.argv))
    return 0


if __name__ == "__main__":
    sys.exit(main())
