"""The word search on the review sheet (D87). Free: reads data/processed/chunks.jsonl, which is
git-ignored, so it runs only where that file exists."""
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
listed = json.loads((ROOT / "data/filing_list.json").read_text(encoding="utf-8"))
fy = {f["accession"]: (f["ticker"], int(f["report_date"][:4])) for f in listed}
hits = defaultdict(lambda: defaultdict(int))
pats = {"earthquake": r"\bearthquakes?\b", "red sea": r"\bRed Sea\b", "deepfake": r"\bdeepfakes?\b",
        "obbb": r"\bOne Big Beautiful Bill\b"}
with open(ROOT / "data/processed/chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        acc = (c.get("chunk_id") or c.get("id")).split(":")[0]
        for name, p in pats.items():
            if re.search(p, c.get("text", ""), re.I):
                hits[name][fy[acc]] += 1
print("earthquake, fiscal 2025 filings:", sorted(t for (t, y) in hits["earthquake"] if y == 2025))
print("red sea, TSLA:", {y: n for (t, y), n in hits["red sea"].items() if t == "TSLA"})
print("deepfake, AAPL:", {y: n for (t, y), n in hits["deepfake"].items() if t == "AAPL"})
print("OBBB by company and year:", sorted(hits["obbb"]))
