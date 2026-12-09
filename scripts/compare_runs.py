"""Compare a Level 3 run log with a Level 2 run log on the same questions. No model calls.

Usage:
    python scripts/compare_runs.py eval/runs/<level3 log> eval/runs/<level2 log> [--test-set | --m5-set]

The keys are the development questions, or with --test-set the test set's keys, or with
--m5-set the M5 set's keys, loaded through the seal check (D29, D65).

Prints the paths, the correct count per type, SC-001, the questions whose result changed,
the judge steps with a cleaned or rejected chunk id, the model calls per type, and the cost
per type for both levels. Cost always comes from the logged tokens and config/prices.json,
because Level 2 logs have no cost field. Used for the T018 results file (PR #28 review).
"""
import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import testset  # noqa: E402

_spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
score_answers = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(score_answers)


def read_log(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _correct(q, record) -> bool:
    return bool(record.get("reply")) and score_answers.correct(q, record["reply"])


def correct_by_type(log, keys) -> dict:
    out = {}
    for r in log:
        right, total = out.get(r["qtype"], (0, 0))
        out[r["qtype"]] = (right + _correct(keys[r["qid"]], r), total + 1)
    return dict(sorted(out.items()))


def changed(base, new, keys) -> list[tuple]:
    """(qid, right in base, right in new) for each question whose result differs."""
    before = {r["qid"]: _correct(keys[r["qid"]], r) for r in base}
    out = []
    for r in new:
        now = _correct(keys[r["qid"]], r)
        if r["qid"] in before and before[r["qid"]] != now:
            out.append((r["qid"], before[r["qid"]], now))
    return out


def sc001(log, keys) -> dict:
    """Two-year mention questions: "both" and "only the newer year", (right, total) each.

    A two-year question is picked by its fields, as score_answers.quote_support does, not by its
    id, so test-set ids work too (PR #31 review). On the development set this picks the same 15
    questions as the old "R-mention" id prefix.
    """
    out = {"both": [0, 0], "only_newer": [0, 0]}
    for r in log:
        q = keys[r["qid"]]
        if not (q.get("answer_kind") == "choice" and len(q.get("fiscal_years") or []) == 2):
            continue
        group = "both" if q["answer"] == "both" else (
            "only_newer" if q["answer"] == f"only fiscal {q['fiscal_years'][1]}" else None)
        if group:
            out[group][0] += _correct(q, r)
            out[group][1] += 1
    return {k: tuple(v) for k, v in out.items()}


def cost_by_type(log, price) -> dict:
    out = {}
    for r in log:
        usd = r["input_tokens"] * price["input_per_million"] / 1e6 + r["output_tokens"] * price["output_per_million"] / 1e6
        out[r["qtype"]] = out.get(r["qtype"], 0.0) + usd
    return dict(sorted(out.items()))


def paths(log) -> dict:
    out = {}
    for r in log:
        out[r.get("path")] = out.get(r.get("path"), 0) + 1
    return dict(sorted(out.items()))


def calls_by_type(log) -> dict:
    out = {}
    for r in log:
        out[r["qtype"]] = out.get(r["qtype"], 0) + r.get("calls", 0)
    return dict(sorted(out.items()))


def judge_counts(log) -> dict:
    cleaned = rejected = 0
    for r in log:
        for s in r.get("steps", []):
            o = s.get("outputs", {})
            if s.get("kind") != "judge":
                continue
            if "reason" in o or "raw" in o:
                rejected += 1
            elif "model_chunk_id" in o:
                cleaned += 1
    return {"cleaned": cleaned, "rejected": rejected}


def report(level3_path, level2_path, keys, price) -> str:
    l3, l2 = read_log(level3_path), read_log(level2_path)
    lines = [f"Paths: {paths(l3)}"]
    ok = correct_by_type(l3, keys)
    lines.append("Correct per type (Level 3): " + ", ".join(f"{t} {a} of {b}" for t, (a, b) in ok.items()))
    s = sc001(l3, keys)
    lines.append(f"SC-001: both {s['both'][0]} of {s['both'][1]}, only newer year {s['only_newer'][0]} "
                 f"of {s['only_newer'][1]}")
    lines.append("Questions whose result changed against Level 2:")
    for qid, before, now in changed(l2, l3, keys):
        lines.append(f"  {qid}: Level 2 {'right' if before else 'wrong'}, Level 3 {'right' if now else 'wrong'}")
    j = judge_counts(l3)
    lines.append(f"Judge steps with a cleaned chunk id: {j['cleaned']}. Rejected judge replies: {j['rejected']}.")
    c3, c2, calls = cost_by_type(l3, price), cost_by_type(l2, price), calls_by_type(l3)
    lines.append("Cost per type in USD, from tokens (Level 2 / Level 3, Level 3 model calls):")
    for t in sorted(c3):
        lines.append(f"  {t}: {c2.get(t, 0.0):.4f} / {c3[t]:.4f} ({calls.get(t, 0)} calls)")
    lines.append(f"Total: Level 2 USD {sum(c2.values()):.4f}, Level 3 USD {sum(c3.values()):.4f} "
                 f"({sum(calls.values())} calls)")
    return "\n".join(lines)


def parse_args(argv):
    ap = argparse.ArgumentParser(description="Compare a Level 3 log with a Level 2 log.")
    ap.add_argument("level3_log")
    ap.add_argument("level2_log")
    sets = ap.add_mutually_exclusive_group()
    sets.add_argument("--test-set", action="store_true", help="use the M2 test set's keys")
    sets.add_argument("--m5-set", action="store_true", help="use the M5 set's keys")
    sets.add_argument("--m6-set", action="store_true", help="refused: use scripts/compare_m6_runs.py")
    return ap.parse_args(argv)


def load_keys(test_set: bool | str) -> dict:
    return {q["qid"]: q for q in testset.questions(test_set, ROOT)}


def main() -> int:
    args = parse_args(sys.argv[1:])
    if args.m5_set:
        # D66: on the M5 set a choice answer is read only through the grader's grade, which this
        # script does not read. scripts/compare_m5_runs.py compares the M5 runs.
        print("Stopped: use scripts/compare_m5_runs.py for the M5 set (it reads the grades).", file=sys.stderr)
        return 2
    if args.m6_set:
        # The same reason for the M6 set (M6 task T8).
        print("Stopped: use scripts/compare_m6_runs.py for the M6 set (it reads the grades).", file=sys.stderr)
        return 2
    args.test_set = testset.which(args)
    for log in (args.level3_log, args.level2_log):
        problem = testset.log_mismatch(log, args.test_set)
        if problem:
            print(f"Stopped: {problem}", file=sys.stderr)
            return 2
    keys = load_keys(args.test_set)
    model = read_log(args.level3_log)[0]["model"]
    price = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"][model]
    print(report(args.level3_log, args.level2_log, keys, price))
    return 0


if __name__ == "__main__":
    sys.exit(main())
