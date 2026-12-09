"""Step 1 of the confirmation: the fixed search setting on companies and questions the tuning never used.

Usage (with the database running; free, reads only):
    python scripts/m8_confirm.py --out eval/results/<name>.txt

The rules are in specs/007-search-tuning/confirm.md and are not changed after the run. Today's real search
(Level 2 in Postgres, 8 pieces) against the fixed setting, with the same text for each question. The result
file is never overwritten, so the test runs once. Counts only: no question text is printed.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, retrieve, testset  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402
from procrisk.agent import wiring  # noqa: E402

M8 = ROOT / "data" / "processed" / "m8_tune"
CONFIRM = ("AMD", "CAT", "COST", "GOOGL", "INTC", "XOM")
SETTING = lab.Setting(weights=(2.0, 1.0), candidates=200)        # fixed in confirm.md
VERSIONS = ("tables", "p500")                                   # with today's pieces
TEMPLATE_SETS = ("draft", "test")                               # every kind. Of m5 and m6, only one-company questions
DIMS, K, MIN_NET = 1024, 8, 3


def groups(sets: dict) -> tuple[list, list]:
    """(A, D): questions about one of the 6 companies, and M2 test questions about one tuning company."""
    a, d = [], []
    for name, questions in sets.items():
        for q in questions:
            t = q.get("tickers") or []
            if len(t) != 1 or not q.get("evidence") or (name not in TEMPLATE_SETS and q["qtype"] != "level2"):
                continue
            if t[0] in CONFIRM:
                a.append(q)
            elif name == "test":
                d.append(q)
    return a, d


def one_per_key(questions: list) -> list:
    """Questions with the same answer passages count once: the first one is kept."""
    seen, out = set(), []
    for q in questions:
        key = frozenset((e["accession"], e.get("phrase") or e.get("pattern")) for e in q["evidence"])
        if key not in seen:
            seen.add(key)
            out.append(q)
    return out


def gate(a: dict, d: dict) -> bool:
    """Are the hidden questions opened? (confirm.md, step 1)"""
    wins, losses = a["wins"] + d["wins"], a["losses"] + d["losses"]
    return wins - losses >= MIN_NET and a["wins"] >= a["losses"]


def load() -> tuple:
    """(group A, group D, question vectors, the chunks today's search sends, the texts, company names)."""
    config.load_env()
    sets = {"draft": testset.questions(False, ROOT), "test": testset.questions(True, ROOT),
            "m5": testset.questions("m5", ROOT), "m6": testset.questions("m6", ROOT)}
    group_a, group_d = (one_per_key(g) for g in groups(sets))
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    cache = json.loads((ROOT / "data" / "processed" / "question_vectors.json").read_text(encoding="utf-8"))
    missing = [q["qid"] for q in group_a + group_d if wiring.vector_key(DIMS, q["question"]) not in cache]
    if missing:
        raise SystemExit(f"Stopped: {len(missing)} question vectors are missing.")
    vectors = {q["qid"]: json.loads(cache[wiring.vector_key(DIMS, q["question"])]) for q in group_a + group_d}
    with db.connect(config.db_conninfo()) as conn:
        old = {q["qid"]: [c["chunk_id"] for c in retrieve.level2(conn, q["question"], cache[wiring.vector_key(DIMS, q["question"])],
                                                                DIMS, K, aliases, exact=True)[0]] for q in group_a + group_d}
    corpora = [lab.Corpus.read(M8 / "today")] + [lab.Corpus.read(M8 / v, M8 / f"{v}_confirm") for v in VERSIONS]
    return group_a, group_d, vectors, old, corpora, aliases


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="result file, never overwritten")
    args = ap.parse_args(argv)
    out = Path(args.out)
    if out.exists():
        print(f"Stopped: {out} exists. The test runs once.", file=sys.stderr)
        return 2
    group_a, group_d, vectors, old, corpora, aliases = load()
    lines = ["Step 1 of specs/007-search-tuning/confirm.md: today's search against the fixed setting, same text per question."]
    results = {}
    for name, questions in (("A: the 6 companies not used for tuning", group_a), ("D: M2 test questions about tuning companies", group_d)):
        got = lab.run_sizes(questions, vectors, old, corpora, aliases, SETTING, corpora[0])
        results[name[0]] = r = lab.compare(got["old"], got["new"])
        lines.append(f"{name}: {r['old']} -> {r['new']} of {r['n']}, wins {r['wins']}, losses {r['losses']}, p = {r['p']:.2g}")
    opens = gate(results["A"], results["D"])
    lines.append("The hidden questions " + ("may be opened (with the owner's yes)" if opens else "stay sealed: today's search stays"))
    text = "\n".join(lines)
    out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
