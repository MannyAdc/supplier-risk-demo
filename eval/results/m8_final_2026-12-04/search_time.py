"""How long today's search takes for a question about one company. Free: no model call, the local database only.

Usage (with the database running):
    python eval/results/m8_final_2026-12-04/search_time.py > eval/results/m8_final_2026-12-04/search_time.txt

It times the search that the product uses (100 candidates, `search_text.level2_text`'s search), with the saved question vectors of the
20 open questions. The new search was timed in server_fit.py, not in the same way: on 40 tuning questions, on a database
limited to 1 GB, and with a trial keyword search in Python. So the two times are only a rough comparison.
"""
import json
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from procrisk import config, db, retrieve  # noqa: E402
from procrisk.agent import wiring  # noqa: E402

config.load_env()
aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
questions = [json.loads(x) for x in (ROOT / "eval" / "questions_m8_tune.jsonl").read_text(encoding="utf-8").splitlines() if x]
vectors = json.loads((ROOT / "data" / "processed" / "question_vectors.json").read_text(encoding="utf-8"))
times = []
with db.connect(config.db_conninfo()) as conn:
    n = conn.execute("SELECT count(*), pg_size_pretty(pg_total_relation_size('chunks')) FROM chunks").fetchone()
    retrieve.level2(conn, questions[0]["question"], vectors[wiring.vector_key(1024, questions[0]["question"])], 1024, 100, aliases, exact=True)
    for _ in range(3):
        for q in questions:
            t = time.perf_counter()
            retrieve.level2(conn, q["question"], vectors[wiring.vector_key(1024, q["question"])], 1024, 100, aliases, exact=True)
            times.append((time.perf_counter() - t) * 1000)
print(f"today's search: {n[0]} pieces, {n[1]} in Postgres with both vector sizes and the indexes")
print(f"one company: median {st.median(times):.0f} ms, max {max(times):.0f} ms, {len(times)} searches")
