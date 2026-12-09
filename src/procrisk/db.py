"""Postgres access: schema, loading filings and chunks.

Loading is safe to re-run and keeps the table in step with the input:
- a new chunk is inserted
- an unchanged chunk keeps its stored vectors
- a chunk whose text changed is updated and its vectors are cleared, so they
  are made again from the new text
- a chunk of a loaded filing that is no longer produced is deleted
Use rebuild=True to empty the tables first (all vectors are then lost).
"""
import os
from pathlib import Path

import psycopg

SCHEMA = Path(__file__).resolve().parents[2] / "db" / "schema.sql"


def connect_timeout() -> int:
    """Seconds per connection attempt, from DB_CONNECT_TIMEOUT (default 5).

    It must be a whole number, 2 or more. psycopg treats 0 or less as its own default of
    130 seconds and raises 1 to 2 (psycopg 3.3.9, conninfo.py), so those values are refused
    with a clear error instead of being changed quietly (PR #40 review).
    """
    raw = os.environ.get("DB_CONNECT_TIMEOUT", "5")
    try:
        value = int(raw)
    except ValueError:
        value = None
    if value is None or value < 2:
        raise ValueError(f"DB_CONNECT_TIMEOUT must be a whole number of seconds, 2 or more (got {raw!r})")
    return value


def connect(conninfo: dict) -> psycopg.Connection:
    """Open a connection with a time limit per attempt (setting DB_CONNECT_TIMEOUT, default 5 s).

    psycopg's own default is 130 seconds per attempt (psycopg 3.3.9). On 26 Nov 2026, while
    Docker Desktop was half-started after a restart, the test run waited more than 5 minutes
    instead of skipping the database tests, most likely through several of those waits (M3 T000).
    The limit covers connection setup only, not queries. A caller's own connect_timeout wins.
    """
    params = dict(conninfo)
    if "connect_timeout" not in params:
        params["connect_timeout"] = connect_timeout()
    return psycopg.connect(**params)


def apply_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA.read_text(encoding="utf-8"))
    conn.commit()


FILING_COLS = ["accession", "ticker", "company", "cik", "fiscal_year", "report_date",
               "filing_date", "url", "sha256", "text"]
CHUNK_COLS = ["chunk_id", "accession", "ticker", "fiscal_year", "seq", "item", "item_title",
              "item_method", "char_start", "char_end", "text"]


def _upsert(conn, table: str, cols: list[str], key: str, rows, clear_on_text_change: bool) -> int:
    updates = [f"{c} = EXCLUDED.{c}" for c in cols if c != key]
    if clear_on_text_change:
        updates += [f"{v} = CASE WHEN {table}.text IS DISTINCT FROM EXCLUDED.text THEN NULL ELSE {table}.{v} END"
                    for v in ("emb_256", "emb_1024")]
    sql = (f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) "
           f"ON CONFLICT ({key}) DO UPDATE SET {', '.join(updates)}")
    data = [tuple(r[c] for c in cols) for r in rows]
    with conn.cursor() as cur:
        cur.executemany(sql, data)
    return len(data)


def load(conn, filings, chunks, rebuild: bool = False) -> dict:
    if rebuild:
        conn.execute("TRUNCATE chunks, filings")
    n_f = _upsert(conn, "filings", FILING_COLS, "accession", filings, False)
    n_c = _upsert(conn, "chunks", CHUNK_COLS, "chunk_id", chunks, True)
    accessions = [f["accession"] for f in filings]
    keep = [c["chunk_id"] for c in chunks]
    removed = conn.execute("DELETE FROM chunks WHERE accession = ANY(%s) AND NOT (chunk_id = ANY(%s))",
                           (accessions, keep)).rowcount
    conn.commit()
    counts = conn.execute("SELECT (SELECT count(*) FROM filings), (SELECT count(*) FROM chunks)").fetchone()
    return {"filings_offered": n_f, "chunks_offered": n_c, "chunks_removed": removed,
            "filings_in_db": counts[0], "chunks_in_db": counts[1]}
