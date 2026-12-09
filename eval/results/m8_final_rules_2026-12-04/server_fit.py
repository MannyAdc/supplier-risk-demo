"""Free: does the new search fit a 2 GB server? Loads all pieces of the 40 reports into a Postgres limited to 1 GB.

Usage (a throwaway container on this computer, removed at the end):
    docker run -d --rm --name m8mem --memory=1g --memory-swap=1g --cpus=2 -e POSTGRES_PASSWORD=local -p 127.0.0.1:5499:5432 pgvector/pgvector:pg18
    python eval/results/m8_final_rules_2026-12-04/server_fit.py --load
    docker stop m8mem
"""
import json
import random
import statistics as st
import subprocess
import sys
import time
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import m8_answers as a  # noqa: E402
from procrisk import retrieve  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402

DSN = "host=127.0.0.1 port=5499 user=postgres password=local dbname=postgres"
M8 = a.paid.M8
FOLDERS = {"today": ["today"], "tables": ["tables", "tables_confirm"], "p500": ["p500", "p500_confirm"]}


def mem():
    out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", "m8mem"], capture_output=True, text=True).stdout.strip()
    return out


def q(conn, sql, *args):
    t = time.perf_counter()
    rows = conn.execute(sql, args or None).fetchall()
    return rows, (time.perf_counter() - t) * 1000


for _ in range(60):
    try:
        conn = psycopg.connect(DSN, autocommit=True)
        break
    except psycopg.OperationalError:
        time.sleep(1)
if "--load" in sys.argv:
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.execute("DROP TABLE IF EXISTS chunks")
    conn.execute("CREATE TABLE chunks (id text, version text, accession text, ticker text, fiscal_year int, item text, char_start int, char_end int, text text, emb vector(1024))")
    n, t0 = 0, time.time()
    for version, folders in FOLDERS.items():
        c = lab.Corpus.read(*[M8 / f for f in folders])
        with conn.cursor() as cur, cur.copy("COPY chunks FROM STDIN") as copy:
            for i, r in c.by_id.items():
                copy.write_row((i, version, r["accession"], r["ticker"], r["fiscal_year"], r["item"], r["char_start"], r["char_end"], r["text"],
                                "[" + ",".join(f"{x:.6g}" for x in c.vectors[i]) + "]"))
                n += 1
        del c
        print(version, "loaded,", n, "rows so far", round(time.time() - t0), "s", mem(), flush=True)
    conn.execute("CREATE INDEX ON chunks (ticker, fiscal_year)")
    conn.execute("VACUUM ANALYZE chunks")
size = q(conn, "SELECT pg_size_pretty(pg_total_relation_size('chunks')), pg_size_pretty(pg_database_size(current_database())), count(*) FROM chunks")[0][0]
print("table", size, "memory now", mem())

vec = json.loads((M8 / "today" / "question_vectors.json").read_text(encoding="utf-8"))
qs = list(a.paid.Search.tuning().questions.values())
random.Random(3).shuffle(qs)
one, rank_ms, bm = [], [], []
for x in qs[:40]:
    f = retrieve.extract_filters(x["question"], a.ALIASES)
    where = "ticker = ANY(%s)" + (" AND fiscal_year = ANY(%s)" if f.fiscal_years else "")
    args = [f.tickers] + ([f.fiscal_years] if f.fiscal_years else [])
    v = "[" + ",".join(f"{n:.6g}" for n in vec[x["qid"]]) + "]"
    ms = 0.0
    for version in FOLDERS:                                                      # the three versions are searched one by one
        rows, t = q(conn, f"SELECT id, text FROM chunks WHERE version = %s AND {where} ORDER BY emb <=> %s::vector LIMIT 200", version, *args, v)
        ms += t
    one.append(ms)
    rows, t = q(conn, f"SELECT id, text FROM chunks WHERE {where}", *args)        # the texts for the keyword search
    t0 = time.perf_counter()
    lab.bm25({i: s for i, s in rows}, x["question"])
    bm.append(t + (time.perf_counter() - t0) * 1000)
print(f"one company, vector search over 3 versions: median {st.median(one):.0f} ms, max {max(one):.0f} ms")
print(f"one company, texts and keyword search: median {st.median(bm):.0f} ms, max {max(bm):.0f} ms")
allv = []
for x in qs[:5]:
    v = "[" + ",".join(f"{n:.6g}" for n in vec[x["qid"]]) + "]"
    allv.append(q(conn, "SELECT id FROM chunks ORDER BY emb <=> %s::vector LIMIT 200", v)[1])
print(f"no company named, vector search over everything: median {st.median(allv):.0f} ms, max {max(allv):.0f} ms")
print("memory at the end", mem())
