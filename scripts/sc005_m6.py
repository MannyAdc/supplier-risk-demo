"""SC-005: passages not retrieved, per searched evidence filing (M6 task T8). No model call.

Usage:
    python scripts/sc005_m6.py --m5-check
    python scripts/sc005_m6.py --level4 <log> --level3 <log> --m6-set --out <file> [--drop <qid>]

The counter is the one in specs/005-level3-search/analysis/loss_analysis.py, with the same phrase
match (the first 60 characters of the key's evidence phrase, lower case, spaces joined, found in a
chunk's text). It adds the chunks Level 4 shows the judge: the word-search hits ("terms" steps) and
the Level 4 second search ("research" steps, whose chunk_ids hold its word-search hits too). Each
evidence filing of a question on a per-filing path gets one stage:
- "judged yes": the judge said yes on that filing
- "retrieved, judged no": a chunk the judge saw holds the phrase, but no yes
- "not retrieved (research ran)" or "not retrieved (no research)": no chunk the judge saw holds it
- "filing not searched": the run has no step for that filing
The rate is "not retrieved" over the searched evidence filings (all but "filing not searched").

--m5-check runs the counter on the M5 AI router run, as analysis.md did. It must print analysis.md
section 2's figures: judged yes 68, not retrieved 15 with research and 3 without, not searched 9,
retrieved but judged no 3. Specs/005-level3-search/measurement-rules.md section 2 fixes how SC-005
is decided: on the questions that both runs took on a per-filing path, Level 4's rate must be lower
than Level 3's, with and without M6-L-12.

Chunk text comes from data/processed/chunks.jsonl, which is git-ignored, so this runs only where
that file exists.
"""
import argparse
import ast
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import testset  # noqa: E402

PER_FILING = ("many", "two_years", "many_two_years")
APART = "M6-L-12"
M5_RUN = "eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl"


def norm(s) -> str:
    return " ".join(str(s).lower().split())


def lst(v) -> list:
    if isinstance(v, list):
        return v
    try:
        return ast.literal_eval(v)
    except Exception:
        return []


def seen(record: dict) -> dict:
    """accession -> the chunks the judge saw, whether the second search ran, and the verdicts."""
    by_acc = {}
    for s in record.get("steps", []):
        acc = (s.get("inputs") or {}).get("accession")
        if not acc:
            continue
        d = by_acc.setdefault(acc, {"chunks": set(), "research": False, "verdicts": []})
        out = s.get("outputs") or {}
        if s["kind"] in ("search", "research"):
            d["chunks"] |= set(lst(out.get("chunk_ids")))
            d["research"] |= s["kind"] == "research"
        if s["kind"] == "terms":
            d["chunks"] |= set(lst(out.get("shown")))
        if s["kind"] == "judge":
            d["verdicts"].append(out.get("final_verdict") or out.get("verdict"))
    return by_acc


def stage(e: dict, by_acc: dict, chunk_text: dict) -> str:
    d = by_acc.get(e.get("accession"))
    if d is None:
        return "filing not searched"
    phrase = norm(e.get("phrase", ""))[:60]
    if "yes" in d["verdicts"]:
        return "judged yes"
    if any(phrase and phrase in norm(chunk_text.get(c, "")) for c in d["chunks"]):
        return "retrieved, judged no"
    return "not retrieved" + (" (research ran)" if d["research"] else " (no research)")


def tally(log, keys: dict, chunk_text: dict, only=None) -> Counter:
    t = Counter()
    for r in log:
        if r.get("path") not in PER_FILING or (only is not None and r["qid"] not in only):
            continue
        by_acc = seen(r)
        for e in keys[r["qid"]].get("evidence") or []:
            e = e if isinstance(e, dict) else ast.literal_eval(e)
            if e.get("accession"):
                t[stage(e, by_acc, chunk_text)] += 1
    return t


def rate(t: Counter) -> tuple:
    """(not retrieved, searched evidence filings)."""
    missed = sum(v for k, v in t.items() if k.startswith("not retrieved"))
    return missed, sum(t.values()) - t.get("filing not searched", 0)


def shared_per_filing(log4, log3) -> list:
    per3 = {r["qid"] for r in log3 if r.get("path") in PER_FILING}
    return sorted(r["qid"] for r in log4 if r.get("path") in PER_FILING and r["qid"] in per3)


def passed(r4: tuple, r3: tuple) -> bool:
    """Level 4's rate is lower than Level 3's. With no searched filing on either side, it fails."""
    if not r4[1] or not r3[1]:
        return False
    return r4[0] / r4[1] < r3[0] / r3[1]


def load_chunks(path=ROOT / "data" / "processed" / "chunks.jsonl") -> dict:
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            out[c.get("chunk_id") or c.get("id")] = c.get("text", "")
    return out


def _read(path) -> list:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _show(t: Counter) -> str:
    missed, searched = rate(t)
    share = f"{missed / searched:.3f}" if searched else "none searched"
    return ", ".join(f"{k} {v}" for k, v in sorted(t.items())) + f"; not retrieved {missed} of {searched} ({share})"


def m5_check() -> str:
    keys = {q["qid"]: q for q in testset.questions("m5", ROOT)}
    return "M5 AI router run, per-filing paths: " + _show(tally(_read(ROOT / M5_RUN), keys, load_chunks()))


def report(log4, log3, keys: dict, chunk_text: dict, drop=()) -> str:
    unknown = [q for q in drop if q not in keys]
    if unknown:
        raise ValueError(f"--drop {unknown}: not a question of the set")
    lines, verdicts = [], []
    for title, excluded in (("All questions", set(drop)), (f"Without {APART}", set(drop) | {APART})):
        shared = [q for q in shared_per_filing(log4, log3) if q not in excluded]
        t4, t3 = tally(log4, keys, chunk_text, set(shared)), tally(log3, keys, chunk_text, set(shared))
        ok = passed(rate(t4), rate(t3))
        verdicts.append(ok)
        lines += [f"{title}, on the {len(shared)} questions both runs took on a per-filing path:",
                  f"  Level 4: {_show(t4)}", f"  Level 3: {_show(t3)}",
                  "  SC-005 here: " + ("passed" if ok else "failed")]
    lines.append("Overall, SC-005: " + ("passed" if all(verdicts) else "failed") +
                 " (it must pass with and without M6-L-12)")
    for name, log in (("Level 4", log4), ("Level 3", log3)):
        rows = [r for r in log if r["qid"] not in drop]
        lines.append(f"{name}, all its own per-filing questions (shown, does not decide): "
                     + _show(tally(rows, keys, chunk_text)))
    return "\n".join(lines)


def parse_args(argv):
    ap = argparse.ArgumentParser(description="SC-005 on the M6 set, or the M5 check.")
    ap.add_argument("--m5-check", action="store_true", help="run the counter on the M5 AI router run")
    ap.add_argument("--level4")
    ap.add_argument("--level3")
    ap.add_argument("--m6-set", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--drop", action="append", default=[])
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.m5_check:
        print(m5_check())
        return 0
    if not (args.m6_set and args.level4 and args.level3 and args.out):
        print("Give --m5-check, or --level4, --level3, --m6-set and --out.", file=sys.stderr)
        return 2
    out = Path(args.out)
    if out.exists():
        print(f"Stopped: {out} exists. Nothing is overwritten.", file=sys.stderr)
        return 2
    for p in (args.level4, args.level3):
        problem = testset.log_mismatch(p, "m6")
        if problem:
            print(f"Stopped: {problem}", file=sys.stderr)
            return 2
    keys = {q["qid"]: q for q in testset.questions("m6", ROOT)}
    text = report(_read(args.level4), _read(args.level3), keys, load_chunks(), drop=args.drop)
    out.write_text(f"scripts/sc005_m6.py --level4 {args.level4} --level3 {args.level3}\n\n{text}\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
