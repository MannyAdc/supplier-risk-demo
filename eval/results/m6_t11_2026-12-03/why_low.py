"""Free: why the M6 scores are low. Reads the three T11 logs and the unsealed set. No model call."""
import importlib.util
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from procrisk import testset  # noqa: E402

spec = importlib.util.spec_from_file_location("sa", ROOT / "scripts" / "score_answers.py")
sa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sa)
aliases = sa._aliases()

keys = {q["qid"]: q for q in testset.load(ROOT, "m6")}
LOGS = {"L4": "20261203_0629_level4_deepseek.v3.2_m6", "L3": "20261203_0642_level3_deepseek.v3.2_ai_m6",
        "L2": "20261203_0652_level2_deepseek.v3.2_m6"}


def load(stem):
    rows = {r["qid"]: r for r in map(json.loads, (ROOT / "eval/runs" / f"{stem}.jsonl").open(encoding="utf-8"))}
    for r in rows.values():
        r["reply"] = json.loads(r["reply"]) if isinstance(r["reply"], str) else r["reply"]
        fs = r.get("filings_searched")
        r["filings_searched"] = json.loads(fs) if isinstance(fs, str) else (fs or [])
    return rows


runs = {n: load(s) for n, s in LOGS.items()}

print("== A. Set questions: how close were the lists? (exact match is needed to score right)")
for n, rows in runs.items():
    by = defaultdict(lambda: [0, 0, 0, 0, 0.0, 0.0])  # n, exact, off by one, empty/refused, recall, precision
    for qid, q in keys.items():
        if q["answer_kind"] != "set":
            continue
        rep = rows[qid]["reply"]
        got = sa.to_tickers(rep.get("companies"), aliases) if not rep.get("refused") else set()
        key = set(q["answer"])
        b = by[q["kind"]]
        b[0] += 1
        b[1] += got == key
        b[2] += len(got ^ key) == 1
        b[3] += not got
        b[4] += len(got & key) / len(key) if key else (1.0 if not got else 0.0)
        b[5] += (len(got & key) / len(got)) if got else 0.0
    for kind, (m, ex, one, empty, rec, prec) in sorted(by.items()):
        print(f"  {n} {kind:15} {m:2} set questions: exact {ex}, off by one company {one}, empty or refused {empty},"
              f" mean company recall {rec / m:.2f}, mean precision {prec / m:.2f}")

print("\n== B. Evidence filings (the key says the topic is there): what the per-filing judge said")
for n in ("L4", "L3"):
    c = Counter()
    for qid, q in keys.items():
        r = runs[n][qid]
        v = {f["accession"]: f for f in r["filings_searched"]}
        for acc in {e["accession"] for e in q.get("evidence", [])}:
            if r.get("path") not in ("many", "two_years", "many_two_years"):
                continue
            f = v.get(acc)
            if f is None:
                c["not searched"] += 1
            elif f["verdict"] == "yes":
                c["yes"] += 1
            elif "quote failed" in (f.get("note") or ""):
                c["model said yes, quote check failed"] += 1
            else:
                c[f"verdict {f['verdict']}"] += 1
    total = sum(c.values())
    print(f"  {n}: {total} evidence filings on its per-filing paths: " + ", ".join(f"{k} {v}" for k, v in c.most_common()))

print("\n== C. 'many' kind (one year): filings of companies outside the key judged yes (false yes)")
for n in ("L4", "L3"):
    fy, tot = 0, 0
    for qid, q in keys.items():
        r = runs[n][qid]
        if q["kind"] != "many" or r.get("path") != "many":
            continue
        for f in r["filings_searched"]:
            if f["ticker"] not in q["answer"]:
                tot += 1
                fy += f["verdict"] == "yes"
    print(f"  {n}: {fy} of {tot} non-key filings judged yes")

print("\n== D. All filings judged: notes from the quote check")
for n in ("L4", "L3"):
    notes = Counter((f.get("note") or "") for r in runs[n].values() for f in r["filings_searched"])
    print(f"  {n}:", {k[:70]: v for k, v in notes.most_common(6)})

print("\n== E. Refusals per kind")
for n, rows in runs.items():
    c = Counter(keys[q]["kind"] for q, r in rows.items() if r["reply"].get("refused"))
    print(f"  {n}: {sum(c.values())} refused: {dict(c)}")

print("\n== F. Size of the many_two_years task: filings per question and the yes filings in the key")
for qid, q in keys.items():
    if q["kind"] != "many_two_years":
        continue
    r4 = runs["L4"][qid]
    ok = sa.correct(q, r4["reply"], aliases)
    print(f"  {qid} {r4.get('relation')}: {len(r4['filings_searched'])} filings judged, key companies {len(q['answer'])},"
          f" evidence filings {len({e['accession'] for e in q['evidence']})}, L4 {'right' if ok else 'wrong'}")
