"""Compare the three S9 runs on the M5 set. No model calls, no database.

Usage:
    python scripts/compare_m5_runs.py --keyword <log> --ai <log> --level2 <log> --s8 <routing file> --out <file>

Each log needs its grades file beside it (<log stem>.grades.json, from scripts/grade_choices.py),
because on the M5 set a choice answer is read only through its grade (D66). compare_runs.py reads
choice answers without grades, so it refuses the M5 set.

Rules from specs/004-ai-router/measurement-rules.md:
- section 2: SC-002 holds when Level 3 with the AI router answers at least as many of the 48
  correctly as with the keyword router, and more of the "many" and "two_years" kinds together.
  The raw counts decide. Every comparison of two runs gets an exact McNemar test.
- section 2: routing is scored again from the AI run's own routes, and compared with S8. It is
  reported, but it does not decide.
- section 4: each question where the two Level 3 runs differ is "the route changed" (another path
  or other filings) or "run noise" (the same route, a different result).
- section 6: SC-005 passes when the median router time is under 5 seconds and the median router
  cost under USD 0.001, from the AI run's route steps.
"""
import argparse
import importlib.util
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import route_scoring as rs, testset  # noqa: E402

_spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
score_answers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(score_answers)

TWO_KINDS = ("many", "two_years")
ROUTER_SECONDS_LIMIT = 5.0      # SC-005: under 5 seconds added to the median question
ROUTER_COST_LIMIT = 0.001       # SC-005: under USD 0.001 added to its median cost


def read_log(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def grades_path(log_path) -> Path:
    p = Path(log_path)
    return p.with_name(p.stem + ".grades.json")


def check_logs(logs: dict, keys: dict) -> None:
    """Every log must hold each question exactly once, with no failed record, so that all runs
    are compared on the same questions (PR #134 review). Raises ValueError naming the run."""
    for name, log in logs.items():
        seen, dupes = set(), set()
        for r in log:
            (dupes if r["qid"] in seen else seen).add(r["qid"])
        missing = sorted(set(keys) - seen)
        failed = sorted(r["qid"] for r in log if r.get("failed") or not r.get("reply"))
        extra = sorted(seen - set(keys))
        for what, ids in (("missing", missing), ("repeated", sorted(dupes)), ("failed", failed), ("unknown", extra)):
            if ids:
                raise ValueError(f"{name} log: {what} questions {ids}")


def results(log, keys, grades, aliases) -> dict:
    """qid -> right or wrong. A choice question is decided by its grade. A refusal or format error
    is wrong and has no grade (grade_choices.py skips it). Any other choice question with no grade
    stops the comparison, so no answer is read without the grader by mistake."""
    out = {}
    for r in log:
        q = keys[r["qid"]]
        g = grades.get(r["qid"])
        if r["reply"].get("refused") or r["reply"].get("format_error"):
            out[r["qid"]] = False
            continue
        if q["answer_kind"] == "choice" and g is None:
            raise ValueError(f"{r['qid']}: choice question with no grade (run scripts/grade_choices.py)")
        out[r["qid"]] = bool(score_answers.correct(q, r["reply"], aliases, grade=g["choice"] if g else None))
    return out


def by_kind(log, ok) -> dict:
    out = {}
    for r in log:
        right, n = out.get(r["qtype"], (0, 0))
        out[r["qtype"]] = (right + ok[r["qid"]], n + 1)
    return dict(sorted(out.items()))


def sc002(keyword: dict, ai: dict) -> dict:
    kt, at = sum(v[0] for v in keyword.values()), sum(v[0] for v in ai.values())
    k2 = sum(keyword.get(k, (0, 0))[0] for k in TWO_KINDS)
    a2 = sum(ai.get(k, (0, 0))[0] for k in TWO_KINDS)
    return {"keyword_total": kt, "ai_total": at, "keyword_two_kinds": k2, "ai_two_kinds": a2,
            "passed": at >= kt and a2 > k2}


def pair(a: dict, b: dict) -> tuple:
    """(right only in a, right only in b, exact two-sided McNemar p)."""
    only_a = sum(1 for q in a if a[q] and not b[q])
    only_b = sum(1 for q in a if b[q] and not a[q])
    return only_a, only_b, rs.mcnemar(only_a, only_b)


def _route(r) -> tuple:
    """A route to compare. On the Level 2 path the path alone, because that path uses its own
    filters (rules, section 1, research R10). Otherwise the path and the filings."""
    if r.get("path") == "level2":
        return ("level2",)
    return r.get("path"), tuple(sorted(r.get("accessions") or ()))


def noise_split(keyword_log, ai_log, keyword_ok, ai_ok) -> dict:
    kw = {r["qid"]: r for r in keyword_log}
    changed, noise = [], []
    for r in ai_log:
        q = r["qid"]
        if keyword_ok[q] == ai_ok[q]:
            continue
        (changed if _route(kw[q]) != _route(r) else noise).append(q)
    return {"route_changed": sorted(changed), "run_noise": sorted(noise)}


def route_rescore(ai_log, keys, aliases, filings, s8_rows) -> dict:
    """The AI run's routes scored with the S8 rules (rules, section 1), and the questions whose
    route differs from the S8 run (another path, or other filings off the Level 2 path). A disputed
    label is scored as written (sections 1 and 5), from the companies and years in the route step."""
    s8 = {r["qid"]: r for r in s8_rows}
    correct, disputed, differs = 0, [], []
    for r in ai_log:
        q = keys[r["qid"]]
        expected = rs.expected_route(q, aliases, filings)
        if expected is rs.DISPUTED:
            disputed.append(r["qid"])
            if rs.is_correct_as_written(q, _router_step(r)["outputs"]):
                correct += 1
        elif rs.is_correct(expected, r):
            correct += 1
        if r["qid"] in s8 and _route(s8[r["qid"]]) != _route(r):
            differs.append(r["qid"])
    return {"correct": correct, "n": len(ai_log), "disputed": sorted(disputed), "differs_from_s8": sorted(differs)}


def _router_step(r) -> dict:
    steps = [s for s in r.get("steps", []) if s.get("kind") == "route"]
    if not steps:
        raise ValueError(f"{r['qid']}: no router step in the AI run")
    return steps[0]


def sc005(ai_log, keyword_log) -> dict:
    steps = [_router_step(r) for r in ai_log]
    secs = statistics.median(s["seconds"] for s in steps)
    cost = statistics.median(s["cost_usd"] for s in steps)
    return {"router_seconds_median": secs, "router_cost_median": cost,
            "ai_seconds_median": statistics.median(r["seconds"] for r in ai_log),
            "keyword_seconds_median": statistics.median(r["seconds"] for r in keyword_log),
            "passed": secs < ROUTER_SECONDS_LIMIT and cost < ROUTER_COST_LIMIT}


def worse_than_level2(kinds: dict) -> list:
    """The Level 3 runs that answered fewer questions correctly than Level 2 (rules, section 2:
    the README says so plainly for the chosen router, which may be either one)."""
    total = {name: sum(v[0] for v in k.values()) for name, k in kinds.items()}
    return [name for name in ("keyword", "ai") if total[name] < total["level2"]]


def token_cost(log, prices: dict) -> float:
    """USD from each row's tokens, at the price of the row's own model (config/prices.json).
    An unknown model raises KeyError."""
    return sum(r["input_tokens"] * prices[r["model"]]["input_per_million"] / 1e6
               + r["output_tokens"] * prices[r["model"]]["output_per_million"] / 1e6 for r in log)


def _share(a, b) -> str:
    lo, hi = rs.wilson(a, b)
    return f"{a} of {b} ({lo:.2f} to {hi:.2f})"


def _kinds_line(name, kinds) -> str:
    right = sum(v[0] for v in kinds.values())
    n = sum(v[1] for v in kinds.values())
    return f"  {name}: {_share(right, n)}; " + ", ".join(f"{k} {_share(a, b)}" for k, (a, b) in kinds.items())


def report(logs: dict, keys, grades: dict, aliases, filings, s8_rows, prices) -> str:
    check_logs(logs, keys)
    ok = {name: results(logs[name], keys, grades[name], aliases) for name in logs}
    kinds = {name: by_kind(logs[name], ok[name]) for name in logs}
    lines = ["Correct answers (95% Wilson interval), per kind:"]
    for name in ("level2", "keyword", "ai"):
        lines.append(_kinds_line({"level2": "Level 2", "keyword": "Level 3, keyword router",
                                  "ai": "Level 3, AI router"}[name], kinds[name]))
    s = sc002(kinds["keyword"], kinds["ai"])
    lines.append(f"SC-002: AI router {s['ai_total']} against keyword router {s['keyword_total']} in all, "
                 f"{s['ai_two_kinds']} against {s['keyword_two_kinds']} on many and two_years together: "
                 + ("passed" if s["passed"] else "failed"))
    lines.append("Paired comparisons (right only in the first, right only in the second, exact McNemar p):")
    for a, b in (("ai", "keyword"), ("ai", "level2"), ("keyword", "level2")):
        x, y, p = pair(ok[a], ok[b])
        note = " (5 or fewer differ, so p cannot be below 0.05)" if x + y <= 5 else ""
        lines.append(f"  {a} against {b}: {x} and {y}, p = {p:.3g}{note}")
    names = {"keyword": "the keyword router", "ai": "the AI router"}
    worse = worse_than_level2(kinds)
    for name in worse:
        lines.append(f"Level 3 with {names[name]} answered fewer questions correctly than Level 2.")
    if not worse:
        lines.append("Neither Level 3 run answered fewer questions correctly than Level 2.")
    n = noise_split(logs["keyword"], logs["ai"], ok["keyword"], ok["ai"])
    lines.append(f"Level 3 runs differ on {len(n['route_changed']) + len(n['run_noise'])} questions: "
                 f"route changed {len(n['route_changed'])} {n['route_changed']}, "
                 f"run noise {len(n['run_noise'])} {n['run_noise']}")
    r = route_rescore(logs["ai"], keys, aliases, filings, s8_rows)
    lines.append(f"Routing scored again from the AI run: {r['correct']} of {r['n']} correct, disputed {r['disputed']}. "
                 f"Routes that differ from S8: {len(r['differs_from_s8'])} {r['differs_from_s8']}")
    t = sc005(logs["ai"], logs["keyword"])
    lines.append(f"SC-005: median router time {t['router_seconds_median']:.2f} s (limit under {ROUTER_SECONDS_LIMIT:g}), "
                 f"median router cost USD {t['router_cost_median']:.6f} (limit under {ROUTER_COST_LIMIT:g}): "
                 + ("passed" if t["passed"] else "failed"))
    lines.append(f"Median seconds per question: AI run {t['ai_seconds_median']:.1f}, "
                 f"keyword run {t['keyword_seconds_median']:.1f}")
    lines.append("Cost from tokens, USD: " + ", ".join(f"{name} {token_cost(logs[name], prices):.4f}" for name in logs))
    lines.append("Per question (qid, kind, Level 2, keyword, AI; then keyword path and AI path):")
    kw = {x["qid"]: x for x in logs["keyword"]}
    for x in logs["ai"]:
        q = x["qid"]
        mark = lambda v: "right" if v else "wrong"  # noqa: E731
        lines.append(f"  {q} {x['qtype']}: {mark(ok['level2'][q])}, {mark(ok['keyword'][q])}, {mark(ok['ai'][q])}; "
                     f"{kw[q].get('path')}, {x.get('path')}" + (f" (fallback: {x['fallback']})" if x.get("fallback") else ""))
    return "\n".join(lines)


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Compare the three S9 runs on the M5 set.")
    ap.add_argument("--keyword", required=True, help="Level 3 log, keyword router")
    ap.add_argument("--ai", required=True, help="Level 3 log, AI router")
    ap.add_argument("--level2", required=True, help="Level 2 log")
    ap.add_argument("--s8", required=True, help="the S8 routing file for the AI router")
    ap.add_argument("--out", required=True, help="result file, never overwritten")
    return ap.parse_args(argv)


def main() -> int:
    args = parse_args(sys.argv[1:])
    out = Path(args.out)
    if out.exists():
        print(f"Stopped: {out} exists. Nothing is overwritten.", file=sys.stderr)
        return 2
    paths = {"level2": args.level2, "keyword": args.keyword, "ai": args.ai}
    for p in paths.values():
        problem = testset.log_mismatch(p, "m5")
        if problem:
            print(f"Stopped: {problem}", file=sys.stderr)
            return 2
    keys = {q["qid"]: q for q in testset.questions("m5", ROOT)}
    logs = {name: read_log(p) for name, p in paths.items()}
    grades = {name: json.loads(grades_path(p).read_text(encoding="utf-8"))["grades"] for name, p in paths.items()}
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    s8_rows = json.loads(Path(args.s8).read_text(encoding="utf-8"))["rows"]
    prices = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"]
    text = report(logs, keys, grades, aliases, rs.load_filing_list(ROOT), s8_rows, prices)
    header = " ".join(["scripts/compare_m5_runs.py", "--keyword", args.keyword, "--ai", args.ai,
                       "--level2", args.level2, "--s8", args.s8])
    out.write_text(header + "\n\n" + text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
