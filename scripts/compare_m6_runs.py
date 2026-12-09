"""Compare the three runs on the M6 set (M6 task T8). No model calls, no database.

Usage:
    python scripts/compare_m6_runs.py --level4 <log> --level3 <log> --level2 <log> --out <file> [--drop <qid>]

The logs are Level 4 (scripts/run_level4.py --m6-set), Level 3 with the AI router as frozen in M5
and Level 2 (both through scripts/run_answers_m6.py --m6-set). Each log needs its grades file beside
it (<log stem>.grades.json, from scripts/grade_choices.py --m6-set), because on the M6 set a choice
answer is read only through its grade (D66). compare_runs.py refuses the M6 set for that reason.

Rules from specs/005-level3-search/measurement-rules.md:
- section 2, SC-001: on the 36 questions of the kinds many, two_years and level2, Level 4 answers
  more correctly than Level 3, with an exact two-sided McNemar p below 0.05.
- section 2, SC-002: on the 12 many_two_years questions, Level 4 answers more correctly than
  Level 3. Level 2 is shown next to it, and a McNemar p is printed that does not decide.
- section 2, SC-004: no question of any run costs more than the USD 0.25 question limit. A record
  with no cost_usd (Level 2) is priced from its tokens at config/prices.json. The median cost and
  time per question are shown for each run.
- section 4: every result is given for all questions and again without M6-L-12 (D73). A criterion
  passes only when it passes both ways.
- section 5: each question where Level 4 and Level 3 differ is "route changed" (another path or
  other filings) or "same route" (the search inside a filing or the run differs).
- section 7: --drop leaves out a question whose key the owner rejected in the key check, by ID.
SC-003 and SC-005 have their own tools: scripts/harm_check_m6.py and scripts/sc005_m6.py.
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

_spec = importlib.util.spec_from_file_location("compare_m5_runs", ROOT / "scripts" / "compare_m5_runs.py")
c5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(c5)

APART = "M6-L-12"                                  # reported apart (D73)
OLD_KINDS = ("many", "two_years", "level2")        # the kinds Level 3 can answer too (SC-001)
NEW_KIND = "many_two_years"                        # SC-002
QUESTION_CAP_USD = 0.25                            # SC-004, the question limit in runs (D79)
P_LIMIT = 0.05
NAMES = {"level4": "Level 4", "level3": "Level 3 (AI router, M5)", "level2": "Level 2"}


def without_apart(keys: dict) -> dict:
    return {q: k for q, k in keys.items() if q != APART}


def overall(with_all: bool, without: bool) -> str:
    """A criterion passes only when it passes with and without M6-L-12 (rules, section 4)."""
    if with_all and without:
        return "passed"
    if without:
        return f"failed (passed only without {APART})"
    if with_all:
        return f"failed (passed only with {APART})"
    return "failed"


def _of_kind(keys: dict, kinds) -> list:
    return [q for q, k in keys.items() if k["qtype"] in kinds]


def _paired(ok_a: dict, ok_b: dict, qs) -> tuple:
    only_a = sum(1 for q in qs if ok_a[q] and not ok_b[q])
    only_b = sum(1 for q in qs if ok_b[q] and not ok_a[q])
    return only_a, only_b, rs.mcnemar(only_a, only_b)


def sc001(ok4: dict, ok3: dict, keys: dict) -> dict:
    qs = _of_kind(keys, OLD_KINDS)
    a, b = sum(ok4[q] for q in qs), sum(ok3[q] for q in qs)
    only4, only3, p = _paired(ok4, ok3, qs)
    return {"n": len(qs), "level4": a, "level3": b, "only4": only4, "only3": only3, "p": p,
            "passed": a > b and p < P_LIMIT}


def sc002(ok4: dict, ok3: dict, ok2: dict, keys: dict) -> dict:
    qs = _of_kind(keys, (NEW_KIND,))
    a, b, c = (sum(ok[q] for q in qs) for ok in (ok4, ok3, ok2))
    only4, only3, p = _paired(ok4, ok3, qs)
    return {"n": len(qs), "level4": a, "level3": b, "level2": c, "only4": only4, "only3": only3, "p": p,
            "passed": a > b}


def record_cost(r: dict, prices: dict) -> float:
    """cost_usd when the record has it. Level 2 records do not, so they are priced from their tokens
    at the price of their own model (compare_m5_runs.token_cost does the same for a whole log)."""
    if "cost_usd" in r:
        return r["cost_usd"]
    return c5.token_cost([r], prices)


def load_prices() -> dict:
    return json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"]


def sc004(logs: dict, prices: dict | None = None) -> dict:
    prices = load_prices() if prices is None else prices
    costs ={name: [record_cost(r, prices) for r in log] for name, log in logs.items()}
    return {"max_cost": {n: max(c) for n, c in costs.items()},
            "median_cost": {n: statistics.median(c) for n, c in costs.items()},
            "median_seconds": {n: statistics.median(r["seconds"] for r in log) for n, log in logs.items()},
            "from_tokens": sorted(n for n, log in logs.items() if any("cost_usd" not in r for r in log)),
            "passed": all(max(c) <= QUESTION_CAP_USD + 1e-9 for c in costs.values())}


def route_split(log3, log4, ok3: dict, ok4: dict) -> dict:
    by3 = {r["qid"]: r for r in log3}
    changed, same = [], []
    for r in log4:
        q = r["qid"]
        if q in ok3 and ok3[q] != ok4[q]:
            (changed if c5._route(by3[q]) != c5._route(r) else same).append(q)
    return {"route_changed": sorted(changed), "same_route": sorted(same)}


def _share(a, b) -> str:
    lo, hi = rs.wilson(a, b)
    return f"{a} of {b} ({lo:.2f} to {hi:.2f})"


def _section(title: str, logs: dict, keys: dict, ok: dict) -> tuple:
    lines = [f"{title}:", "  Correct answers (95% Wilson interval), per kind:"]
    qs = list(keys)
    for name in ("level4", "level3", "level2"):
        per = ", ".join(f"{k} {_share(sum(ok[name][q] for q in _of_kind(keys, (k,))), len(_of_kind(keys, (k,))))}"
                        for k in sorted({keys[q]["qtype"] for q in qs}))
        lines.append(f"    {NAMES[name]}: {_share(sum(ok[name][q] for q in qs), len(qs))}; {per}")
    s1 = sc001(ok["level4"], ok["level3"], keys)
    lines.append(f"  SC-001 ({s1['n']} questions of many, two_years and level2): Level 4 {s1['level4']}, "
                 f"Level 3 {s1['level3']}; right only with Level 4 {s1['only4']}, only with Level 3 {s1['only3']}, "
                 f"exact McNemar p = {s1['p']:.3g}: " + ("passed" if s1["passed"] else "failed"))
    s2 = sc002(ok["level4"], ok["level3"], ok["level2"], keys)
    lines.append(f"  SC-002 ({s2['n']} many_two_years questions): Level 4 {s2['level4']}, Level 3 {s2['level3']}, "
                 f"Level 2 {s2['level2']}; right only with Level 4 {s2['only4']}, only with Level 3 {s2['only3']}, "
                 f"exact McNemar p = {s2['p']:.3g} (shown, does not decide): "
                 + ("passed" if s2["passed"] else "failed"))
    lines.append("  Paired comparisons on all these questions (right only in the first, only in the second, "
                 "exact McNemar p):")
    for a, b in (("level4", "level3"), ("level4", "level2"), ("level3", "level2")):
        x, y, p = _paired(ok[a], ok[b], qs)
        note = " (5 or fewer differ, so p cannot be below 0.05)" if x + y <= 5 else ""
        lines.append(f"    {NAMES[a]} against {NAMES[b]}: {x} and {y}, p = {p:.3g}{note}")
    split = route_split(logs["level3"], logs["level4"], {q: ok["level3"][q] for q in keys},
                        {q: ok["level4"][q] for q in keys})
    lines.append(f"  Level 4 and Level 3 differ on {len(split['route_changed']) + len(split['same_route'])} questions: "
                 f"route changed {len(split['route_changed'])} {split['route_changed']}, "
                 f"same route {len(split['same_route'])} {split['same_route']}")
    return lines, s1, s2


def report(logs: dict, keys: dict, grades: dict, aliases: dict, prices: dict | None = None, drop=()) -> str:
    unknown = [q for q in drop if q not in keys]
    if unknown:
        raise ValueError(f"--drop {unknown}: not a question of the set")
    prices = load_prices() if prices is None else prices
    c5.check_logs(logs, keys)
    keys = {q: k for q, k in keys.items() if q not in drop}
    logs = {name: [r for r in log if r["qid"] in keys] for name, log in logs.items()}
    ok = {name: c5.results(logs[name], keys, grades[name], aliases) for name in logs}
    rest = without_apart(keys)
    lines = [f"Left out after the owner's key check: {', '.join(sorted(drop))}"] if drop else []
    part, s1_all, s2_all = _section(f"All {len(keys)} questions", logs, keys, ok)
    lines += part
    part, s1_rest, s2_rest = _section(f"Without {APART} ({len(rest)} questions)",
                                      {n: [r for r in log if r["qid"] in rest] for n, log in logs.items()}, rest, ok)
    lines += part
    lines.append(f"Overall, SC-001: {overall(s1_all['passed'], s1_rest['passed'])}")
    lines.append(f"Overall, SC-002: {overall(s2_all['passed'], s2_rest['passed'])}")
    s4 = sc004(logs, prices)
    lines.append("SC-004: the most one question cost, USD: " +
                 ", ".join(f"{NAMES[n]} {s4['max_cost'][n]:.4f}" for n in logs) +
                 f" (cap {QUESTION_CAP_USD:.2f}): " + ("passed" if s4["passed"] else "failed"))
    for n in s4["from_tokens"]:
        lines.append(f"  {NAMES[n]} has no cost per record, so it is priced from its tokens (config/prices.json).")
    lines.append("Median cost per question, USD: " + ", ".join(f"{NAMES[n]} {s4['median_cost'][n]:.4f}" for n in logs))
    lines.append("Median seconds per question: " + ", ".join(f"{NAMES[n]} {s4['median_seconds'][n]:.1f}" for n in logs))
    lines.append("Per question (qid, kind, Level 4, Level 3, Level 2; then the Level 4 and Level 3 paths):")
    by3 = {r["qid"]: r for r in logs["level3"]}
    mark = {True: "right", False: "wrong"}
    for r in logs["level4"]:
        q = r["qid"]
        lines.append(f"  {q} {keys[q]['qtype']}: {mark[ok['level4'][q]]}, {mark[ok['level3'][q]]}, "
                     f"{mark[ok['level2'][q]]}; {r.get('path')}, {by3[q].get('path')}"
                     + (f" (Level 4 fallback: {r['fallback']})" if r.get("fallback") else ""))
    return "\n".join(lines)


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Compare the three runs on the M6 set.")
    ap.add_argument("--level4", required=True, help="Level 4 log")
    ap.add_argument("--level3", required=True, help="Level 3 log, AI router as frozen in M5")
    ap.add_argument("--level2", required=True, help="Level 2 log")
    ap.add_argument("--out", required=True, help="result file, never overwritten")
    ap.add_argument("--drop", action="append", default=[],
                    help="a question whose key the owner rejected in the key check (rules, section 7)")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    out = Path(args.out)
    if out.exists():
        print(f"Stopped: {out} exists. Nothing is overwritten.", file=sys.stderr)
        return 2
    paths = {"level4": args.level4, "level3": args.level3, "level2": args.level2}
    for p in paths.values():
        problem = testset.log_mismatch(p, "m6")
        if problem:
            print(f"Stopped: {problem}", file=sys.stderr)
            return 2
    keys = {q["qid"]: q for q in testset.questions("m6", ROOT)}
    logs = {name: c5.read_log(p) for name, p in paths.items()}
    grades = {name: json.loads(c5.grades_path(p).read_text(encoding="utf-8"))["grades"] for name, p in paths.items()}
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    text = report(logs, keys, grades, aliases, drop=args.drop)
    header = " ".join(["scripts/compare_m6_runs.py", "--level4", args.level4, "--level3", args.level3,
                       "--level2", args.level2] + [f"--drop {q}" for q in args.drop])
    out.write_text(header + "\n\n" + text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
