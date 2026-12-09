"""SC-003, the harm check: Level 4 against its baseline, kind by kind (M6 task T8). No model call.

Usage:
    python scripts/harm_check_m6.py --set m5 --new <Level 4 log on the M5 set> --out <file>
    python scripts/harm_check_m6.py --set test --new <Level 4 log on the 50 old questions> --out <file>

The baselines are fixed (specs/005-level3-search/measurement-rules.md section 6):
- the M5 set: the M5 AI router run, eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl (D70).
  Both logs need their grades file beside them (D66).
- the 50 old test questions: the M2 Level 3 test log,
  eval/runs/20261125_2316_level3_deepseek.v3.2_test.jsonl, scored with M2's rules and no grader.

For one set, SC-003 fails when Level 4 gets fewer right answers than its baseline on any kind. The
allowance is 0, because M5 measured no run noise (rules, section 6). Every loss is listed by
question, with the exact McNemar p for the set. SC-003 holds only when it holds on both sets.

M7's SC-B (specs/006-judge-fix/measurement-rules.md, section 3), with its own baseline and allowance:
    python scripts/harm_check_m6.py --m7 --out <file>
The baseline is the same Level 4 with the M6 judge, from scripts/m7_runs.py, on both sets at once. The allowance comes
only from eval/results/m7_allowance.json, written before the unseal. The counting is compare_m7_runs.harm_report. M6's
own use above does not change.
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import route_scoring as rs, testset  # noqa: E402

_spec = importlib.util.spec_from_file_location("compare_m5_runs", ROOT / "scripts" / "compare_m5_runs.py")
c5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(c5)
score_answers = c5.score_answers

BASELINES = {"m5": "eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl",
             "test": "eval/runs/20261125_2316_level3_deepseek.v3.2_test.jsonl"}
SETS = {"m5": "m5", "test": True}


def compare(new_ok: dict, base_ok: dict, keys: dict) -> dict:
    kinds = sorted({k["qtype"] for k in keys.values()})
    per_kind = {}
    for kind in kinds:
        qs = [q for q, k in keys.items() if k["qtype"] == kind]
        per_kind[kind] = (sum(new_ok[q] for q in qs), sum(base_ok[q] for q in qs), len(qs))
    losses = sorted(q for q in keys if base_ok[q] and not new_ok[q])
    gains = sorted(q for q in keys if new_ok[q] and not base_ok[q])
    worse = [k for k, (a, b, _) in per_kind.items() if a < b]
    return {"per_kind": per_kind, "kinds_worse": worse, "losses": losses, "gains": gains,
            "p": rs.mcnemar(len(gains), len(losses)), "passed": not worse}


def overall(per_set: list) -> bool:
    """SC-003 holds only when it holds on both sets."""
    return len(per_set) == 2 and all(per_set)


def results_for(which: str, log, keys: dict, grades: dict, aliases: dict) -> dict:
    if which == "m5":
        return c5.results(log, keys, grades, aliases)        # choice answers through their grades (D66)
    return {r["qid"]: bool(score_answers.correct(keys[r["qid"]], r["reply"], aliases)) for r in log}


def report(which: str, new_log, base_log, keys: dict, grades_new: dict, grades_base: dict, aliases: dict) -> str:
    c5.check_logs({"new": new_log, "baseline": base_log}, keys)
    s = compare(results_for(which, new_log, keys, grades_new, aliases),
                results_for(which, base_log, keys, grades_base, aliases), keys)
    lines = [f"Harm check on the {'M5 set' if which == 'm5' else '50 old test questions'} "
             f"(Level 4 against {BASELINES[which]}):"]
    for kind, (a, b, n) in s["per_kind"].items():
        lines.append(f"  {kind}: Level 4 {a} of {n}, baseline {b} of {n}" + ("  <- fewer" if a < b else ""))
    lines.append(f"  Right only with Level 4: {len(s['gains'])} {s['gains']}")
    lines.append(f"  Right only with the baseline (losses): {len(s['losses'])} {s['losses']}")
    lines.append(f"  Exact McNemar p for the set: {s['p']:.3g}")
    lines.append("  SC-003 on this set: " + ("passed" if s["passed"] else f"failed (fewer on {s['kinds_worse']})"))
    if s["losses"]:
        lines.append("  M5 measured 0 of 18 same-route answers going from right to wrong or back, a weak base "
                     "(95% upper bound about 0.18), so a loss may be run noise. The rule still counts it.")
    lines.append("SC-003 holds only when it holds on both sets.")
    return "\n".join(lines)


def parse_args(argv):
    ap = argparse.ArgumentParser(description="SC-003 harm check for one set, or M7's SC-B with --m7.")
    ap.add_argument("--set", choices=sorted(SETS))
    ap.add_argument("--new", help="the Level 4 log on that set")
    ap.add_argument("--m7", action="store_true", help="M7's SC-B on the logs of scripts/m7_runs.py (M7 task 6)")
    ap.add_argument("--out", required=True, help="result file, never overwritten")
    args = ap.parse_args(argv)
    if args.m7 and (args.set or args.new):
        ap.error("--m7 reads both sets from scripts/m7_runs.py's logs: give no --set or --new")
    if not args.m7 and not (args.set and args.new):
        ap.error("give --set and --new, or --m7")
    return args


def main_m7(out: Path) -> int:
    """M7's SC-B and the rest of SC-C, counted by compare_m7_runs.harm_report."""
    from procrisk import config
    spec = importlib.util.spec_from_file_location("compare_m7_runs", ROOT / "scripts" / "compare_m7_runs.py")
    cm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cm)
    config.load_env()
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    try:
        text = cm.harm_text(config.model("ANSWER_MODEL"), aliases)
    except (ValueError, testset.SealError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
    out.write_text(f"scripts/harm_check_m6.py --m7\n\n{text}\n", encoding="utf-8")
    print(text)
    return 0


def main(argv=None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    out = Path(args.out)
    if out.exists():
        print(f"Stopped: {out} exists. Nothing is overwritten.", file=sys.stderr)
        return 2
    if args.m7:
        return main_m7(out)
    which, base = args.set, ROOT / BASELINES[args.set]
    problem = testset.log_mismatch(args.new, SETS[which])
    if problem:
        print(f"Stopped: {problem}", file=sys.stderr)
        return 2
    keys = {q["qid"]: q for q in testset.questions(SETS[which], ROOT)}
    grades = {}
    if which == "m5":
        grades = {p: json.loads(c5.grades_path(p).read_text(encoding="utf-8"))["grades"] for p in (args.new, base)}
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    text = report(which, c5.read_log(args.new), c5.read_log(base), keys,
                  grades.get(args.new, {}), grades.get(base, {}), aliases)
    out.write_text(f"scripts/harm_check_m6.py --set {which} --new {args.new}\n\n{text}\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
