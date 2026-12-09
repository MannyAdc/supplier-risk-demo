"""Score Level 3 routing alone, with no answer (M5 task S8). The AI router COSTS MONEY.

Usage:
    python scripts/score_routes.py --m5-set --router keyword            # free
    python scripts/score_routes.py --m5-set --router ai --dry-run       # free estimate
    python scripts/score_routes.py --m5-set --router ai --confirm-cost  # one call per question
    python scripts/score_routes.py --test-set --router ai --confirm-cost   # the 50 old questions, SC-003
    python scripts/score_routes.py --compare <result A>.json <result B>.json

Each question is routed, and its route is scored against its label by the rules in
specs/004-ai-router/measurement-rules.md (src/procrisk/route_scoring.py). The filings come from
data/filing_list.json, so no database is needed. The keyword router makes no call. The AI router
makes one call per question through the run budget, one attempt each, and the first error stops
the run (AGENTS.md rule 6). Results go to eval/results/routing_<date>_<set>_<router>.json, with
every route, and an earlier file is never overwritten.

With --test-set and the AI router, the regression check (SC-003) compares the routes with the
keyword router's routes in tests/fixtures/keyword_routes.json. --compare prints each result's
counts with 95% Wilson intervals, and the exact McNemar test on the questions where they differ.
"""
import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import route_scoring as rs, testset  # noqa: E402
from procrisk.agent import ai_router, router  # noqa: E402
from procrisk.agent.ai_router import AiDecision  # noqa: E402

RUN_CAP_USD = 0.5
SET_NAME = {"m5": "m5", True: "test"}


def parse_args(argv):
    ap = argparse.ArgumentParser()
    sets = ap.add_mutually_exclusive_group()
    sets.add_argument("--m5-set", action="store_true")
    sets.add_argument("--test-set", action="store_true", help="the 50 old test questions (SC-003)")
    ap.add_argument("--router", choices=("keyword", "ai"), default="keyword")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--confirm-cost", action="store_true")
    ap.add_argument("--compare", nargs=2, metavar="RESULT")
    return ap.parse_args(argv)


def result_name(day: str, which, router_name: str) -> str:
    return f"routing_{day}_{SET_NAME[which]}_{router_name}.json"


def keyword_router(aliases, filings):
    def route_question(text):
        return AiDecision(router.route(text, aliases, filings), "", "", 0, 0, router="keyword")
    return route_question


def score(questions: list[dict], aliases: dict, filings: list[dict], route_question, rows: list | None = None) -> list[dict]:
    """Route and score each question. Rows are added to `rows` as they come, so a caller keeps
    the ones already paid for when a later call fails."""
    rows = [] if rows is None else rows
    for q in questions:
        d = route_question(q["question"])
        exp = rs.expected_route(q, aliases, filings)
        disputed = exp is rs.DISPUTED
        row = {"qid": q["qid"], "kind": q.get("qtype"), "expected_path": q.get("expected_path"),
               # the expected route itself, so each miss can be read from the file (rules, section 5)
               "expected_route_path": q.get("expected_path") if disputed else exp.path,
               "expected_accessions": [] if disputed else list(exp.accessions),
               "path": d.route.path, "accessions": list(d.route.accessions), "tickers": list(d.route.tickers),
               "fiscal_years": list(d.route.years), "fallback": d.fallback, "model_path": d.model_path,
               "router": d.router, "input_tokens": d.input_tokens, "output_tokens": d.output_tokens,
               "cost_usd": d.cost_usd, "disputed": disputed}
        row["correct"] = rs.is_correct_as_written(q, row) if disputed else rs.is_correct(exp, row)
        rows.append(row)
    return rows


def regression_for(rows: list[dict], questions: list[dict], golden: dict) -> dict:
    """SC-003 on the 50 old questions: the AI router's routes against the keyword router's."""
    return rs.regression_check({r["qid"]: r for r in rows}, {q["qid"]: golden[q["qid"]] for q in questions})


def run(questions, aliases, filings, route_question, out: Path, meta: dict, spent=lambda: 0.0,
        golden: dict | None = None) -> int:
    """Score, then write the result file. If a call fails or a spending cap is reached, the run
    stops (AGENTS.md rule 6), and the rows already paid for are written with a "stopped" note and
    the spend, so nothing is lost and a rerun can be planned from them (PR #132 review)."""
    rows: list = []
    stopped = ""
    try:
        score(questions, aliases, filings, route_question, rows)
    except Exception as e:
        stopped = f"{type(e).__name__}: {e}"
    result = {**meta, "spent_usd": spent(), "summary": rs.summarize(rows), "rows": rows}
    if stopped:
        result["stopped"] = stopped
    elif golden is not None:
        result["regression"] = regression_for(rows, questions, golden)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print_summary(f"{meta.get('router')} router, {meta.get('set')} set", result["summary"])
    if "regression" in result:
        print("Regression check (SC-003):", json.dumps(result["regression"]))
    if stopped:
        print(f"Stopped after {len(rows)} of {len(questions)} questions: {stopped}", file=sys.stderr)
    print(f"Spent USD {result['spent_usd']:.4f}. Wrote {out}")
    return 1 if stopped else 0


def old_questions_with_labels(root: Path) -> list[dict]:
    """The 50 old test questions, labelled with the keyword router's recorded path, companies and
    years, so the regression check can use the same scorer. Their routes are in the fixture."""
    golden = json.loads((root / "tests" / "fixtures" / "keyword_routes.json").read_text(encoding="utf-8"))
    out = []
    for q in testset.questions(True, root):
        g = golden[q["qid"]]
        out.append({**q, "expected_path": g["path"], "expected_tickers": g["tickers"],
                    "expected_fiscal_years": g["years"]})
    return out


def print_summary(label: str, s: dict) -> None:
    lo, hi = rs.wilson(s["correct"], s["n"])
    print(f"{label}: {s['correct']} of {s['n']} correct (95% interval {lo:.2f} to {hi:.2f})")
    for kind, v in sorted(s["by_kind"].items()):
        klo, khi = rs.wilson(v["correct"], v["n"])
        print(f"  {kind:10} {v['correct']} of {v['n']} ({klo:.2f} to {khi:.2f})")
    print(f"  fallbacks {s['fallbacks']} (right path anyway: {s['fallbacks_right_path']}), "
          f"refusals on questions not expected to refuse: {s['refusals_apart']}, disputed: {len(s['disputed'])}")
    print("  expected path -> chosen path:", json.dumps(s["confusion"], sort_keys=True))


def compare(a_path: str, b_path: str) -> None:
    a, b = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (a_path, b_path))
    print_summary(Path(a_path).name, a["summary"])
    print_summary(Path(b_path).name, b["summary"])
    only = {r["qid"] for r in a["rows"]} ^ {r["qid"] for r in b["rows"]}
    if only:
        print(f"Note: {len(only)} questions are in only one of the two files, and the test leaves them out.")
    x, y = rs.discordant(a["rows"], b["rows"])
    p = rs.mcnemar(x, y)
    print(f"Differing questions: right only in A {x}, right only in B {y}. Exact two-sided McNemar p = {p:.4f}.")
    if x + y <= 5:
        print("With 5 or fewer differing questions, p can never be below 0.05: the test cannot show a difference.")


def make_ai(aliases, filings):
    import boto3
    from procrisk import config, embed
    from procrisk.agent import wiring
    from procrisk.agent.budget import RunBudget
    model_id = config.model("ANSWER_MODEL")
    session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                            region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
    runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
    budget = RunBudget(RUN_CAP_USD)
    return wiring.make_ai_route(runtime, model_id, budget, aliases, filings, on_error="raise"), budget, model_id


def main() -> int:
    args = parse_args(sys.argv[1:])
    if args.compare:
        compare(*args.compare)
        return 0
    which = testset.which(args)
    if not which:
        print("Give --m5-set or --test-set.", file=sys.stderr)
        return 2
    from procrisk import config
    from procrisk.agent.budget import load_prices
    config.load_env()
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    filings = rs.load_filing_list(ROOT)
    questions = testset.questions("m5", ROOT) if which == "m5" else old_questions_with_labels(ROOT)
    out = ROOT / "eval" / "results" / result_name(str(date.today()), which, args.router)
    if out.exists():
        print(f"Stopped: {out.relative_to(ROOT)} exists.", file=sys.stderr)
        return 2

    if args.router == "ai":
        model_id = config.model("ANSWER_MODEL")
        price = load_prices()[model_id]
        tokens = sum(len(ai_router.SYSTEM) + len(ai_router.build_prompt(q["question"], aliases, filings))
                     for q in questions) // 4
        usd = (tokens * price["input_per_million"] + len(questions) * ai_router.MAX_TOKENS * price["output_per_million"]) / 1e6
        # An estimate: input tokens as characters / 4, output at the limit. The run budget's
        # reservation before each call is what caps the real cost.
        print(f"AI router on {len(questions)} questions: {len(questions)} calls, about {tokens} input tokens, "
              f"about USD {usd:.4f} ({model_id}).")
        if args.dry_run:
            return 0
        if not args.confirm_cost:
            print("Give --dry-run, or --confirm-cost after the owner's yes on the cost.", file=sys.stderr)
            return 2
        route_question, budget, model_id = make_ai(aliases, filings)
    else:
        route_question, budget, model_id = keyword_router(aliases, filings), None, None

    golden = None
    if which is True and args.router == "ai":
        golden = json.loads((ROOT / "tests" / "fixtures" / "keyword_routes.json").read_text(encoding="utf-8"))
    meta = {"date": str(date.today()), "set": SET_NAME[which], "router": args.router, "model": model_id}
    return run(questions, aliases, filings, route_question, out, meta,
               spent=(lambda: budget.spent_usd) if budget else (lambda: 0.0), golden=golden)


if __name__ == "__main__":
    sys.exit(main())
