"""The standard list in the other searches that use it (specs/007-search-tuning/stoplist_reports.md).

Usage (with the database running; free, no model call):
    python scripts/stoplist_reports.py

For today's list and the standard list, on the same questions, keys, settings, database and saved question vectors:
A, the first search of each report (Levels 3 and 4); B, Level 3's second search after a miss; C, Level 2's own
search. The rule is in the design and is not changed after the run. The result goes to
eval/results/stoplist_reports_2026-12-06/result.txt, and the tool refuses to run when that folder holds a file.
Counts only: no question, key or phrase is printed.
"""
import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import m8_hidden  # noqa: E402
import stoplist_test as st  # noqa: E402
from procrisk import config, db, questions as qmod, retrieve, route_scoring, search_text, testset  # noqa: E402
from procrisk.agent import nodes  # noqa: E402

RESULT = ROOT / "eval" / "results" / "stoplist_reports_2026-12-06" / "result.txt"
DIMS, K = 1024, 8
SEARCHES = ("A", "B", "C")


def evidence_rule(question: dict, e: dict) -> dict:
    """What a piece must hold for this key's report to count as found (the design, "What counts as found")."""
    if e.get("pattern"):
        return {"accession": e["accession"], "pattern": e["pattern"], "nocase": bool(e.get("nocase"))}
    if question.get("mention_pattern") and question.get("needs_meaning") is False:
        return {"accession": e["accession"], "pattern": question["mention_pattern"], "nocase": True}
    return {"accession": e["accession"], "phrase": e["phrase"]}


def key_found(rule: dict, chunks: list) -> bool:
    """A piece of the key's own report, from any Item, holds the evidence. A table row also needs its year in
    the piece, as in searchlab.found."""
    return any(c["accession"] == rule["accession"] and qmod.chunk_matches(c["text"], rule)
               and (rule.get("pattern") or st.lab._year_shown(rule["phrase"], c)) for c in chunks)


def select(rows: list, aliases: dict) -> list:
    """Every question with a key, except "neither" questions."""
    return [r for r in rows if r.get("evidence") and str(r.get("answer")).strip().lower() != "neither"]


def in_c(question: dict, aliases: dict) -> bool:
    """C leaves out one-company questions of the Level 2 kind: the first test measured them on that search."""
    return not (question.get("qtype") == "level2" and len(retrieve.extract_filters(question["question"], aliases).tickers) == 1)


def pairs(rows: list) -> list:
    """One pair for each question and report, with every rule that can show the report."""
    out = []
    for r in rows:
        by_report: dict = {}
        for e in r["evidence"]:
            by_report.setdefault(e["accession"], []).append(evidence_rule(r, e))
        out += [{"qid": r["qid"], "question": r["question"], "accession": a, "rules": rules} for a, rules in by_report.items()]
    return out


def second_search(queries: list, accession: str, seen: tuple, keyword_search) -> list:
    """Level 3's second search of a report, by its own function (nodes.research_filing)."""
    finding = replace(nodes.Finding(accession, "", 0), searches=1, seen=seen)
    _, new, _ = nodes.research_filing(finding, queries, keyword_search)
    return new or []


def clear_harm(r: dict) -> bool:
    """The standard list loses at least 2 more pairs than it wins, with an exact McNemar p below 0.05."""
    return r["losses"] - r["wins"] >= 2 and route_scoring.mcnemar(r["wins"], r["losses"]) < 0.05


def decide_all(results: dict) -> str:
    """The standard list passes unless it shows clear harm in any search."""
    return "old" if any(clear_harm(results[s]) for s in SEARCHES) else "standard"


def question_set() -> list:
    names = m8_hidden.aliases()
    return select(testset.questions("m5", ROOT), names) + select(testset.questions("m6", ROOT), names)


def run(rows: list, vecs: dict) -> dict:
    """List name to search to {pair key: found}."""
    names = m8_hidden.aliases()
    all_pairs = pairs(rows)
    found = {name: {s: {} for s in SEARCHES} for name in st.LISTS}
    with db.connect(config.db_conninfo()) as conn:
        m8_hidden.same_database(conn)
        keyword_search = nodes.make_keyword_search(conn, K)
        for name, pattern in st.LISTS.items():
            with st.using(pattern):
                level2 = {r["qid"]: search_text.level2_text(conn, r["question"], vecs[r["qid"]], DIMS, K, names)[0]
                          for r in rows if in_c(r, names)}
                for p in all_pairs:
                    key = (p["qid"], p["accession"])
                    first = nodes.make_search(conn, vecs[p["qid"]], DIMS, K, names)(p["question"], p["accession"])
                    a = any(key_found(rule, first) for rule in p["rules"])
                    b = a
                    if not a:
                        seen = tuple(c["chunk_id"] for c in first)
                        new = second_search(nodes.research_queries(p["question"], names), p["accession"], seen, keyword_search)
                        b = any(key_found(rule, new) for rule in p["rules"])
                    found[name]["A"][key] = a
                    found[name]["B"][key] = b
                    if p["qid"] in level2:
                        found[name]["C"][key] = any(key_found(rule, level2[p["qid"]]) for rule in p["rules"])
    return found


def report(rows: list, found: dict, aliases: dict) -> list:
    c_rows = [r for r in rows if in_c(r, aliases)]
    one = sum(len(retrieve.extract_filters(r["question"], aliases).tickers) == 1 for r in c_rows)
    n_pairs = len(found["old"]["A"])
    lines = ["The standard list (Postgres's own) against today's list in the other searches (stoplist_reports.md).",
             f"{len(rows)} questions, {n_pairs} pairs of a question and a report in A and B. C has {len(c_rows)} questions "
             f"and {len(found['old']['C'])} pairs: {one} questions get up to 24,000 characters and {len(c_rows) - one} the best 8 pieces."]
    results = {}
    for s, label in (("A", "A, first search of each report"), ("B", "B, Level 3 with its second search"),
                     ("C", "C, Level 2's own search")):
        r = st.lab.compare(found["old"][s], found["standard"][s])
        results[s] = r
        n = lambda name: sum(bool(v) for v in found[name][s].values())  # noqa: E731
        lines.append(f"{label}: of {r['n']}, old {n('old')}, standard {n('standard')}, without the 11 {n('trimmed')}; "
                     f"standard wins {r['wins']}, loses {r['losses']}, exact McNemar p = {r['p']:.2g}, "
                     f"{'clear harm' if clear_harm(r) else 'no clear harm'}"
                     f"{'; too few changes to judge' if r['wins'] + r['losses'] < 6 else ''}")
    choice = decide_all(results)
    lines.append("Rule: " + ("no clear harm in any search, so the standard list passes" if choice == "standard"
                             else "today's list stays: the standard list showed clear harm in at least one search"))
    return lines


def main(argv=None) -> int:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    if RESULT.parent.exists() and any(RESULT.parent.iterdir()):
        print("Stopped: a result exists already. The test runs once.", file=sys.stderr)
        return 2
    config.load_env()
    rows = question_set()
    cache = json.loads(m8_hidden.CACHE.read_text(encoding="utf-8"))
    vecs = st.vectors(rows, cache)
    text = "\n".join(report(rows, run(rows, vecs), m8_hidden.aliases()))
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
