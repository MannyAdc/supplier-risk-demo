"""Compare search settings on the tuning questions, offline (M8 step 3). No database, no model call, free.

Usage:
    python scripts/tune_search.py                    # every named setting below
    python scripts/tune_search.py --folder <path>    # another set of chunks, made in step 3

It reads the files of scripts/m8_export.py. Each line compares one setting with today's search on the same
questions and the same amount of text: questions found, wins, losses, the exact McNemar p, and "new" only when
the setting wins at least 3 more questions than it loses (plan.md). With many settings, some win by luck, so a
single win decides nothing. The confirming questions are never used here.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import searchlab as lab  # noqa: E402

FOLDER = ROOT / "data" / "processed" / "m8_tune" / "today"
SETTINGS = {
    "BM25 instead of Postgres keywords": lab.Setting(),
    "BM25, any year in the question": lab.Setting(years="any"),
    "BM25, vector weight 2": lab.Setting(weights=(2.0, 1.0)),
    "BM25, keyword weight 2": lab.Setting(weights=(1.0, 2.0)),
    "BM25, vectors only": lab.Setting(weights=(1.0, 0.0)),
    "BM25, keywords only": lab.Setting(weights=(0.0, 1.0)),
    "BM25, 20 candidates from each list": lab.Setting(candidates=20),
    "BM25, 200 candidates from each list": lab.Setting(candidates=200),
}


def report(folder, settings=None, today=FOLDER) -> str:
    """The table for the version in `folder`. When that is not today's version, the old search's pieces are
    read from `today`, and each setting also runs with the larger piece of today around each small one."""
    folder = Path(folder)
    data = {n: json.loads((folder / f"{n}.json").read_text(encoding="utf-8"))
            for n in ("questions", "question_vectors", "old_search")}
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    corpus = lab.Corpus.read(folder)
    other = folder.resolve() != Path(today).resolve()
    base = lab.Corpus.read(today) if other else corpus
    runs = [(name, setting, False) for name, setting in (settings or SETTINGS).items()]
    if other:
        runs += [(f"{name}, with the text around it", setting, True) for name, setting, _ in runs]
    lines = [f"{len(data['questions'])} tuning questions. Each setting gets no more text than today's search."]
    for name, setting, around in runs:
        got = lab.run(data["questions"], data["question_vectors"], data["old_search"], corpus, aliases, setting, base, around)
        r = lab.compare(got["old"], got["new"])
        by = defaultdict(lambda: [0, 0, 0])
        for q in data["questions"]:
            if got["old"][q["qid"]] is not None:
                c = by[q["source"]]
                c[0] += bool(got["old"][q["qid"]])
                c[1] += bool(got["new"][q["qid"]])
                c[2] += 1
        groups = "; ".join(f"{s} {c[0]} -> {c[1]} of {c[2]}" for s, c in sorted(by.items()))
        verdict = "new" if lab.choose(r) == "new" else "keep old"
        lines.append(f"{name}: {r['old']} -> {r['new']} of {r['n']}, wins {r['wins']}, losses {r['losses']}, "
                     f"p = {r['p']:.2g}, {verdict} ({groups})")
    return "\n".join(lines)


MIXES = {
    "equal weights": lab.Setting(),
    "vector weight 2": lab.Setting(weights=(2.0, 1.0)),
    "vectors only": lab.Setting(weights=(1.0, 0.0)),
    "vector weight 2, 200 candidates": lab.Setting(weights=(2.0, 1.0), candidates=200),
}


def mixes(root, names, today=FOLDER) -> str:
    """A search over several versions at once (searchlab.run_sizes), for each of MIXES."""
    folders = [Path(root) / n for n in names]
    data = {n: json.loads((Path(today) / f"{n}.json").read_text(encoding="utf-8"))
            for n in ("questions", "question_vectors", "old_search")}
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    base = lab.Corpus.read(today)
    corpora = [base if f.resolve() == Path(today).resolve() else lab.Corpus.read(f) for f in folders]
    lines = [f"{len(data['questions'])} tuning questions, versions {', '.join(names)}. The same text as today's search."]
    for name, setting in MIXES.items():
        got = lab.run_sizes(data["questions"], data["question_vectors"], data["old_search"], corpora, aliases, setting, base)
        r = lab.compare(got["old"], got["new"])
        lines.append(f"{name}: {r['old']} -> {r['new']} of {r['n']}, wins {r['wins']}, losses {r['losses']}, "
                     f"p = {r['p']:.2g}, {'new' if lab.choose(r) == 'new' else 'keep old'}")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Compare search settings on the tuning questions, offline.")
    ap.add_argument("--folder", default=str(FOLDER), help="files of scripts/m8_export.py")
    ap.add_argument("--mix", nargs="+", metavar="VERSION", help="search these versions at once, for example: today tables p500")
    args = ap.parse_args(argv)
    if args.mix:
        print(mixes(FOLDER.parent, args.mix))
        return 0
    if not (Path(args.folder) / "questions.json").exists():
        print(f"Stopped: no export in {args.folder}. Run scripts/m8_export.py first.", file=sys.stderr)
        return 2
    print(report(args.folder))
    return 0


if __name__ == "__main__":
    sys.exit(main())
