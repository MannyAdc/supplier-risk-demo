"""Free: would today's search find the needed text too, if it sent more of it? (specs/007-search-tuning/answers.md)

Usage (with the database running, reads only):
    python eval/results/m8_answers_2026-12-04/today_more_text.py

Today's real search (Level 2 in Postgres), its ranked list cut at a share of the text it sends today, question by
question, against the new search. First the questions of the paid answer test, which the new setting was chosen
on, then the 88 questions of step 1 of confirm.md, which it was not. It counts text found, not right answers.
The limit counts the text of the pieces, not the short header of each piece. Counts only.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import m8_answers as a  # noqa: E402
from procrisk import db, retrieve  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402

paid = a.paid


def compare(name: str, s, questions: list, vectors: dict, old_search: dict) -> None:
    with db.connect(a.config.db_conninfo()) as conn:
        ranked = {q: retrieve.level2(conn, s.questions[q]["question"], json.dumps([float(x) for x in vectors[q]]), 1024, 100,
                                     a.ALIASES, exact=True)[0] for q in questions}
    changed = sum([c["chunk_id"] for c in ranked[q][:8]] != old_search[q] for q in questions)
    if changed:
        raise SystemExit(f"Stopped: today's search now sends other pieces for {changed} questions.")

    def found(share, new):
        out = {}
        for q, rows in ranked.items():
            by, limit = {c["chunk_id"]: c for c in rows}, int(s.limit[q] * share)
            out[q] = lab.found(s.questions[q], [s.rows[i] for i in lab.fill_distinct(s.ranked[q], s.rows, limit)] if new else
                               [by[i] for i in lab.fill(by, {i: c["text"] for i, c in by.items()}, limit)])
        return out

    print(f"{name}: {len(questions)} questions")
    for x, y in ((1.0, 1.0), (1.16, 1.16), (1.66, 1.66), (1.66, 1.0)):
        r = lab.compare(found(x, False), found(y, True))
        print(f"  today's search with {x:.0%} of today's text finds {r['old']}, the new one with {y:.0%} finds {r['new']} "
              f"(won {r['wins']}, lost {r['losses']}, p = {r['p']:.2g})")


a.config.load_env()
read = {n: json.loads((paid.M8 / "today" / f"{n}.json").read_text(encoding="utf-8")) for n in ("question_vectors", "old_search")}
compare("Questions of the paid answer test (used for tuning)", paid.Search.tuning(), list(a.Test().keys), read["question_vectors"], read["old_search"])
group_a, group_d, vectors, old, *rest = paid.m8_confirm.load()
compare("Step 1 questions (not used for tuning)", paid.Search(group_a + group_d, vectors, old, *rest), [q["qid"] for q in group_a + group_d], vectors, old)
