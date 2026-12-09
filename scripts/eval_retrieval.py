"""Retrieval evaluation: Level 1 and Level 2, 256 against 1024 dimensions.

No answer model is called. Each question is embedded with the same embedding
model as the chunks (cached in data/processed/question_vectors.json), then each
configuration retrieves top-k chunks and is scored by whether the evidence
passages are in them (see src/procrisk/evaluate.py).

Two parts:
- "full": every size whose vectors cover all chunks, on the whole corpus.
- "subset": if a size covers only some filings, both sizes are compared on the
  filings that size covers completely, using only the questions whose evidence
  lies in those filings. Small samples: read with care.

Searches are exact (no HNSW index), so the comparison is about the vectors.
Writes eval/results/retrieval_<date>.json (or retrieval_<date>_<tag>.json with
`python scripts/eval_retrieval.py <tag>`) and prints a table.

--test-set uses the test set, loaded through the seal check (D29). Its results file
ends in _test. --m5-set does the same for the M5 set (D65), with results ending in _m5,
--m6-set for the M6 set (M6 task T8), with results ending in _m6, and --m7-set for the M7 set (M7 task 6),
with results ending in _m7. The M7 set opens only after its unseal.
--questions-file <file> --vectors-only only embeds the questions of a development file that have no
vector yet, and runs no retrieval evaluation (task T9). It needs --dry-run, which prints the cost,
or --confirm-cost after the owner's yes.
COSTS MONEY: new question vectors are paid embedding calls.
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import date
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, embed, evaluate, retrieve, testset  # noqa: E402

KS = (5, 10, 20)
CACHE = ROOT / "data" / "processed" / "question_vectors.json"


def vec_key(question: str, dims: int) -> str:
    return f"{dims}:{hashlib.sha256(question.encode()).hexdigest()[:16]}"


def ensure_vectors(questions, dims, embedder, cache) -> int:
    tokens = 0
    for q in questions:
        key = vec_key(q["question"], dims)
        if key not in cache:
            vec, used = embedder.embed(q["question"], dims)
            cache[key] = embed.vector_literal(vec)
            tokens += used
        q[f"vec_{dims}"] = cache[key]
    return tokens


def run_configs(conn, questions, dims_list, aliases, corpus=None) -> dict:
    out = {}
    for level in (1, 2):
        for dims in dims_list:
            per_k = {}
            for k in KS:
                rows = []
                for q in questions:
                    qvec = q[f"vec_{dims}"]
                    if level == 1:
                        got = retrieve.level1(conn, qvec, dims, k, exact=True, corpus=corpus)
                    else:
                        got, _ = retrieve.level2(conn, q["question"], qvec, dims, k, aliases,
                                                 exact=True, corpus=corpus)
                    rows.append({"qid": q["qid"], "qtype": q["qtype"], "score": evaluate.retrieval_score(q, got)})
                per_k[k] = {"summary": evaluate.summarize(rows), "per_question": rows}
            name = f"level{level}_{dims}"
            out[name] = per_k
            line = "  ".join(f"k={k}: " + " ".join(f"{t} {v['mean']:.2f}" for t, v in per_k[k]["summary"].items())
                             for k in KS)
            print(f"  {name:12} {line}")
    return out


def parse_args(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("tag", nargs="?", help="added to the results file name")
    sets = ap.add_mutually_exclusive_group()
    sets.add_argument("--test-set", action="store_true", help="the M2 test set, checked against the seal")
    sets.add_argument("--m5-set", action="store_true", help="the M5 set, checked against its seal")
    sets.add_argument("--m6-set", action="store_true", help="the M6 set, checked against its seal")
    sets.add_argument("--m7-set", action="store_true", help="the M7 set, checked against its seal")
    sets.add_argument("--questions-file", help="with --vectors-only: a JSON lines file of development questions")
    ap.add_argument("--vectors-only", action="store_true",
                    help="only embed the questions of --questions-file that have no vector yet (task T9)")
    ap.add_argument("--dry-run", action="store_true", help="with --vectors-only: the cost estimate only")
    ap.add_argument("--confirm-cost", action="store_true", help="with --vectors-only: embed, after the owner's yes")
    return ap.parse_args(argv)


def missing_vectors(questions, cache: dict, dims_list) -> list:
    """(qid, dims) for every question vector not yet in the cache. Two questions with the same text
    share one vector, so the text counts once, under its first qid (PR #153 review)."""
    out, keys = [], set()
    for q in questions:
        for d in dims_list:
            key = vec_key(q["question"], d)
            if key not in cache and key not in keys:
                keys.add(key)
                out.append((q["qid"], d))
    return out


def vectors_estimate(questions, missing, price_per_million: float) -> tuple:
    """(tokens, USD) for the missing vectors, at about 4 characters a token, rounded up."""
    text = {q["qid"]: q["question"] for q in questions}
    tokens = sum(len(text[qid]) // 4 + 1 for qid, _ in missing)
    return tokens, tokens * price_per_million / 1e6


def vectors_only(args) -> int:
    """Embed only the missing vectors of a question file. COSTS MONEY with --confirm-cost."""
    try:
        questions = testset.load_question_file(args.questions_file, ROOT)
    except ValueError as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
    config.load_env()
    model_id = config.model("EMBED_MODEL")
    price = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"][model_id]
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    missing = missing_vectors(questions, cache, embed.DIMENSIONS)
    tokens, usd = vectors_estimate(questions, missing, price["input_per_million"])
    print(f"{len(missing)} question vectors missing, about {tokens} tokens, about USD {usd:.6f} ({model_id}).")
    if args.dry_run or not missing:
        return 0
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                            region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
    embedder = embed.TitanEmbedder(session.client("bedrock-runtime", config=embed.no_retry_config()), model_id)
    used = 0
    try:
        for d in embed.DIMENSIONS:
            used += ensure_vectors(questions, d, embedder, cache)
    finally:
        CACHE.write_text(json.dumps(cache))
    print(f"Embedded {len(missing)} vectors, {used} tokens, USD {used * price['input_per_million'] / 1e6:.6f}.")
    return 0


def source_text(test_set: bool | str) -> str:
    """The question source written in the results file. The M2 text is kept as it was."""
    return {True: "eval/test_set_seal.json (test set)", "m5": "eval/test_set_m5_seal.json (M5 set)",
            "m6": "eval/test_set_m6_seal.json (M6 set)", "m7": "eval/test_set_m7_seal.json (M7 set)"}.get(test_set, "eval/questions_draft.jsonl")


def results_name(day: str, tag, test_set: bool | str) -> str:
    return f"retrieval_{day}{f'_{tag}' if tag else ''}{testset.SUFFIX.get(test_set, '')}.json"


def main(argv=None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.vectors_only or args.questions_file:
        if not (args.vectors_only and args.questions_file):
            print("Stopped: --questions-file and --vectors-only go together.", file=sys.stderr)
            return 2
        if args.tag:
            print("Stopped: --vectors-only writes no results file, so it takes no tag.", file=sys.stderr)
            return 2
        if args.dry_run == args.confirm_cost:
            print("Stopped: give --dry-run, or --confirm-cost after the owner's yes.", file=sys.stderr)
            return 2
        return vectors_only(args)
    if args.dry_run or args.confirm_cost:
        # The old route has no dry run: it embeds any missing vector at once (PR #153 review).
        print("Stopped: --dry-run and --confirm-cost go only with --vectors-only. The other route embeds "
              "missing question vectors at once (a paid call) and runs the retrieval evaluation.", file=sys.stderr)
        return 2
    args.test_set = testset.which(args)
    config.load_env()
    questions = testset.questions(args.test_set, ROOT)
    source = source_text(args.test_set)
    aliases = json.loads((ROOT / "config" / "companies.json").read_text())["aliases"]
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                            region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
    embedder = embed.TitanEmbedder(session.client("bedrock-runtime", config=embed.no_retry_config()),
                                   config.model("EMBED_MODEL"))
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}

    results = {"date": str(date.today()), "questions": source,
               "n_questions": len(questions), "ks": list(KS), "full": {}, "subset": {}}
    tokens = 0
    try:
        with db.connect(config.db_conninfo()) as conn:
            coverage = {}
            for dims in embed.DIMENSIONS:
                rows = conn.execute(f"SELECT accession, count(*) = count(emb_{dims}) FROM chunks GROUP BY 1").fetchall()
                coverage[dims] = sorted(a for a, complete in rows if complete)
            n_filings = conn.execute("SELECT count(*) FROM filings").fetchone()[0]
            full_dims = [d for d in embed.DIMENSIONS if len(coverage[d]) == n_filings]
            part_dims = [d for d in embed.DIMENSIONS if 0 < len(coverage[d]) < n_filings]

            if full_dims:
                for d in full_dims:
                    tokens += ensure_vectors(questions, d, embedder, cache)
                print(f"Full corpus ({n_filings} filings, {len(questions)} questions):")
                results["full"] = run_configs(conn, questions, full_dims, aliases)

            for d in part_dims:
                corpus = coverage[d]
                sub_q = [q for q in questions if all(e["accession"] in corpus for e in q["evidence"])]
                dims_list = [x for x in embed.DIMENSIONS if set(corpus) <= set(coverage[x])]
                for x in dims_list:
                    tokens += ensure_vectors(sub_q, x, embedder, cache)
                print(f"Subset: the {len(corpus)} filings fully embedded at {d}, {len(sub_q)} questions:")
                results["subset"][str(d)] = {"accessions": corpus, "qids": [q["qid"] for q in sub_q],
                                             "configs": run_configs(conn, sub_q, dims_list, aliases, corpus)}
    finally:
        CACHE.write_text(json.dumps(cache))
        print(f"Question embeddings: {tokens:,} new tokens")
    out = ROOT / "eval" / "results"
    out.mkdir(parents=True, exist_ok=True)
    # Optional tag so a second run on the same day keeps the first file.
    path = out / results_name(str(date.today()), args.tag, args.test_set)
    path.write_text(json.dumps(results, indent=1))
    print("Written", path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
