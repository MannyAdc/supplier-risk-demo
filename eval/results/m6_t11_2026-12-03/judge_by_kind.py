"""Free: Level 4's judge on evidence filings, by kind and by relation, and by older or newer year."""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from procrisk import testset  # noqa: E402

keys = {q["qid"]: q for q in testset.load(ROOT, "m6")}
rows = {r["qid"]: r for r in map(json.loads, (ROOT / "eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl").open(encoding="utf-8"))}
tab = defaultdict(lambda: [0, 0])
for qid, q in keys.items():
    r = rows[qid]
    fs = r["filings_searched"]
    fs = json.loads(fs) if isinstance(fs, str) else (fs or [])
    v = {f["accession"]: f for f in fs}
    years = sorted({f["fiscal_year"] for f in fs if f["ticker"] in {e["ticker"] for e in q["evidence"]}})
    for e in q["evidence"]:
        f = v.get(e["accession"])
        if not f:
            continue
        label = q["kind"] if q["kind"] != "many_two_years" else f"many_two_years {r.get('relation')}"
        if q["kind"] in ("many_two_years", "two_years"):
            pair = sorted(x["fiscal_year"] for x in fs if x["ticker"] == f["ticker"])
            label += " (older year)" if f["fiscal_year"] == pair[0] else " (newer year)"
        tab[label][0] += 1
        tab[label][1] += f["verdict"] == "yes"
for k, (n, y) in sorted(tab.items()):
    print(f"  {k:42} evidence filings {n:3}, judged yes {y:3} ({y / n:.0%})")
