"""A standard list of ignored words for the keyword search, against today's list (specs/007-search-tuning/stoplist.md).

Usage (with the database running; free, no model call):
    python scripts/stoplist_test.py

Today's live search (`search_text.level2_text`) runs once with each list, on the same questions, keys, settings,
database and saved question vectors. The rule is in stoplist.md and is not changed after the run. The result goes to
eval/results/stoplist_2026-12-06/result.txt. The tool refuses to run when any stop-list result folder holds a file, so
the test runs once. Counts only: no question, key or phrase is printed.
"""
import argparse
import contextlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import m8_confirm  # noqa: E402
import m8_hidden  # noqa: E402
from procrisk import config, db, hidden_m8, retrieve, search_text, testset  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402
from procrisk.agent import wiring  # noqa: E402

ELEVEN = ("according", "corpus", "recent", "mention", "change", "between", "give", "negative", "number", "decrease", "new")
# The 51-word list these tests ran with, as retrieve._STOP held it until D119 took out the 11 words.
_TESTED = re.compile(r"\b(what|which|how|did|does|was|were|is|the|of|in|its|their|for|by|much|many|"
                     r"report|reported|according|to|10-k|fiscal|year|us|dollars|companies|company|"
                     r"this|corpus|most|recent|mention|change|between|from|and|a|an|give|negative|"
                     r"number|decrease|inc|corp|co|com|new|ltd|plc|holdings)\b", re.I)
_OLD = re.findall(r"[\w-]+", _TESTED.pattern[3:-3])
LISTS = {
    "old": _TESTED,
    "standard": re.compile(r"(?!)"),    # matches nothing: Postgres's own English stop words, and _keyword_query's other rules. It decides
    "trimmed": re.compile(r"\b(" + "|".join(w for w in _OLD if w not in ELEVEN) + r")\b", re.I),   # shown only
}
DIMS, K = 1024, 8
RESULTS = ROOT / "eval" / "results"
RESULT = RESULTS / "stoplist_2026-12-06" / "result.txt"     # the one place of the result
MAX_HARM = 1                            # the standard list may lose at most 1 more than it wins (stoplist.md)


@contextlib.contextmanager
def using(pattern):
    """The keyword search ignores the words of `pattern` while the block runs."""
    before = retrieve._STOP
    retrieve._STOP = pattern
    try:
        yield
    finally:
        retrieve._STOP = before


def decide(r: dict) -> str:
    return "standard" if r["losses"] - r["wins"] <= MAX_HARM else "old"


def older(questions: list, template: bool) -> list:
    """Questions about one company (any company) with a key: every kind from Claude's templates, only the Level 2
    kind otherwise. Same passages count once (m8_confirm.one_per_key)."""
    out = []
    for q in questions:
        t = q.get("tickers") or ([q["ticker"]] if q.get("ticker") else [])
        if len(t) == 1 and q.get("evidence") and (template or q.get("qtype") == "level2"):
            out.append({**q, "tickers": t})
    return m8_confirm.one_per_key(out)


def question_sets() -> dict:
    """Group name to (questions, decides?)."""
    return {
        "hidden M8": (hidden_m8.final(ROOT), True),
        "open M8": (hidden_m8.once(m8_hidden.open_questions()), True),
        "M5": (older(testset.questions("m5", ROOT), template=False), True),
        "M6": (older(testset.questions("m6", ROOT), template=False), True),
        "draft (Claude's templates)": (older(testset.questions(False, ROOT), template=True), False),
        "M2 test": (older(testset.questions(True, ROOT), template=True), False),
    }


def vectors(questions: list, cache: dict) -> dict:
    keys = {q["qid"]: wiring.vector_key(DIMS, q["question"]) for q in questions}
    missing = [k for k in keys.values() if k not in cache]
    if missing:
        raise SystemExit(f"{len(missing)} question vector(s) missing: making them would pay, so the test stops")
    return {qid: cache[k] for qid, k in keys.items()}


def pieces(conn, question: dict, qvec: str, aliases: dict) -> list:
    """What the live search sends to the answer model (D114)."""
    rows, _ = search_text.level2_text(conn, question["question"], qvec, DIMS, K, aliases, exact=True)
    return rows


def run(sets: dict, vecs: dict) -> dict:
    """List name to {question ID: found}."""
    names = m8_hidden.aliases()
    found = {name: {} for name in LISTS}
    with db.connect(config.db_conninfo()) as conn:
        m8_hidden.same_database(conn)
        try:
            m8_hidden.prepare_schema(conn)
            for name, pattern in LISTS.items():
                with using(pattern):
                    for questions, _ in sets.values():
                        for q in questions:
                            found[name][q["qid"]] = lab.found(q, pieces(conn, q, vecs[q["qid"]], names))
        finally:
            conn.rollback()
            conn.execute(f"DROP SCHEMA IF EXISTS {m8_hidden.SCHEMA} CASCADE")
            conn.commit()
    return found


def report(sets: dict, found: dict, aliases: dict) -> list[str]:
    lines = ["The standard list of ignored words (Postgres's own) against today's list (specs/007-search-tuning/stoplist.md).",
             "Text found with today's list, the standard list, and today's list without its 11 question words (shown only);",
             "then the standard list against today's."]
    deciding = []
    for group, (questions, decides) in sets.items():
        ids = [q["qid"] for q in questions]
        if decides:
            deciding += ids
        r = lab.compare({i: found["old"][i] for i in ids}, {i: found["standard"][i] for i in ids})
        n = lambda name: sum(bool(found[name][i]) for i in ids if found["old"][i] is not None)  # noqa: E731
        one = sum(len(retrieve.extract_filters(q["question"], aliases).tickers) == 1 for q in questions)
        lines.append(f"{group} ({'decides' if decides else 'shown'}): of {r['n']}, old {n('old')}, standard {n('standard')}, "
                     f"without the 11 {n('trimmed')}; standard wins {r['wins']}, loses {r['losses']}; "
                     f"{one} of {len(questions)} get up to 24,000 characters")
    r = lab.compare({i: found["old"][i] for i in deciding}, {i: found["standard"][i] for i in deciding})
    lines.append(f"Deciding questions: of {r['n']}, standard wins {r['wins']}, loses {r['losses']}, exact McNemar p = {r['p']:.2g}")
    choice = decide(r)
    lines.append("Rule: " + ("the standard list replaces today's list" if choice == "standard"
                             else "today's list stays, and the docs say that it was shaped by the old questions"))
    return lines


def earlier_results() -> list:
    """Every file in any stop-list result folder, so a run in another folder is refused too."""
    return [f for d in RESULTS.glob("stoplist_*") if d.is_dir() for f in d.iterdir()]


def main(argv=None) -> int:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    if earlier_results():
        print("Stopped: a stop-list result exists already. The test runs once.", file=sys.stderr)
        return 2
    config.load_env()
    sets = question_sets()
    cache = json.loads(m8_hidden.CACHE.read_text(encoding="utf-8"))
    vecs = vectors([q for questions, _ in sets.values() for q in questions], cache)
    text = "\n".join(report(sets, run(sets, vecs), m8_hidden.aliases()))
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
