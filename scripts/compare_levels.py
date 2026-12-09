"""The levels side by side, kind by kind, from the logs of scripts/m7_runs.py (specs/006-judge-fix/measurement-rules.md,
section 3, "The levels, side by side"). No model call, and no overall winner.

Usage:
    python scripts/compare_levels.py --set older --out <file>    # the 146 older questions: the M6, M5 and old test sets
    python scripts/compare_levels.py --set m7 --out <file>       # the 24 hidden questions, after the unseal

On the older questions Level 4 is shown with the M6 judge, also if the M7 judge becomes the default, so the table does not
depend on M7's result. It gives counts with no "better", because the search and Level 4 were shaped on many of these
questions (D111). On the new set, "Level 4 beats Level 3" is said only with the M7 judge, for each kind of list question
on its own, with an exact McNemar p below 0.025 (two kinds).
"""
import argparse
import importlib.util
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from procrisk import testset  # noqa: E402

_spec = importlib.util.spec_from_file_location("compare_m7_runs", ROOT / "scripts" / "compare_m7_runs.py")
cm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cm)
runs = cm.runs

GROUPS = {"older": ("m6", "m5", "test"), "m7": ("m7",)}
NAMES = {"L0": "Level 0", "L1": "Level 1", "L2": "Level 2", "L2-8": "Level 2, 8 passages", "L3": "Level 3",
         "L4-m6": "Level 4, M6 judge", "L4-m7": "Level 4, M7 judge"}
SET_NAMES = {"m6": "M6 set", "m5": "M5 set", "test": "50 old test questions", "m7": "new hidden set"}
P_LIMIT = 0.05 / 2


def shown(group: str) -> tuple:
    """The levels in the table. The older questions show Level 4 with the M6 judge only."""
    return runs.VARIANTS if group == "m7" else runs.VARIANTS[:-1]


def rows_for(which: str, rows: dict, keys: dict, ok: dict, variants: tuple) -> list[str]:
    out = []
    for kind in sorted({k["qtype"] for k in keys.values()}):
        qs = [q for q in keys if keys[q]["qtype"] == kind]
        out += [f"{SET_NAMES[which]}, kind {kind}: {len(qs)} questions",
                "| Level | Right | Refused | Cost of an answer, median | Cost, highest | Time, median |", "|---|---|---|---|---|---|"]
        for v in variants:
            r = [rows[v][q] for q in qs]
            refused = sum(bool(x["reply"].get("refused")) for x in r)
            costs = [x["cost_usd"] for x in r]
            out.append(f"| {NAMES[v]} | {sum(ok[v][q] for q in qs)} of {len(qs)} | {refused} | USD {statistics.median(costs):.4f} "
                       f"| USD {max(costs):.4f} | {statistics.median(x['seconds'] for x in r):.1f} seconds |")
    return out


def beats(ok4: dict, ok3: dict, keys: dict) -> list[str]:
    """Level 4 with the M7 judge against Level 3, for each kind of list question on its own."""
    out = []
    for kind in cm.LIST_KINDS:
        qs = [q for q in keys if keys[q]["qtype"] == kind]
        only4, only3, p = cm.paired(ok4, ok3, qs)
        said = "Level 4 beats Level 3" if only4 > only3 and p < P_LIMIT else "no clear difference"
        note = " Level 3 has no path for these questions, so a win here is expected." if kind == "many_two_years" else ""
        out.append(f"{kind} ({len(qs)}): right only with Level 4 (M7 judge) {only4}, only with Level 3 {only3}, "
                   f"exact McNemar p = {p:.3g}: {said}.{note}")
    return out


def report(group: str, per_set: dict, drop=()) -> str:
    """per_set: set to (rows by level, keys, grades by level, aliases). `drop`: questions left out of every result after the
    owner's checks, by ID (rules, section 5)."""
    unknown = [q for q in drop if not any(q in keys for _, keys, _, _ in per_set.values())]
    if unknown:
        raise ValueError(f"--drop {unknown}: not a question of the set")
    variants = shown(group)
    out = [f"Left out after the owner's checks: {', '.join(sorted(drop))}"] if drop else []
    for which, (rows, keys, grades, aliases) in per_set.items():
        keys = {q: k for q, k in keys.items() if q not in drop}
        ok = {v: cm.right(which, rows[v], keys, grades[v], aliases) for v in variants}
        out += rows_for(which, rows, keys, ok, variants)
        out.append(f"{SET_NAMES[which]}, shown next to the scorer, decides nothing: right_or_stated takes "
                   + ", ".join(f"{NAMES[v]} {cm.lenient(rows[v], keys, which, ok[v])}" for v in variants))
        if group == "m7":
            out += beats(ok["L4-m7"], ok["L3"], keys)
    if group == "older":
        out.append("The search and Level 4 were shaped on many of these questions, so these counts are no fresh test (D111).")
    out.append("Level 1 gets 8 passages. Level 2 gets more text on questions about one company, and Level 2 with 8 passages shows "
               "the same search with 8 passages.")
    return "\n".join(out)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="The levels side by side, kind by kind.")
    ap.add_argument("--set", choices=sorted(GROUPS), required=True)
    ap.add_argument("--out", required=True, help="result file, never overwritten")
    ap.add_argument("--drop", action="append", default=[], help="a question left out after the owner's checks (rules, section 5)")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    from procrisk import config
    args = parse_args(argv)
    if Path(args.out).exists():
        print(f"Stopped: {args.out} exists. Nothing is overwritten.", file=sys.stderr)
        return 2
    config.load_env()
    model = config.model("ANSWER_MODEL")
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    per_set = {}
    try:
        for which in GROUPS[args.set]:
            keys = {q["qid"]: q for q in testset.questions(runs.SETS[which], ROOT)}
            rows = {v: cm.answers(which, v, model) for v in shown(args.set)}
            grades = {v: cm.grades_of(runs.log_path(v, which)) for v in shown(args.set)}
            per_set[which] = (rows, keys, grades, aliases)
        text = report(args.set, per_set, drop=args.drop)
    except (ValueError, testset.SealError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 2
    header = " ".join([f"scripts/compare_levels.py --set {args.set}"] + [f"--drop {q}" for q in args.drop])
    Path(args.out).write_text(f"{header}\n\n{text}\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
