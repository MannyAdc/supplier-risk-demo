"""The check of the sealed M7 set (M7 task 4, specs/006-judge-fix/writer-format.md). No model call.

Usage (the separate writer session before the seal, then the owner at the freeze; the building session
never runs it on the sealed file):
    python scripts/check_m7_set.py eval\\sealed_m7\\questions_m7.jsonl

It prints only counts, field names and pass or fail, never a question, a key or a phrase. It passes when:
- every line is a JSON object, and there are 24
- the IDs are exactly M7-B-01 to M7-B-12, M7-M-01 to M7-M-08 and M7-L-01 to M7-L-04
- the kinds are many_two_years 12, many 8 and level2 4, and kind equals expected_path on all 24
- every question has the fields the scripts read (REQUIRED below)
- a many_two_years question has a relation and a not_compared list, and each relation is used 3 times
- a many or many_two_years question has a set key of known tickers, and its evidence uses at most one
  pattern (D86: mixed patterns stop the term count)
- a level2 question has a number or change key, written as a number
- a question with needs_meaning true has a yes_rule
- every question has evidence with an accession and a phrase, unless its key is an empty set (D86)
- the unit rule, as the scorer reads it (D91): exactly 2 of the 4 figure questions name their unit in a
  form `score_answers.unit_scale` reads, their keys are in that unit (under 1e7), and no figure question
  says thousand, million, billion or trillion in a form the scorer does not read
- the scorer's dry run (D86's step, PR #166 review): `score_answers.correct` scores a made-up right
  reply for every key as right, without an error. So no key shape is found after the unseal.
Exit code 0 on pass, 1 on fail.
"""
import importlib.util
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KINDS = {"B": ("many_two_years", 12), "M": ("many", 8), "L": ("level2", 4)}
IDS = sorted(f"M7-{k}-{n:02d}" for k, (_, count) in KINDS.items() for n in range(1, count + 1))
REQUIRED = ("id", "kind", "question", "expected_path", "expected_tickers", "expected_fiscal_years",
            "needs_meaning", "yes_rule", "answer_kind", "answer", "alternatives", "options", "tolerance_abs",
            "evidence")
RELATIONS = ("both", "older_only", "newer_only", "either")
SET_KINDS = ("many", "many_two_years")
UNIT_WORD = re.compile(r"\b(thousand|million|billion|trillion)s?\b", re.I)


def _scorer():
    """scripts/score_answers.py, the scorer itself, so the check and the scorer agree."""
    spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _keys(r) -> list:
    a = r.get("answer")
    key = a.get("change") if isinstance(a, dict) else a
    return [key] + list(r.get("alternatives") or [])


def _right_reply(r, scale: float) -> dict:
    """A made-up reply that keeps the answer contract and gives the key's answer."""
    reply = {"answer": "x", "value": None, "companies": [], "refused": False, "format_error": False}
    a = r.get("answer")
    if r.get("answer_kind") == "set":
        reply["companies"] = list(a) if isinstance(a, list) else []
    elif r.get("answer_kind") == "change" and isinstance(a, dict) and _is_number(a.get("change")):
        reply["value"] = a["change"] * scale
    elif _is_number(a):
        reply["value"] = a * scale
    return reply


def check(lines) -> tuple[list[str], bool]:
    """(printed lines, passed) for the lines of a set file. No line holds a value from the file except
    field names, kinds and counts."""
    sa = _scorer()
    aliases = sa._aliases()
    tickers = set(json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"])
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
    wanted = {kind: count for kind, count in KINDS.values()}
    kinds = Counter(r.get("kind") if r.get("kind") in wanted else "other" for r in rows)
    missing = Counter(f for r in rows for f in REQUIRED if f not in r)
    rules, relations, dry = Counter(), Counter(), Counter()
    unit_figures = 0
    for r in rows:
        kind, ak, question = r.get("kind"), r.get("answer_kind"), str(r.get("question") or "")
        if kind == "many_two_years":
            if r.get("expected_relation") not in RELATIONS:
                rules["bad relation"] += 1
            else:
                relations[r["expected_relation"]] += 1
            if not isinstance(r.get("not_compared"), list):
                rules["many_two_years without a not_compared list"] += 1
        if kind in SET_KINDS:
            if ak != "set" or not isinstance(r.get("answer"), list):
                rules["set question without a set key"] += 1
            elif any(t not in tickers for t in r["answer"]):
                rules["set key with an unknown ticker"] += 1
            patterns = {(e.get("pattern"), e.get("nocase")) for e in (r.get("evidence") or [])
                        if isinstance(e, dict) and "pattern" in e}
            if len(patterns) > 1:
                rules["set evidence with mixed patterns"] += 1
        scale = sa.unit_scale(question)
        if kind == "level2":
            if ak not in ("number", "change"):
                rules["level2 question that is not a number"] += 1
            elif not all(_is_number(k) for k in _keys(r)):
                rules["number key that is not a number"] += 1
            else:
                if scale != 1.0:
                    unit_figures += 1
                    if any(abs(k) >= sa.FULL_UNITS_FLOOR for k in _keys(r)):
                        rules["full-unit key under a unit question"] += 1
                elif UNIT_WORD.search(question):
                    rules["unit word the scorer does not read"] += 1
        if r.get("needs_meaning") is True and not str(r.get("yes_rule") or "").strip():
            rules["needs_meaning without a yes_rule"] += 1
        ev = r.get("evidence")
        empty_set = ak == "set" and r.get("answer") == []
        if not isinstance(ev, list) or (not ev and not empty_set):
            rules["no evidence"] += 1
        elif ev:
            rules["evidence item without accession or phrase"] += sum(
                1 for e in ev if not (isinstance(e, dict) and e.get("accession") and e.get("phrase")))
        q = {**r, "qid": r.get("id")}
        try:
            dry["right" if sa.correct(q, _right_reply(r, scale), aliases) else "wrong"] += 1
        except Exception:                        # its count only, never the error text
            dry["refused"] += 1
    if any(relations[x] != 3 for x in RELATIONS):
        rules["relation not used exactly 3 times"] += 1
    if unit_figures != 2:
        rules["not exactly 2 figure questions with a unit"] += 1
    rules["scorer refuses the key"] += dry["refused"]
    rules["scorer scores its own key wrong"] += dry["wrong"]
    rules = Counter({k: v for k, v in rules.items() if v})
    ids_ok = sorted(str(r.get("id")) for r in rows) == IDS
    same_path = sum(1 for r in rows if r.get("kind") == r.get("expected_path"))
    out = [f"questions: {len(rows) + not_objects}", f"not objects: {not_objects}", f"ids ok: {ids_ok}",
           "kinds: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())),
           f"kind equals expected_path: {same_path}",
           "relations: " + ", ".join(f"{x} {relations[x]}" for x in RELATIONS),
           f"figure questions with a unit: {unit_figures}",
           f"scorer dry run: {dry['right']} of {len(rows)} right",
           "missing fields: " + (", ".join(f"{f}: {n}" for f, n in sorted(missing.items())) or "none"),
           "rules broken: " + (", ".join(f"{k}: {v}" for k, v in sorted(rules.items())) or "none"),
           f"needs_meaning true: {sum(1 for r in rows if r.get('needs_meaning') is True)}"]
    passed = (not_objects == 0 and len(rows) == len(IDS) and ids_ok
              and all(kinds.get(k) == n for k, n in wanted.items()) and same_path == len(IDS)
              and not missing and not rules)
    return out + [f"check: {'pass' if passed else 'fail'}"], passed


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("Give the path of the set file.", file=sys.stderr)
        return 2
    try:
        with open(argv[0], encoding="utf-8") as f:
            lines, passed = check(f.read().splitlines())
    except Exception as e:                     # its name only, never text from the file
        print(f"check: fail ({type(e).__name__})")
        return 1
    print("\n".join(lines))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
