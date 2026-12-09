"""Embed chunks with Amazon Titan Text Embeddings V2 on Bedrock and store the vectors.

Safety rules for a run (approved by the owner on 25 Nov 2026):
- The client makes no automatic retries. The first error or throttle stops the run.
- A token cap stops the run before it can spend more than planned.
- Only chunks without a vector are sent, so a stopped run can be started again
  without paying twice.
- Token counts come from the model's own reply and are saved in embedding_runs.
"""
import json
import time

import psycopg

DIMENSIONS = (256, 1024)


class TokenCapReached(RuntimeError):
    pass


def no_retry_config():
    """botocore settings: one attempt only, so a throttle stops the run.

    Read timeout 120 seconds (was 30). On 25 Nov 2026 the test-set Level 1 run stopped twice
    on the 30-second limit while Bedrock was about 3 times slower than that morning (D31).
    """
    from botocore.config import Config
    return Config(retries={"total_max_attempts": 1, "mode": "standard"}, read_timeout=120)


class TitanEmbedder:
    def __init__(self, runtime_client, model_id: str):
        self.client = runtime_client
        self.model_id = model_id

    def embed(self, text: str, dimensions: int) -> tuple[list[float], int]:
        resp = self.client.invoke_model(
            modelId=self.model_id,
            body=json.dumps({"inputText": text, "dimensions": dimensions, "normalize": True}),
            contentType="application/json",
            accept="application/json",
        )
        body = json.loads(resp["body"].read())
        if "inputTextTokenCount" not in body:
            # Without the count the token cap could never fire. Stop instead.
            raise RuntimeError("Model reply has no inputTextTokenCount")
        return body["embedding"], int(body["inputTextTokenCount"])


def vector_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in vec) + "]"


def pending(conn, dimensions: int, limit: int | None = None) -> list[tuple]:
    """Chunks that have no vector yet at this size, with what the header needs."""
    column = _column(dimensions)
    sql = (f"SELECT c.chunk_id, c.item, c.item_title, c.text, f.company, c.fiscal_year "
           f"FROM chunks c JOIN filings f USING (accession) "
           f"WHERE c.{column} IS NULL ORDER BY c.chunk_id")
    if limit is not None:
        sql += f" LIMIT {int(limit)}"
    return conn.execute(sql).fetchall()


def _column(dimensions: int) -> str:
    if dimensions not in DIMENSIONS:
        raise ValueError(f"dimensions must be one of {DIMENSIONS}")
    return f"emb_{dimensions}"


def run(conn, embedder, dimensions: int, token_cap: int, limit: int | None = None,
        commit_every: int = 50, clock=time.monotonic, progress=print) -> dict:
    from .chunking import embed_input

    column = _column(dimensions)
    rows = pending(conn, dimensions, limit)
    run_id = conn.execute(
        "INSERT INTO embedding_runs (model, dimensions) VALUES (%s, %s) RETURNING run_id",
        (embedder.model_id, dimensions)).fetchone()[0]
    conn.commit()
    tokens = done = committed = 0
    status = "finished"
    start = clock()
    try:
        for chunk_id, item, item_title, text, company, fiscal_year in rows:
            if tokens >= token_cap:
                raise TokenCapReached(f"Token cap {token_cap:,} reached after {done} chunks")
            vec, used = embedder.embed(
                embed_input({"item": item, "item_title": item_title, "text": text},
                            company, fiscal_year), dimensions)
            tokens += used          # counted as soon as the call is billed
            if len(vec) != dimensions:
                raise RuntimeError(f"Expected {dimensions} numbers, got {len(vec)} for {chunk_id}")
            conn.execute(f"UPDATE chunks SET {column} = %s::vector WHERE chunk_id = %s",
                         (vector_literal(vec), chunk_id))
            done += 1
            if done % commit_every == 0:
                _save(conn, run_id, done, tokens, "running")
                committed = done
                progress(f"{done}/{len(rows)} chunks, {tokens:,} tokens, {clock() - start:.0f} s")
    except BaseException as exc:
        status = f"stopped: {type(exc).__name__}"
        raise
    finally:
        if conn.info.transaction_status == psycopg.pq.TransactionStatus.INERROR:
            # A failed UPDATE aborted the transaction: vectors since the last
            # commit are lost (their tokens are still counted), but the run
            # status must still be saved.
            conn.rollback()
            done = committed
        _save(conn, run_id, done, tokens, status, finished=True)
    return {"run_id": run_id, "chunks": done, "input_tokens": tokens,
            "seconds": round(clock() - start, 1), "pending_before": len(rows)}


def _save(conn, run_id, done, tokens, status, finished=False):
    conn.execute(
        "UPDATE embedding_runs SET chunks = %s, input_tokens = %s, status = %s"
        + (", finished_at = now()" if finished else "") + " WHERE run_id = %s",
        (done, tokens, status, run_id))
    conn.commit()
