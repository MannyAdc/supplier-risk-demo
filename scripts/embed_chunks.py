"""Embed all chunks that have no vector yet, at one size, then build its index.

Usage:
    python scripts/embed_chunks.py 256 [--limit N] [--token-cap N]
    python scripts/embed_chunks.py 1024

Needs AWS_CA_BUNDLE on machines where antivirus re-signs HTTPS.
Price read on the AWS Bedrock pricing page (24 Nov 2026): Titan Text Embeddings V2,
Sydney, USD 0.026004 per million input tokens. Output tokens are not charged.
"""
import argparse
import os
import sys
from pathlib import Path

import boto3
import psycopg

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, embed  # noqa: E402

PRICE_PER_MILLION = 0.026004


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dimensions", type=int, choices=embed.DIMENSIONS)
    ap.add_argument("--limit", type=int, help="embed at most N chunks (N >= 1)")
    ap.add_argument("--token-cap", type=int, default=6_000_000)
    args = ap.parse_args()
    if args.limit is not None and args.limit < 1:
        ap.error("--limit must be at least 1")

    config.load_env()
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                            region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
    runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
    embedder = embed.TitanEmbedder(runtime, config.model("EMBED_MODEL"))

    with db.connect(config.db_conninfo()) as conn:
        started = conn.execute("SELECT now()").fetchone()[0]
        conn.commit()
        try:
            result = embed.run(conn, embedder, args.dimensions, args.token_cap, args.limit)
        finally:
            if conn.info.transaction_status == psycopg.pq.TransactionStatus.INERROR:
                conn.rollback()
            row = conn.execute("SELECT chunks, input_tokens, status FROM embedding_runs "
                               "WHERE started_at >= %s ORDER BY run_id DESC LIMIT 1", (started,)).fetchone()
            if row:
                print(f"Run: {row[0]} chunks, {row[1]:,} tokens, status {row[2]}, "
                      f"cost about USD {row[1] / 1e6 * PRICE_PER_MILLION:.4f}")
            else:
                print("No run row was written (the run stopped before it began).")
        print(result)
        left = len(embed.pending(conn, args.dimensions))
        if left == 0:
            column = f"emb_{args.dimensions}"
            conn.execute(f"CREATE INDEX IF NOT EXISTS chunks_{column}_hnsw ON chunks "
                         f"USING hnsw ({column} vector_cosine_ops)")
            conn.commit()
            print(f"HNSW index on {column} ready")
        else:
            print(f"{left} chunks still without a {args.dimensions} vector")
    return 0


if __name__ == "__main__":
    sys.exit(main())
