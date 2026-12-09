"""The owner's first check on the sealed M6 set, at the freeze (M6 task T10, D85). No model call.

Usage (the owner runs it; the building session never does):
    python scripts/check_m6_set.py eval\\sealed_m6\\questions_m6.jsonl

It prints only counts, field names and pass or fail, never a question, a key or a phrase
(PR #155 review, finding 4). It passes when:
- every line is a JSON object, and there are 48
- the IDs are exactly M6-M-01 to M6-L-12 (writer-format.md), which the owner's key check relies on
- each kind has 12 questions, and kind equals expected_path on all 48
- every question has the fields the scripts read: REQUIRED below
- a choice key has options, a many_two_years question has a relation and a not_compared list
- every question has at least one evidence item, and each item has an accession and a phrase
Exit code 0 on pass, 1 on fail.
"""
import json
import sys
from collections import Counter

KINDS = {"M": "many", "T": "two_years", "B": "many_two_years", "L": "level2"}
IDS = sorted(f"M6-{k}-{n:02d}" for k in KINDS for n in range(1, 13))
REQUIRED = ("id", "kind", "question", "expected_path", "expected_tickers", "expected_fiscal_years",
            "needs_meaning", "answer_kind", "answer", "alternatives", "options", "tolerance_abs", "evidence")
RELATIONS = ("both", "older_only", "newer_only", "either")


def check(lines) -> tuple[list[str], bool]:
    """(printed lines, passed) for the lines of a set file. No line holds a value from the file except
    field names, kinds and counts."""
    rows, not_objects = [], 0
    for line in lines:
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except ValueError:
            r = None
        if isinstance(r, dict):
            rows.append(r)
        else:
            not_objects += 1
    kinds = Counter(r.get("kind") if r.get("kind") in KINDS.values() else "other" for r in rows)
    missing = Counter(f for r in rows for f in REQUIRED if f not in r)
    rules = Counter()
    for r in rows:
        if r.get("answer_kind") == "choice" and not r.get("options"):
            rules["choice without options"] += 1
        if r.get("kind") == "many_two_years":
            if r.get("expected_relation") not in RELATIONS:
                rules["bad relation"] += 1
            if not isinstance(r.get("not_compared"), list):
                rules["many_two_years without a not_compared list"] += 1
        ev = r.get("evidence")
        if not isinstance(ev, list) or not ev:
            rules["no evidence"] += 1
        else:
            rules["evidence item without accession or phrase"] += sum(
                1 for e in ev if not (isinstance(e, dict) and e.get("accession") and e.get("phrase")))
    rules = Counter({k: v for k, v in rules.items() if v})
    evidence = [e for r in rows for e in (r.get("evidence") if isinstance(r.get("evidence"), list) else [])
                if isinstance(e, dict)]
    ids_ok = sorted(str(r.get("id")) for r in rows) == IDS
    same_path = sum(1 for r in rows if r.get("kind") == r.get("expected_path"))
    out = [f"questions: {len(rows) + not_objects}", f"not objects: {not_objects}", f"ids ok: {ids_ok}",
           "kinds: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())),
           f"kind equals expected_path: {same_path}",
           "missing fields: " + (", ".join(f"{f}: {n}" for f, n in sorted(missing.items())) or "none"),
           "rules broken: " + (", ".join(f"{k}: {v}" for k, v in sorted(rules.items())) or "none"),
           f"evidence items: {len(evidence)}",
           "evidence fields: " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(k for e in evidence for k in e).items())),
           "fields: " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(k for r in rows for k in r).items())),
           f"needs_meaning true: {sum(1 for r in rows if r.get('needs_meaning') is True)}"]
    passed = (not_objects == 0 and len(rows) == 48 and ids_ok and all(kinds.get(k) == 12 for k in KINDS.values())
              and same_path == 48 and not missing and not rules)
    return out + [f"check 1: {'pass' if passed else 'fail'}"], passed


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("Give the path of the set file.", file=sys.stderr)
        return 2
    try:
        with open(argv[0], encoding="utf-8") as f:
            lines, passed = check(f.read().splitlines())
    except Exception as e:                     # its name only, never text from the file
        print(f"check 1: fail ({type(e).__name__})")
        return 1
    print("\n".join(lines))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
