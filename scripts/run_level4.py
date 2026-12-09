"""Run Level 4 over a question set and log every reply. COSTS MONEY (M6 task T6a, D79).

Usage:
    python scripts/run_level4.py --dry-run            # token estimate only, no calls (free)
    python scripts/run_level4.py --confirm-cost       # real run

A real run needs --confirm-cost, which is given only after the owner's yes on the dry run's cost
table (AGENTS.md rule 6). The model comes from the ANSWER_MODEL setting. No automatic retries: the
first error stops the run. Every question counts at its worst case before it starts (the new path's
cap of 50 calls plus the router's one, ROUTE_CAP), and the run stops before a question that could
pass --max-calls, or when its spending reaches USD 3 (RUN_CAP_USD). Logs go to
eval/runs/<time>_level4_<model>[set].jsonl.

This is a new script, so that Level 3's run script (scripts/run_answers.py) did not change for the M6
runs. It shares that script's question loading, log names and run cap.
--test-set and --m5-set load the unsealed M2 and M5 sets through their seal checks. --m6-set loads
the M6 set the same way (M6 task T8), and its logs end in _m6. --questions-file runs a file of
development questions instead (task T9, for example eval/questions_m6_dev.jsonl), and its log name
ends in that file's stem. Its questions need vectors first: scripts/eval_retrieval.py
--questions-file <file> --vectors-only.

LEVEL4_JUDGE picks the judge (M7 task 3, D93): "m7" (the default since M7 passed, D128: the one-filing judge
note and the M7 quote check) or "m6" (the judge and quote check of M6). The run prints it, and each log line
records it.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from procrisk import answer, config, db, embed, search_text, testset  # noqa: E402
from procrisk.agent import budget as _budget, router4 as _router4  # noqa: E402
from run_answers import RUN_CAP_USD, load_questions  # noqa: E402
from run_answers import log_name as _log_name  # noqa: E402

# The largest call cap of any Level 4 path, plus the router's one call (51 today).
ROUTE_CAP = max(max(_budget.CALL_CAPS.values()), _router4.CALL_CAP_MANY_TWO_YEARS) + _budget.ROUTER_CALL_CAP
# Enough for a set of 48 questions at the worst case each. The money limits still hold: USD 0.25 a
# question and USD 3 a run (D79).
MAX_CALLS_DEFAULT = 48 * ROUTE_CAP


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dims", type=int, choices=embed.DIMENSIONS, default=1024)
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--max-calls", type=int, default=MAX_CALLS_DEFAULT)
    ap.add_argument("--only", help="regex on question ids, e.g. '^D-'")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--confirm-cost", action="store_true")
    sets = ap.add_mutually_exclusive_group()
    sets.add_argument("--test-set", action="store_true", help="the unsealed M2 test set, checked against the seal")
    sets.add_argument("--m5-set", action="store_true", help="the unsealed M5 set, checked against its seal")
    sets.add_argument("--m6-set", action="store_true", help="the unsealed M6 set, checked against its seal")
    sets.add_argument("--questions-file", help="a JSON lines file of development questions (task T9)")
    return ap


def log_name(stamp: str, model_id: str, test_set, questions_file=None) -> str:
    """The set's log name, or for a question file the name ending in that file's stem. A stem that
    ends like a set's log (_test, _m5, _m6) or holds other signs is refused, so a development log can
    never pass as a set's log in the scoring tools (PR #153 review)."""
    name = _log_name(stamp, 4, model_id, test_set)
    if not questions_file:
        return name
    stem = Path(questions_file).stem
    if not re.fullmatch(r"[A-Za-z0-9.-]+(_[A-Za-z0-9.-]+)*", stem) or stem.endswith(tuple(testset.SUFFIX.values())):
        raise ValueError(f"{questions_file}: its stem cannot be used in a log name (rename the file)")
    return name.replace(".jsonl", f"_{stem}.jsonl")


def load_file_questions(path) -> list[dict]:
    """Development questions from a file (testset.load_question_file). They have no key, because a
    development run decides nothing."""
    return testset.load_question_file(path, ROOT)


def main(argv=None) -> int:
    from procrisk.agent import nodes, router, wiring, wiring4
    from procrisk.agent.budget import RunBudget, load_prices

    ap = build_parser()
    args = ap.parse_args(argv)
    if not (args.dry_run or args.confirm_cost):
        ap.error("give --dry-run, or --confirm-cost after the cost table is approved")
    config.load_env()
    which = testset.which(args)
    try:
        questions = load_file_questions(args.questions_file) if args.questions_file else load_questions(which)
        log_name("check", "model", which, questions_file=args.questions_file)    # a bad stem stops here
    except (testset.SealError, ValueError) as e:
        ap.error(str(e))
    if args.only:
        questions = [q for q in questions if re.search(args.only, q["qid"])]
    aliases = json.loads((ROOT / "config" / "companies.json").read_text())["aliases"]
    vec_path = ROOT / "data" / "processed" / "question_vectors.json"
    if not vec_path.exists():
        ap.error("question vectors missing: run scripts/eval_retrieval.py first")
    vectors = json.loads(vec_path.read_text())
    missing = [q["qid"] for q in questions if wiring.vector_key(args.dims, q["question"]) not in vectors]
    if missing:
        ap.error(f"no {args.dims} vector for {', '.join(missing[:5])}: run scripts/eval_retrieval.py first")
    model_id = config.model("ANSWER_MODEL")
    try:
        judge = wiring4.level4_judge()     # LEVEL4_JUDGE: "m7" (default, D128) or "m6" (M6's judge, D93)
    except ValueError as e:
        ap.error(str(e))
    print(f"Level 4 judge: {judge}")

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
                e = wiring4.estimate4(q["question"], aliases, filings, search, level2_prompt, k=args.k)
                t = totals.setdefault(e["path"], {"questions": 0})
                t["questions"] += 1
                for key in ("first_calls", "max_calls", "first_input_tokens", "max_input_tokens",
                            "first_output_tokens", "max_output_tokens"):
                    t[key] = t.get(key, 0) + e[key]
            print_estimate(wiring4.estimate_table4(totals, load_prices()[model_id]), load_prices()[model_id],
                           model_id, args.max_calls)
            return 0

        import boto3
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                                region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
        budget = RunBudget(RUN_CAP_USD)

        # An evaluation run: a router call error stops the run, and so does the run cap. Each question
        # also gets the API's limit of USD 0.25 with the graceful stop, so the run measures what a
        # visitor gets (SC-004, FR-005, D79).
        def deps():
            return wiring4.build_deps4(conn, vector_for, args.dims, args.k, aliases, filings, texts, runtime,
                                       model_id, wiring4.QuestionBudget(budget, wiring4.QUESTION_CAP_USD),
                                       on_error="raise", cost_stop=wiring4.run_cost_stop, judge=judge)
        out_dir = ROOT / "eval" / "runs"
        out_dir.mkdir(parents=True, exist_ok=True)
        log_path = out_dir / log_name(datetime.now().strftime("%Y%m%d_%H%M"), model_id, which,
                                      questions_file=args.questions_file)
        with open(log_path, "w", encoding="utf-8") as log:
            def write(line):
                log.write(line)
                log.flush()

            status, calls, note = wiring4.run_questions4(questions, deps, ROUTE_CAP, args.max_calls, write,
                                                         model_id, args.dims, args.k)
    if note:
        print(note[0].upper() + note[1:])
    print(f"Level 4: {calls} model calls, spent USD {budget.spent_usd:.4f} (cap USD {RUN_CAP_USD:.2f}). "
          f"Exit code {status}. Log: {log_path.relative_to(ROOT)}")
    return status


def print_estimate(table, price: dict, model_id: str, max_calls: int) -> None:
    rows, total = table
    print(f"Level 4 dry run: no model calls. Model {model_id}, USD {price['input_per_million']} per million "
          f"input tokens and USD {price['output_per_million']} per million output tokens.")
    print("Output tokens are at the limit per call. Input tokens are an estimate (characters / 4).")
    print("The path is not known without the router's paid call. The low end is every question on the "
          "Level 2 path: it is not a floor, and a 'which companies' question likely costs far more. The high "
          "end is every question at the largest call cap (50), with every judge call seeing k chunks and 4 term "
          "hits of the largest chunk size: a worst case before the question limit.")
    print(f"{'path':13} {'questions':>9} {'calls':>7} {'max calls':>9} {'USD low':>10} {'USD high':>10}")
    for r in rows + [total]:
        print(f"{r['path']:13} {r['questions']:>9} {r['first_calls']:>7} {r['max_calls']:>9} "
              f"{r['usd_first']:>10.4f} {r['usd_max']:>10.4f}")
    capped = total["questions"] * 0.25
    print(f"Each question is capped at USD 0.25, and its judging stops gracefully there (D78, D79). So the run "
          f"spends at most USD {min(capped, total['usd_max']):.4f}, before the run cap of USD {RUN_CAP_USD:.2f}.")
    if total["max_calls"] > max_calls:
        print(f"Note: --max-calls {max_calls} is below the {total['max_calls']} calls at the high end, "
              "so a real run could stop early.")


if __name__ == "__main__":
    sys.exit(main())
