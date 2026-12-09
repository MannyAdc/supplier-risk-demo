"""Export what the offline search tuning needs from the database, once (M8 step 2). Reads only, no model call.

Usage (with the database running, `docker compose up -d db`):
    python scripts/m8_export.py

It writes to data/processed/m8_tune/today/ (git-ignored):
- chunks.jsonl, vector_ids.json and vectors.f32: today's chunks and their 1024 numbers (procrisk.searchlab.Corpus)
- questions.json: the tuning questions, about one of the 14 tuning companies only
- question_vectors.json: their vectors, from data/processed/question_vectors.json
- old_search.json: the chunk IDs today's search (Level 2, 8 passages) sends for each question

The tuning questions are the open M8 questions (eval/questions_m8_tune.jsonl), the natural one-company
questions of the M5 and M6 sets (both unsealed), and the old draft questions. Questions about the 6 confirming
companies are left out, so nothing is tuned on them. A missing question vector stops the script: embed it
first with scripts/eval_retrieval.py --questions-file <file> --vectors-only (paid, AGENTS.md rule 6).
"""
import json
import shutil
import sys
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, retrieve, testset  # noqa: E402
from procrisk.agent import wiring  # noqa: E402

CONFIRM = {"AMD", "CAT", "COST", "GOOGL", "INTC", "XOM"}     # the seeded draw (specs/007-search-tuning/plan.md)
OPEN = ROOT / "eval" / "questions_m8_tune.jsonl"
OUT = ROOT / "data" / "processed" / "m8_tune" / "today"
DIMS, K = 1024, 8


def select(sources: dict, tune: list) -> list[dict]:
    """Questions about exactly one tuning company, in the fields searchlab reads."""
    out = []
    for name, questions in sources.items():
        for r in questions:
            tickers = r.get("tickers") or ([r["ticker"]] if r.get("ticker") else [])
            if len(tickers) != 1 or tickers[0] not in tune:
                continue
            if "needs" in r:
                out.append({"qid": r["id"], "qtype": r["answer_kind"], "question": r["question"], "tickers": tickers,
                            "needs": r["needs"], "source": name})
            elif r.get("evidence") and (name == "draft" or r["qtype"] == "level2"):
                out.append({"qid": r["qid"], "qtype": r["qtype"], "question": r["question"], "tickers": tickers,
                            "evidence": r["evidence"], "source": name})
    return out


def write_vectors(rows, folder) -> int:
    """rows of (chunk ID, vector as pgvector text) -> vector_ids.json and vectors.f32."""
    ids = []
    with open(Path(folder) / "vectors.f32", "wb") as f:
        for i, text in rows:
            array("f", json.loads(text)).tofile(f)
            ids.append(i)
    if not ids:
        raise ValueError("no vectors to export")
    (Path(folder) / "vector_ids.json").write_text(json.dumps(ids), encoding="utf-8")
    return len(ids)


def question_vectors(questions, cache: dict, dims: int) -> dict:
    missing = [q["qid"] for q in questions if wiring.vector_key(dims, q["question"]) not in cache]
    if missing:
        raise SystemExit(f"{len(missing)} question vector(s) missing: embed them first (see the top of this file)")
    return {q["qid"]: json.loads(cache[wiring.vector_key(dims, q["question"])]) for q in questions}


def main() -> int:
    config.load_env()
    companies = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))
    tune = [t for t in companies["tickers"] if t not in CONFIRM]
    with open(OPEN, encoding="utf-8") as f:
        opened = [json.loads(line) for line in f if line.strip()]
    questions = select({"draft": testset.questions(False, ROOT), "m5": testset.questions("m5", ROOT),
                        "m6": testset.questions("m6", ROOT), "m8": opened}, tune)
    cache = json.loads((ROOT / "data" / "processed" / "question_vectors.json").read_text(encoding="utf-8"))
    vectors = question_vectors(questions, cache, DIMS)
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "data" / "processed" / "chunks.jsonl", OUT / "chunks.jsonl")
    with db.connect(config.db_conninfo()) as conn:
        with conn.cursor(name="m8_vectors") as cur:                       # row by row, so memory stays small
            cur.execute(f"SELECT chunk_id, emb_{DIMS}::text FROM chunks ORDER BY chunk_id")
            n = write_vectors(cur, OUT)
        old = {}
        for q in questions:
            key = cache[wiring.vector_key(DIMS, q["question"])]
            got, _ = retrieve.level2(conn, q["question"], key, DIMS, K, companies["aliases"], exact=True)
            old[q["qid"]] = [c["chunk_id"] for c in got]
    for name, data in (("questions", questions), ("question_vectors", vectors), ("old_search", old)):
        (OUT / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    print(f"{len(questions)} tuning questions, {n:,} chunk vectors written to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
