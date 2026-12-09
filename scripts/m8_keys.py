"""The check of the hidden answer keys before the final test (specs/007-search-tuning/key-check.md). No model call, no database.

Usage (after the owner's unseal):
    python scripts/m8_keys.py export 1     # the folder of round 1, and the reports next to it
    python scripts/m8_keys.py check        # the judge runs it until its draft passes, which ends the round
    python scripts/m8_keys.py finish       # after the last round: writes eval/m8_key_check.json, once

Each round has its own folder in data/processed/m8_keys/ (git-ignored). Its judge writes draft.json there, in the form that
key-check.md gives. Nothing printed holds a question, a key or a passage.
"""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import check_m8_set  # noqa: E402
from procrisk import hidden_m8  # noqa: E402

FOLDER = "data/processed/m8_keys"
CLEAN, MAX_ROUNDS, BATCHES = 2, 5, 2
MAX_LEFT_OUT = 8                                                           # of the 40 deciding questions: more, and the test does not run
BLIND = ("id", "question", "ticker", "fiscal_year", "answer_kind")
KEY = BLIND + ("answer", "alternatives", "needs")


def _apply(row: dict, fix: dict) -> dict:
    return {**row, **{k: v for k, v in fix.items() if k != "drops"}}


def merged(rounds: list) -> dict:
    """The corrections of all rounds, field by field. A question that was left out stays out."""
    out: dict = {}
    for fixes in rounds:
        for q, f in fixes.items():
            out[q] = None if f is None or out.get(q, {}) is None else _apply(out.get(q, {}), f)
    return out


def _places(fact: list) -> set:
    return {(p["accession"], p["phrase"]) for p in fact}


def _accepted(r: dict) -> set:
    """Everything in a key that can make an answer or a search right: its answer, the other numbers, and each fact's passages."""
    words = r["answer"] if isinstance(r["answer"], list) else [r["answer"]]
    return ({(n, *p) for n, fact in enumerate(r["needs"]) for p in _places(fact)} | {("answer", w) for w in words}
            | {("alternative", a) for a in r["alternatives"]})


def silent_drops(rows: list, rounds: list) -> list:
    """Questions whose correction removes a part of the key without saying so ("drops": true)."""
    now, bad = {r["id"]: r for r in rows}, []
    for fixes in rounds:
        for q, f in fixes.items():
            if f is not None and q in now:
                new = _apply(now[q], f)
                if _accepted(now[q]) - _accepted(new) and not f.get("drops"):
                    bad.append(q)
                now[q] = new
    return sorted(set(bad))


def only_adds(old: dict, new: dict) -> bool:
    """Did a correction only add accepted wordings, other numbers or passages? The answer itself stays."""
    words = old["answer"] == new["answer"] or (old["answer_kind"] == "terms" and set(old["answer"]) <= set(new["answer"]))
    return (words and set(old["alternatives"]) <= set(new["alternatives"]) and len(old["needs"]) == len(new["needs"])
            and all(_places(a) <= _places(b) for a, b in zip(old["needs"], new["needs"])))


def _hash(fixes: dict) -> str:
    return hashlib.sha256(json.dumps(fixes, sort_keys=True).encode()).hexdigest()


def read_rounds(root: Path) -> list:
    """Each finished round's corrections. Refuses a round that read other keys than the corrections before it give."""
    out: list = []
    while (file := root / FOLDER / f"round_{len(out) + 1}" / "fixes.json").exists():
        if (file.parent / "read.txt").read_text(encoding="utf-8") != _hash(merged(out)):
            raise hidden_m8.HiddenError(f"a correction before round {len(out) + 1} changed after that round")
        out.append(json.loads(file.read_text(encoding="utf-8")))
    return out


def ended(rounds: list) -> bool:
    return len(rounds) == MAX_ROUNDS or (len(rounds) >= CLEAN and not any(rounds[-CLEAN:]))


def form_ok(rows: list, rounds: list) -> bool:
    """Every corrected key fits the format, and nothing was dropped silently. A question left out keeps its old key here."""
    fixes = merged(rounds)
    hidden_m8.corrected(rows, fixes)                                       # refuses a correction that is not allowed
    lines, ok = check_m8_set.check([json.dumps(_apply(r, fixes.get(r["id"]) or {})) for r in rows], "hidden", check_m8_set.load_texts())
    drops = silent_drops(rows, rounds)
    print("\n".join([*lines, f"parts of a key dropped without saying so: {', '.join(drops) or 'none'}"]))
    return ok and not drops


def export(root: Path, number: int) -> int:
    rounds, rows = read_rounds(root), hidden_m8.load(root)
    if number != len(rounds) + 1 or ended(rounds) or (root / hidden_m8.KEYS).exists():
        print(f"Round {number} cannot start: {len(rounds)} rounds are finished.", file=sys.stderr)
        return 1
    if not form_ok(rows, rounds):
        return 1
    fixes, texts = merged(rounds), check_m8_set.load_texts()
    folder, rows = root / FOLDER / f"round_{number}", hidden_m8.corrected(rows, fixes)
    if folder.exists():                                                    # a round that stopped before its judge finished
        shutil.rmtree(folder)
    for part, name, fields in (("answer", "questions", BLIND), ("keys", "keys", KEY)):
        (folder / part).mkdir(parents=True)
        for n in range(BATCHES):
            (folder / part / f"{name}_{n + 1}.jsonl").write_text(
                "".join(json.dumps({f: r[f] for f in fields}, ensure_ascii=False) + "\n" for r in rows[n::BATCHES]), encoding="utf-8")
    (folder / "read.txt").write_text(_hash(fixes), encoding="utf-8")
    reports = root / FOLDER / "filings"
    reports.mkdir(exist_ok=True)
    for accession, t in texts.items():
        if t["ticker"] in {r["ticker"] for r in rows}:
            (reports / f"{t['ticker']}_{t['fiscal_year']}.txt").write_text(f"Accession {accession}\n\n{t['text']}", encoding="utf-8")
    print(f"Round {number}: {len(rows)} questions in {BATCHES} batches")
    return 0


def _ids(file: Path) -> set:
    """The question IDs in a file. None in a file that cannot be read, so it counts as unfinished and is named."""
    try:
        return {json.loads(line)["id"] for line in file.read_text(encoding="utf-8-sig").splitlines() if line.strip()}
    except (ValueError, KeyError, TypeError):
        return set()


def unfinished(folder: Path) -> list:
    """Files of the answering and attacking agents that do not have a line for every question they were given."""
    return [f"{made}_{n + 1}" for part, given, made in (("answer", "questions", "answers"), ("keys", "keys", "attacks")) for n in range(BATCHES)
            if not (file := folder / part / f"{made}_{n + 1}.jsonl").exists() or _ids(folder / part / f"{given}_{n + 1}.jsonl") - _ids(file)]


def check(root: Path) -> int:
    """Checks the judge's draft of the running round. Only a draft that passes becomes fixes.json and ends the round."""
    try:
        rounds = read_rounds(root)
        draft = root / FOLDER / f"round_{len(rounds) + 1}" / "draft.json"
        if missing := unfinished(draft.parent):
            print(f"check: fail, questions are missing or unreadable in {', '.join(missing)}. Start this round again with export.", file=sys.stderr)
            return 1
        if not form_ok(hidden_m8.load(root), [*rounds, json.loads(draft.read_text(encoding="utf-8"))]):
            return 1
    except hidden_m8.HiddenError as e:
        print(f"check: fail ({e})", file=sys.stderr)
        return 1
    except Exception as e:                                                 # its name only, never text from the file
        print(f"check: fail ({type(e).__name__})", file=sys.stderr)
        return 1
    draft.replace(draft.with_name("fixes.json"))
    print(f"Round {len(rounds) + 1} is finished")
    return 0


def last_round(rows: list, rounds: list) -> dict:
    """After 5 rounds without two clean ones: what the last round found wrong is left out, unless it only added to the key."""
    before = {r["id"]: r for r in hidden_m8.corrected(rows, merged(rounds[:-1]))}
    return {q: None for q, f in rounds[-1].items() if f is None or q not in before or not only_adds(before[q], _apply(before[q], f))}


def finish(root: Path) -> int:
    record_file = root / hidden_m8.KEYS
    if record_file.exists():
        print("The key check is finished. The keys do not change any more.", file=sys.stderr)
        return 1
    try:
        rounds, rows = read_rounds(root), hidden_m8.load(root)
        wrong = [len(r) for r in rounds]
        if not ended(rounds):
            print(f"Not finished: keys with a mistake in each round: {wrong}. The last {CLEAN} must be 0.", file=sys.stderr)
            return 1
        if not form_ok(rows, rounds):
            return 1
        fixes = merged(rounds) | (last_round(rows, rounds) if any(rounds[-CLEAN:]) else {})
        out = sorted(q for q, f in fixes.items() if f is None)
        if sum(q.startswith("M8-C-") for q in out) > MAX_LEFT_OUT:
            print(f"{len(out)} questions are left out. The final test does not run, and today's search stays (key-check.md).", file=sys.stderr)
            return 1
    except hidden_m8.HiddenError as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 1
    data = json.dumps(fixes, ensure_ascii=False, indent=1).encode("utf-8")
    (root / FOLDER / "fixes_final.json").write_bytes(data)
    record = {"file": f"{FOLDER}/fixes_final.json", "sha256": hashlib.sha256(data).hexdigest(), "keys_with_a_mistake_per_round": wrong,
              "corrected": sorted(q for q, f in fixes.items() if f is not None), "left_out": out}
    record_file.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"Key check finished: {len(record['corrected'])} keys corrected, {len(out)} questions left out. Commit {hidden_m8.KEYS} now.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("export", "check", "finish"))
    ap.add_argument("round", type=int, nargs="?", default=1)
    args = ap.parse_args(argv)
    return {"export": lambda: export(ROOT, args.round), "check": lambda: check(ROOT), "finish": lambda: finish(ROOT)}[args.step]()


if __name__ == "__main__":
    sys.exit(main())
