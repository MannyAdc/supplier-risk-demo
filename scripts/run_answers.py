"""Run an answer level over the question set and log every reply. COSTS MONEY.

Usage:
    python scripts/run_answers.py --level 1 --dry-run          # token estimate only, no calls
    python scripts/run_answers.py --level 1 --confirm-cost     # real run

A real run needs --confirm-cost, which is given only after the model's price has
been read on the official AWS page and the cost table has been approved.
The model comes from the ANSWER_MODEL setting (or SECOND_MODEL with --second).
No automatic retries: the first error stops the run. --max-calls caps the run.
Logs go to eval/runs/<time>_level<N>_<model>.jsonl.

--test-set runs on the test set instead of the 148 development questions (M2, task T020).
It takes no path: the seal file names the test file, and the run stops unless the seal says
"unsealed" and the file's SHA-256 and question count match the seal. Its logs end in _test.
--m5-set does the same for the M5 natural-wording set (M5 task S7a). Its logs end in _m5, and
a Level 3 log names the router for the M5 set, and for any set when the AI router runs
(_keyword or _ai).

Before any Level 3 model call it checks the filings table against data/filing_list.json. It
stops before a question whose call cap could pass --max-calls, and when the run's
spending reaches USD 3 (RUN_CAP_USD). Its dry run makes real searches (free) and prints
a cost estimate per path.
"""
import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import answer, config, db, embed, retrieve, search_text, testset  # noqa: E402
from procrisk.quotecheck import check_quote  # noqa: E402


RUN_CAP_USD = 3.0   # owner's decision for Level 3 runs (spec FR-008)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", type=int, choices=(0, 1, 2, 3), required=True)
    ap.add_argument("--dims", type=int, choices=embed.DIMENSIONS, default=1024)
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--max-calls", type=int, default=150)
    ap.add_argument("--only", help="regex on question ids, e.g. '^B-'")
    ap.add_argument("--second", action="store_true", help="use SECOND_MODEL")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--confirm-cost", action="store_true")
    sets = ap.add_mutually_exclusive_group()
    sets.add_argument("--test-set", action="store_true", help="the unsealed M2 test set, checked against the seal")
    sets.add_argument("--m5-set", action="store_true", help="the unsealed M5 set, checked against its seal")
    ap.add_argument("--router", choices=("keyword", "ai"), default="keyword",
                    help="Level 3 only: the keyword router (default) or the AI router (M5)")
    return ap


def load_questions(test_set: bool | str, root: Path = ROOT) -> list[dict]:
    if test_set:
        return testset.load(root, test_set)
    return [json.loads(line) for line in open(root / "eval" / "questions_draft.jsonl", encoding="utf-8")]


def router_tag(test_set: bool | str, router: str) -> str | None:
    """The router named in a Level 3 log name: always for the M5 set, and for any set when the AI
    router runs. Keyword logs of the development and M2 sets keep their old names."""
    return router if (test_set == "m5" or router == "ai") else None


def quote_filings(q: dict, chunks: list, texts: dict, ticker_of: dict) -> dict:
    """The filings a Level 0 to 2 reply's quotes are checked against. A reply with chunks, or a
    question whose answer is a set of companies (M2 type D, any M5 set answer), uses every filing.
    Otherwise, the filings of the companies the question is about."""
    if chunks or q["qtype"] == "D" or q.get("answer_kind") == "set":
        return texts
    return {a: t for a, t in texts.items() if ticker_of[a] in q["tickers"]}


def log_name(stamp: str, level: int, model_id: str, test_set: bool | str, router: str | None = None) -> str:
    """The run log's name. It ends in the set's suffix (testset.SUFFIX). It names the router when
    `router` is given (see router_tag), so the keyword and AI runs cannot be mixed up."""
    safe_model = re.sub(r"[^A-Za-z0-9.-]", "_", model_id)
    who = f"_{router}" if router else ""
    return f"{stamp}_level{level}_{safe_model}{who}{testset.SUFFIX.get(test_set, '')}.jsonl"


def main() -> int:
    ap = build_parser()
    args = ap.parse_args()
    if not (args.dry_run or args.confirm_cost):
        ap.error("give --dry-run, or --confirm-cost after the cost table is approved")

    config.load_env()
    try:
        questions = load_questions(testset.which(args))
    except testset.SealError as e:
        ap.error(str(e))
    if args.only:
        questions = [q for q in questions if re.search(args.only, q["qid"])]
    aliases = json.loads((ROOT / "config" / "companies.json").read_text())["aliases"]
    vec_path = ROOT / "data" / "processed" / "question_vectors.json"
    if args.level > 0 and not vec_path.exists():
        ap.error("question vectors missing: run scripts/eval_retrieval.py first")
    vectors = json.loads(vec_path.read_text()) if vec_path.exists() else {}
    model_id = config.model("SECOND_MODEL" if args.second else "ANSWER_MODEL")
    if args.level == 3:
        return run_level3_set(ap, args, questions, aliases, vectors, model_id)

    runtime = None
    if not args.dry_run:
        import boto3
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                                region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())

    import hashlib
    with db.connect(config.db_conninfo()) as conn:
        rows = conn.execute("SELECT accession, ticker, text FROM filings").fetchall()
        texts = {a: t for a, _, t in rows}
        ticker_of = {a: tk for a, tk, _ in rows}
        out_dir = ROOT / "eval" / "runs"
        out_dir.mkdir(parents=True, exist_ok=True)
        log_path = out_dir / log_name(datetime.now().strftime("%Y%m%d_%H%M"), args.level, model_id, testset.which(args))
        est_in = calls = tok_in = tok_out = 0
        log = None if args.dry_run else open(log_path, "w", encoding="utf-8")
        try:
            for q in questions:
                if calls >= args.max_calls:
                    print(f"Stopped at --max-calls {args.max_calls}")
                    break
                chunks, filters = [], None
                if args.level > 0:
                    key = f"{args.dims}:{hashlib.sha256(q['question'].encode()).hexdigest()[:16]}"
                    if key not in vectors:
                        ap.error(f"no {args.dims} vector for {q['qid']}: run scripts/eval_retrieval.py first")
                    qvec = vectors[key]
                    # Exact search, the same as eval_retrieval.py: with the HNSW
                    # index, pgvector filters after the approximate scan and a
                    # one-filing filter can leave almost no vector rows.
                    if args.level == 1:
                        chunks = retrieve.level1(conn, qvec, args.dims, args.k, exact=True)
                    else:
                        chunks, filters = search_text.level2_text(conn, q["question"], qvec, args.dims, args.k,
                                                                  aliases, exact=True)
                prompt = answer.build_prompt(q["question"], chunks)
                est_in += (len(answer.SYSTEM) + len(prompt)) // 4
                if args.dry_run:
                    calls += 1
                    continue
                t0 = time.monotonic()
                res = answer.call_model(runtime, model_id, prompt)
                calls += 1
                tok_in += res["input_tokens"]
                tok_out += res["output_tokens"]
                reply = answer.parse_reply(res["text"])
                # Level 0 cites no chunk: its quotes are checked against the
                # filings of the companies the question is about (quote_filings).
                rel_texts = quote_filings(q, chunks, texts, ticker_of)
                quotes = answer.check_quotes(reply, {c["chunk_id"]: c for c in chunks}, rel_texts, check_quote)
                log.write(json.dumps({
                    "qid": q["qid"], "qtype": q["qtype"], "level": args.level, "model": model_id,
                    "dims": args.dims if args.level else None, "k": args.k if args.level else None,
                    "one_company_text": search_text.LIMIT if args.level == 2 else None,
                    "filters": filters.__dict__ if filters else None,
                    "retrieved": [c["chunk_id"] for c in chunks], "reply": reply, "raw": res["text"],
                    "quotes": quotes, "input_tokens": res["input_tokens"],
                    "output_tokens": res["output_tokens"], "seconds": round(time.monotonic() - t0, 2),
                }) + "\n")
                log.flush()
        finally:
            if log:
                log.close()
    if args.dry_run:
        print(f"Dry run: {calls} calls, about {est_in:,} input tokens "
              f"(characters / 4), plus up to 800 output tokens each")
    else:
        print(f"Calls {calls}, input tokens {tok_in:,}, output tokens {tok_out:,}. Log: {log_path.relative_to(ROOT)}")
    return 0


def route_cap_for(router_name: str, aliases: dict, filings: list):
    """The calls a question may use, checked before it starts (--max-calls).

    The keyword router knows the path for free. The AI router does not, so every question
    counts at the worst case: the many-companies cap plus the router call (M5 research R5)."""
    from procrisk.agent import router
    from procrisk.agent.budget import CALL_CAPS, ROUTER_CALL_CAP
    if router_name == "ai":
        return lambda text: CALL_CAPS["many"] + ROUTER_CALL_CAP
    return lambda text: router.route(text, aliases, filings).call_cap


def run_level3_set(ap, args, questions, aliases, vectors, model_id) -> int:
    """Level 3 over the development or test questions. Only qid, qtype and the text reach Level 3 (FR-011)."""
    from procrisk.agent import nodes, router, wiring
    from procrisk.agent.budget import RunBudget, load_prices

    missing = [q["qid"] for q in questions if wiring.vector_key(args.dims, q["question"]) not in vectors]
    if missing:
        ap.error(f"no {args.dims} vector for {', '.join(missing[:5])}: run scripts/eval_retrieval.py first")

    def vector_for(text):
        return vectors[wiring.vector_key(args.dims, text)]

    listed = json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))
    with db.connect(config.db_conninfo()) as conn:
        filings = router.load_filings(conn)
        problems = wiring.check_filings(filings, listed)
        if problems:
            print("Stopped before any model call: the filings table does not match data/filing_list.json.")
            for p in problems:
                print(f"  {p}")
            return 1
        texts = dict(conn.execute("SELECT accession, text FROM filings").fetchall())

        if args.dry_run:
            def level2_prompt(text):
                chunks, _ = search_text.level2_text(conn, text, vector_for(text), args.dims, args.k, aliases, exact=True)
                return answer.build_prompt(text, chunks)

            totals = {}
            for q in questions:
                search = nodes.make_search(conn, vector_for(q["question"]), args.dims, args.k, aliases)
                e = wiring.estimate_question(q["question"], aliases, filings, search, level2_prompt,
                                             router_name=args.router)
                t = totals.setdefault(e["path"], {"questions": 0})
                t["questions"] += 1
                for key in ("first_calls", "max_calls", "first_input_tokens", "max_input_tokens",
                            "first_output_tokens", "max_output_tokens"):
                    t[key] = t.get(key, 0) + e[key]
            print_level3_estimate(totals, load_prices()[model_id], model_id, args.max_calls)
            return 0

        import boto3
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                                region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
        budget = RunBudget(RUN_CAP_USD)
        # An evaluation run: a router call error stops the run (AGENTS.md rule 6, M5 research R3).
        deps = wiring.build_deps(conn, vector_for, args.dims, args.k, aliases, filings, texts, runtime, model_id,
                                 budget, router_name=args.router, on_error="raise")
        out_dir = ROOT / "eval" / "runs"
        out_dir.mkdir(parents=True, exist_ok=True)
        which = testset.which(args)
        log_path = out_dir / log_name(datetime.now().strftime("%Y%m%d_%H%M"), 3, model_id, which,
                                      router=router_tag(which, args.router))
        with open(log_path, "w", encoding="utf-8") as log:
            def write(line):
                log.write(line)
                log.flush()

            status, calls, note = wiring.run_questions(
                questions, deps, route_cap_for(args.router, aliases, filings), args.max_calls,
                write, model_id, args.dims, args.k)
    if note:
        print(note[0].upper() + note[1:])
    print(f"Level 3: {calls} model calls, spent USD {budget.spent_usd:.4f} (cap USD {RUN_CAP_USD:.2f}). "
          f"Exit code {status}. Log: {log_path.relative_to(ROOT)}")
    return status


def print_level3_estimate(totals: dict, price: dict, model_id: str, max_calls: int) -> None:
    from procrisk.agent import wiring
    rows, total = wiring.estimate_table(totals, price)
    print(f"Level 3 dry run: no model calls. Model {model_id}, USD {price['input_per_million']} per million "
          f"input tokens and USD {price['output_per_million']} per million output tokens.")
    print("Output tokens are at the limit per call. Input tokens are an estimate (characters / 4).")
    if "ai_range" in totals:
        print("AI router: the path is not known without a paid call, so ai_range gives the low end (every "
              "question on the Level 2 path) and the high end (every question on the many-companies path).")
    print(f"{'path':10} {'questions':>9} {'calls':>7} {'max calls':>9} {'USD first pass':>14} {'USD at caps':>11}")
    for r in rows + [total]:
        print(f"{r['path']:10} {r['questions']:>9} {r['first_calls']:>7} {r['max_calls']:>9} "
              f"{r['usd_first']:>14.4f} {r['usd_max']:>11.4f}")
    if total["max_calls"] > max_calls:
        print(f"Note: --max-calls {max_calls} is below the {total['max_calls']} calls at the caps, "
              "so a real run could stop early.")


if __name__ == "__main__":
    sys.exit(main())
