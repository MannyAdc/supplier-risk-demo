"""Free: which pass rules can decide something on 40 hidden questions? Bootstrap from questions not used for tuning, counts only."""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import m8_answers as a  # noqa: E402
from procrisk import db, retrieve  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402

paid = a.paid
a.config.load_env()


def found_all(s, qids, vectors, old):
    with db.connect(a.config.db_conninfo()) as conn:
        ranked = {q: retrieve.level2(conn, s.questions[q]["question"], json.dumps([float(x) for x in vectors[q]]), 1024, 100, a.ALIASES, exact=True)[0] for q in qids}
    out = {}
    for name, share, new in (("A today", 1.0, 0), ("B today166", 1.66, 0), ("C new", 1.0, 1), ("D new166", 1.66, 1)):
        out[name] = {}
        for q in qids:
            limit = int(s.limit[q] * share)
            by = {c["chunk_id"]: c for c in ranked[q]}
            rows = [s.rows[i] for i in lab.fill_distinct(s.ranked[q], s.rows, limit)] if new else [by[i] for i in lab.fill(by, {i: c["text"] for i, c in by.items()}, limit)]
            out[name][q] = bool(lab.found(s.questions[q], rows))
    return out


ga, gd, vec, old, *rest = paid.m8_confirm.load()
s = paid.Search(ga + gd, vec, old, *rest)
unused = found_all(s, [q["qid"] for q in ga + gd], vec, old)
t = paid.Search.tuning()
read = {n: json.loads((paid.M8 / "today" / f"{n}.json").read_text(encoding="utf-8")) for n in ("question_vectors", "old_search")}
openq = [q for q in t.questions if q.startswith("M8-T")]
opened = found_all(t, openq, read["question_vectors"], read["old_search"])
for label, f in (("88 unused", unused), ("20 open M8 questions (tuned on)", opened)):
    print(label, {n: sum(v.values()) for n, v in f.items()})
    for x, y in (("A today", "C new"), ("A today", "D new166"), ("B today166", "D new166"), ("A today", "B today166")):
        w, l = sum(f[y][q] and not f[x][q] for q in f[x]), sum(f[x][q] and not f[y][q] for q in f[x])
        print(f"   {y} against {x}: won {w}, lost {l}")

rng = random.Random(1)
N = 4000


def power(f, x, y, rule, n=40, mix=0.0):
    """Share of samples of n questions in which the rule holds. `mix`: chance that a question's two results swap (a truly equal search)."""
    qs = list(f[x])
    hit = 0
    for _ in range(N):
        w = l = 0
        for q in rng.choices(qs, k=n):
            p, r = f[x][q], f[y][q]
            if mix and rng.random() < 0.5:
                p, r = r, p
            w += r and not p
            l += p and not r
        hit += rule(w, l)
    return hit / N


rules = {"net win >= 4 (approved)": lambda w, l: w - l >= 4, "net win >= 2": lambda w, l: w - l >= 2, "net win >= 1": lambda w, l: w - l >= 1,
         "not worse (net >= 0)": lambda w, l: w >= l, "loses at most 1 more": lambda w, l: l - w <= 1}
for label, f in (("as on the 88 unused", unused), ("as on the 20 open", opened)):
    for x, y in (("A today", "C new"), ("A today", "D new166"), ("B today166", "D new166")):
        print(f"{label}: {y} against {x}")
        for name, rule in rules.items():
            print(f"   {name}: really as good as seen {power(f, x, y, rule):.0%}, really equal {power(f, x, y, rule, mix=1):.0%}, really as much worse {power(f, y, x, rule):.0%}")
