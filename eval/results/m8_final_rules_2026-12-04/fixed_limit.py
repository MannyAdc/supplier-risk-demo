"""Free: does one fixed text limit (as the product would use) find the same as 66% more per question?"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import m8_answers as a  # noqa: E402
from procrisk import db, retrieve  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402

paid = a.paid
a.config.load_env()


def table(label, s, qids, vectors):
    with db.connect(a.config.db_conninfo()) as conn:
        ranked = {q: retrieve.level2(conn, s.questions[q]["question"], json.dumps([float(x) for x in vectors[q]]), 1024, 100, a.ALIASES, exact=True)[0] for q in qids}
    print(label, "average text today", round(st.mean(s.limit[q] for q in qids)), "min", min(s.limit[q] for q in qids), "max", max(s.limit[q] for q in qids))
    res = {}
    for name, lim in (("66% more per question", lambda q: int(s.limit[q] * 1.66)), ("24,000 for every question", lambda q: 24_000)):
        for kind in ("today", "new"):
            f, sent = {}, []
            for q in qids:
                by = {c["chunk_id"]: c for c in ranked[q]}
                rows = [s.rows[i] for i in lab.fill_distinct(s.ranked[q], s.rows, lim(q))] if kind == "new" else [by[i] for i in lab.fill(by, {i: c["text"] for i, c in by.items()}, lim(q))]
                f[q] = lab.found(s.questions[q], rows)
                sent.append(sum(len(c["text"]) for c in rows))
            res[name, kind] = f
            print(f"   {kind}, {name}: found {sum(bool(x) for x in f.values())} of {len(qids)}, sent {round(st.mean(sent))} characters")
    for kind in ("today", "new"):
        c = lab.compare(res["66% more per question", kind], res["24,000 for every question", kind])
        print(f"   {kind}: the fixed limit won {c['wins']} and lost {c['losses']} against the other one")


ga, gd, vec, old, *rest = paid.m8_confirm.load()
table("88 unused:", paid.Search(ga + gd, vec, old, *rest), [q["qid"] for q in ga + gd], vec)
t = paid.Search.tuning()
table("131 tuning:", t, [q for q in t.questions if t.base[q] is not None],
      json.loads((paid.M8 / "today" / "question_vectors.json").read_text(encoding="utf-8")))
