"""Grade the choice answers of a run log with the hybrid grader (M5 task S7d, D66). COSTS MONEY.

Usage:
    python scripts/grade_choices.py eval/runs/<log>.jsonl --m5-set --dry-run
    python scripts/grade_choices.py eval/runs/<log>.jsonl --m5-set --confirm-cost
    python scripts/grade_choices.py eval/runs/<log>.jsonl --m6-set --dry-run       # the M6 set (T8)
    python scripts/grade_choices.py --check --dry-run
    python scripts/grade_choices.py --check --confirm-cost

An answer that is exactly one option needs no call. Any other answer to a choice question gets one
grader call (src/procrisk/choice_grader.py). The grader sees the question, the options and the
answer, never the key or the run. The grades go to eval/runs/<log>.grades.json, and
score_answers.py --grades reads them, so scoring itself makes no model call.

--check grades the check set instead: the made-up replies in eval/grader_check.jsonl and the M2
Level 2 replies the old reader could read. It writes eval/results/grader_check_<date>.json and says
whether the grader reached the threshold (95 percent). The grader's grades count only after it has.

The model is the ANSWER_MODEL setting. One attempt per call: the first error stops the run
(AGENTS.md rule 6). A real run needs --confirm-cost, given only after the owner's yes on the
dry-run cost.
"""
import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import choice_grader as cg, testset  # noqa: E402

RUN_CAP_USD = 0.5


def parse_args(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("log", nargs="?")
    sets = ap.add_mutually_exclusive_group()
    sets.add_argument("--test-set", action="store_true")
    sets.add_argument("--m5-set", action="store_true")
    sets.add_argument("--m6-set", action="store_true")
    sets.add_argument("--m7-set", action="store_true")
    ap.add_argument("--check", action="store_true", help="grade the check set instead of a log")
    ap.add_argument("--tag", help="added to the check's result file name, so an earlier result is kept")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--confirm-cost", action="store_true")
    return ap.parse_args(argv)


def grades_path(log) -> Path:
    p = Path(log)
    return p.with_name(p.name.removesuffix(".jsonl") + ".grades.json")


def existing_grades_problem(log) -> str | None:
    """A log is graded once: a second grading could be picked over the first (M6 measurement rules,
    section 1, PR #152 review). None when no grades file exists yet."""
    out = grades_path(log)
    if out.exists():
        return f"{log} is already graded ({out.name}). Nothing is graded again or overwritten."
    return None


def m7_incomplete_problem(log, questions: list) -> str | None:
    """A log of scripts/m7_runs.py (eval/runs/m7/) is graded only when every question has a finished answer, because a log is
    graded once and a later answer would have no grade (M7, PR #215 review). Other logs are not checked."""
    p = Path(log).resolve()
    if p.parent != (ROOT / "eval" / "runs" / "m7").resolve():
        return None
    done = {r["qid"] for r in (json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()) if not r.get("failed")}
    missing = len({q["qid"] for q in questions} - done)
    return f"{p.name} lacks {missing} answers. An M7 log is graded only when it is complete." if missing else None


def _choice_items(log: list, keys: dict):
    """(qid, question, options, answer) for each answered choice question in the log."""
    for rec in log:
        q = keys.get(rec.get("qid"))
        reply = rec.get("reply") or {}
        if not q or q.get("answer_kind") != "choice" or rec.get("failed"):
            continue
        if reply.get("refused") or reply.get("format_error"):
            continue
        yield rec["qid"], q["question"], q["options"], reply.get("answer")


def grader_calls_needed(log: list, keys: dict) -> int:
    return sum(1 for _, _, options, answer in _choice_items(log, keys) if cg.exact_option(answer, options) is None)


def grade_log(log: list, keys: dict, call) -> dict:
    """qid -> {choice, source, input_tokens, output_tokens} for each answered choice question."""
    out = {}
    for qid, question, options, answer in _choice_items(log, keys):
        choice, source, tin, tout = cg.grade(question, options, answer, call)
        out[qid] = {"choice": choice, "source": source, "input_tokens": tin, "output_tokens": tout}
    return out


def check_items(root: Path = ROOT) -> list[dict]:
    return cg.made_up_checks(root) + cg.harder_checks(root) + cg.m2_checks(root)


def check_result_name(day: str, tag: str | None) -> str:
    return f"grader_check_{day}{f'_{tag}' if tag else ''}.json"


def estimate_usd(n_calls: int, price: dict) -> float:
    """Worst case per call: about 400 input tokens (characters / 4 of a long prompt) and the output limit."""
    return n_calls * (400 * price["input_per_million"] + cg.MAX_TOKENS * price["output_per_million"]) / 1e6


def make_call(model_id: str, budget):
    """One grader call through the run budget, tried once."""
    import boto3
    from procrisk import answer, embed
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                            region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
    runtime = session.client("bedrock-runtime", config=embed.no_retry_config())

    def call(system, prompt):
        with budget.reserve(model_id, len(system) + len(prompt), cg.MAX_TOKENS) as r:
            res = answer.call_model(runtime, model_id, prompt, max_tokens=cg.MAX_TOKENS, system=system)
            r.record(res["input_tokens"], res["output_tokens"])
        return res
    return call


def main() -> int:
    args = parse_args(sys.argv[1:])
    if not (args.dry_run or args.confirm_cost):
        print("Give --dry-run, or --confirm-cost after the owner's yes on the cost.", file=sys.stderr)
        return 2
    from procrisk import config
    from procrisk.agent.budget import RunBudget, load_prices
    config.load_env()
    model_id = config.model("ANSWER_MODEL")
    price = load_prices()[model_id]

    if args.check:
        items = check_items()
        n = sum(1 for i in items if cg.exact_option(i["answer"], i["options"]) is None)
        print(f"Check set: {len(items)} items, {n} grader calls, at most USD {estimate_usd(n, price):.4f} ({model_id}).")
        # Checked before any call, so an earlier result is never overwritten and no call is wasted.
        out = ROOT / "eval" / "results" / check_result_name(str(date.today()), args.tag)
        if out.exists():
            print(f"Stopped: {out.relative_to(ROOT)} exists. Give another --tag.", file=sys.stderr)
            return 2
        if args.dry_run:
            return 0
        budget = RunBudget(RUN_CAP_USD)
        call = make_call(model_id, budget)
        rows = []
        for i in items:
            got = cg.grade(i["question"], i["options"], i["answer"], call)[0]
            rows.append({**i, "got": got})
        share = cg.agreement((r["got"], r["expected"]) for r in rows)
        out.write_text(json.dumps({"model": model_id, "items": len(rows), "agreement": share,
                                   "threshold": cg.THRESHOLD, "passed": share >= cg.THRESHOLD,
                                   "spent_usd": budget.spent_usd, "rows": rows}, indent=1) + "\n", encoding="utf-8")
        print(f"Agreement {share:.3f} on {len(rows)} items (threshold {cg.THRESHOLD}): "
              f"{'passed' if share >= cg.THRESHOLD else 'NOT passed'}. Spent USD {budget.spent_usd:.4f}. Wrote {out.relative_to(ROOT)}")
        return 0 if share >= cg.THRESHOLD else 1

    if not args.log:
        print("Give a run log, or --check.", file=sys.stderr)
        return 2
    which = testset.which(args)
    problem = testset.log_mismatch(args.log, which) or existing_grades_problem(args.log)
    if problem:
        print(f"Stopped: {problem}", file=sys.stderr)
        return 2
    keys = {q["qid"]: q for q in testset.questions(which, ROOT)}
    problem = m7_incomplete_problem(args.log, list(keys.values()))
    if problem:
        print(f"Stopped: {problem}", file=sys.stderr)
        return 2
    log = [json.loads(line) for line in open(args.log, encoding="utf-8") if line.strip()]
    n = grader_calls_needed(log, keys)
    print(f"{args.log}: {n} grader calls, at most USD {estimate_usd(n, price):.4f} ({model_id}).")
    if args.dry_run:
        return 0
    budget = RunBudget(RUN_CAP_USD)
    grades = grade_log(log, keys, make_call(model_id, budget))
    out = grades_path(args.log)
    out.write_text(json.dumps({"model": model_id, "grades": grades}, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Graded {len(grades)} answers. Spent USD {budget.spent_usd:.4f}. Wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
