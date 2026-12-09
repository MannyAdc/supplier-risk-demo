"""Database tests run against the local Docker Postgres, in a throwaway schema.

They are skipped when the database is not reachable.
"""
import io
import json
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk import config, db, embed  # noqa: E402

psycopg = pytest.importorskip("psycopg")


@pytest.fixture
def conn():
    config.load_env()
    try:
        c = db.connect(config.db_conninfo())
    except Exception as exc:  # no database, or no password set
        pytest.skip(f"database not reachable: {type(exc).__name__}")
    schema = "test_" + uuid.uuid4().hex[:8]
    c.execute(f"CREATE SCHEMA {schema}")
    c.execute(f"SET search_path TO {schema}, public")
    c.commit()
    try:
        db.apply_schema(c)
        yield c
    finally:
        c.rollback()
        c.execute(f"DROP SCHEMA {schema} CASCADE")
        c.commit()
        c.close()


def filing(acc="0000000001-25-000001", ticker="TST"):
    return {"accession": acc, "ticker": ticker, "company": "Test Co", "cik": 1,
            "fiscal_year": 2025, "report_date": "2025-12-31", "filing_date": "2026-02-01",
            "url": "https://example.test", "sha256": "0" * 64, "text": "Alpha risk.\nBeta growth."}


def chunk(seq, acc="0000000001-25-000001", text="Alpha risk."):
    return {"chunk_id": f"{acc}:{seq:05d}", "accession": acc, "ticker": "TST", "fiscal_year": 2025,
            "seq": seq, "item": "1A", "item_title": "Risk Factors", "item_method": "headings",
            "char_start": 0, "char_end": len(text), "text": text}


def test_load_is_idempotent_and_builds_tsvector(conn):
    r1 = db.load(conn, [filing()], [chunk(0), chunk(1, text="Beta growth.")])
    r2 = db.load(conn, [filing()], [chunk(0), chunk(1, text="Beta growth.")])
    assert r1["chunks_in_db"] == r2["chunks_in_db"] == 2
    hit = conn.execute("SELECT chunk_id FROM chunks WHERE tsv @@ plainto_tsquery('english', 'risks')").fetchall()
    assert [h[0] for h in hit] == ["0000000001-25-000001:00000"]


def test_keyword_ties_do_not_depend_on_storage_order(conn):
    from procrisk import retrieve
    db.load(conn, [filing()], [chunk(i, text="Alpha risk.") for i in range(6)])
    first = [c["chunk_id"] for c in retrieve.keyword_search(conn, "alpha", 3, retrieve.Filters([], []))]
    # Rewrite the low ids so they move to the end of the table's storage.
    conn.execute("UPDATE chunks SET emb_256 = NULL WHERE seq < 3")
    again = [c["chunk_id"] for c in retrieve.keyword_search(conn, "alpha", 3, retrieve.Filters([], []))]
    assert first == again == [chunk(i)["chunk_id"] for i in range(3)]


class FakeBody(io.BytesIO):
    pass


class FakeRuntime:
    def __init__(self, fail_on=None):
        self.calls = []
        self.fail_on = fail_on

    def invoke_model(self, modelId, body, contentType, accept):
        req = json.loads(body)
        self.calls.append(req)
        if self.fail_on is not None and len(self.calls) == self.fail_on:
            raise RuntimeError("ThrottlingException")
        dims = req["dimensions"]
        vec = [0.0] * dims
        vec[len(self.calls) % dims] = 1.0
        return {"body": FakeBody(json.dumps({"embedding": vec, "inputTextTokenCount": 10}).encode())}


def test_embed_run_stores_vectors_counts_tokens_and_resumes(conn):
    db.load(conn, [filing()], [chunk(i) for i in range(5)])
    rt = FakeRuntime(fail_on=4)
    e = embed.TitanEmbedder(rt, "fake-model")
    with pytest.raises(RuntimeError):
        embed.run(conn, e, 256, token_cap=10_000, commit_every=1, progress=lambda m: None)
    assert conn.execute("SELECT count(*) FROM chunks WHERE emb_256 IS NOT NULL").fetchone()[0] == 3
    status = conn.execute("SELECT status, input_tokens FROM embedding_runs ORDER BY run_id DESC").fetchone()
    assert status[0].startswith("stopped") and status[1] == 30
    # Header is sent to the model, chunk text stays clean in the table.
    assert rt.calls[0]["inputText"].startswith("Test Co | 10-K fiscal year 2025 | Item 1A")
    rt2 = FakeRuntime()
    out = embed.run(conn, embed.TitanEmbedder(rt2, "fake-model"), 256, token_cap=10_000,
                    progress=lambda m: None)
    assert out["chunks"] == 2 and len(rt2.calls) == 2     # only the missing ones
    assert conn.execute("SELECT count(*) FROM chunks WHERE emb_256 IS NULL").fetchone()[0] == 0


def test_token_cap_stops_run(conn):
    db.load(conn, [filing()], [chunk(i) for i in range(5)])
    with pytest.raises(embed.TokenCapReached):
        embed.run(conn, embed.TitanEmbedder(FakeRuntime(), "m"), 1024, token_cap=20,
                  progress=lambda m: None)
    assert conn.execute("SELECT count(*) FROM chunks WHERE emb_1024 IS NOT NULL").fetchone()[0] == 2


def test_retry_config_allows_one_attempt_only():
    import boto3
    client = boto3.client("bedrock-runtime", region_name="ap-southeast-2",
                          aws_access_key_id="x", aws_secret_access_key="x",
                          config=embed.no_retry_config())
    assert client.meta.config.retries["total_max_attempts"] == 1


class NoCount(FakeRuntime):
    def invoke_model(self, **kw):
        return {"body": FakeBody(json.dumps({"embedding": [0.0] * 256}).encode())}


def test_missing_token_count_stops_run(conn):
    db.load(conn, [filing()], [chunk(0)])
    with pytest.raises(RuntimeError, match="inputTextTokenCount"):
        embed.run(conn, embed.TitanEmbedder(NoCount(), "m"), 256, token_cap=100, progress=lambda m: None)


def test_database_error_still_saves_run_status(conn):
    db.load(conn, [filing()], [chunk(i) for i in range(3)])

    class BadVector(FakeRuntime):
        def invoke_model(self, **kw):
            return {"body": FakeBody(json.dumps({"embedding": [float("nan")] * 256,
                                                 "inputTextTokenCount": 7}).encode())}
    with pytest.raises(psycopg.Error):
        embed.run(conn, embed.TitanEmbedder(BadVector(), "m"), 256, token_cap=100, progress=lambda m: None)
    status, tokens = conn.execute("SELECT status, input_tokens FROM embedding_runs ORDER BY run_id DESC").fetchone()
    assert status.startswith("stopped") and tokens == 7


def test_reload_updates_changed_chunks_and_removes_missing(conn):
    db.load(conn, [filing()], [chunk(0), chunk(1, text="Beta growth.")])
    conn.execute("UPDATE chunks SET emb_256 = %s::vector", ("[" + ",".join(["0.1"] * 256) + "]",))
    conn.commit()
    db.load(conn, [filing()], [chunk(0), chunk(1, text="Beta growth changed.")])   # chunk 1 changed
    rows = dict(conn.execute("SELECT seq, emb_256 IS NOT NULL FROM chunks").fetchall())
    assert rows == {0: True, 1: False}          # unchanged keeps its vector, changed loses it
    db.load(conn, [filing()], [chunk(0)])       # chunk 1 no longer produced
    assert conn.execute("SELECT count(*) FROM chunks").fetchone()[0] == 1


def test_wrong_dimension_refused():
    with pytest.raises(ValueError):
        embed._column(512)
