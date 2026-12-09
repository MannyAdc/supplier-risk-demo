"""Where does Level 3 (AI router run) lose answers on the M5 set? No model call.

For each missed company (many path) or missed year (two-year path): was the filing searched, did a
retrieved chunk (search or research) hold the key's evidence phrase, did the judge say yes, and did
the second search (research) run. Chunk text from data/processed/chunks.jsonl.
"""
import ast
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]   # specs/005-level3-search/analysis/ -> the repository
sys.path.insert(0, str(ROOT / "src"))
from procrisk import testset  # noqa: E402

keys = {q["qid"]: q for q in testset.questions("m5", ROOT)}
chunks = {}
with open(ROOT / "data/processed/chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        chunks[c.get("chunk_id") or c.get("id")] = c.get("text", "")
filings = {f["accession"]: f for f in json.loads((ROOT / "data/filing_list.json").read_text(encoding="utf-8"))}


def lst(v):
    if isinstance(v, list):
        return v
    try:
        return ast.literal_eval(v)
    except Exception:
        return []


def norm(s):
    return " ".join(str(s).lower().split())


run = [json.loads(l) for l in open(ROOT / "eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl", encoding="utf-8")]
grades = json.loads((ROOT / "eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.grades.json").read_text(encoding="utf-8"))["grades"]
cases, tally = [], Counter()
for r in run:
    if r["path"] not in ("many", "two_years"):
        continue
    q = keys[r["qid"]]
    ev = [e if isinstance(e, dict) else ast.literal_eval(e) for e in (q.get("evidence") or [])]
    by_acc = {}
    for s in r["steps"]:
        acc = (s.get("inputs") or {}).get("accession")
        if not acc:
            continue
        d = by_acc.setdefault(acc, {"chunks": set(), "research": False, "verdicts": []})
        if s["kind"] in ("search", "research"):
            d["chunks"] |= set(lst((s.get("outputs") or {}).get("chunk_ids")))
            d["research"] |= s["kind"] == "research"
        if s["kind"] == "judge":
            d["verdicts"].append((s.get("outputs") or {}).get("final_verdict") or (s.get("outputs") or {}).get("verdict"))
    for e in ev:
        acc = e.get("accession")
        if not acc:
            continue
        d = by_acc.get(acc)
        phrase = norm(e.get("phrase", ""))[:60]
        if d is None:
            stage = "filing not searched"
        else:
            found = any(phrase and phrase in norm(chunks.get(c, "")) for c in d["chunks"])
            yes = "yes" in d["verdicts"]
            if yes:
                stage = "judged yes"
            elif found:
                stage = "retrieved, judged no"
            else:
                stage = "not retrieved" + (" (research ran)" if d["research"] else " (no research)")
        tally[stage] += 1
        cases.append((r["qid"], e.get("ticker"), filings.get(acc, {}).get("report_date", "")[:4], stage, acc))

print("Key evidence filings on the per-filing paths, by stage:")
for k, v in tally.most_common():
    print(f"  {k}: {v}")
print()
for c in cases:
    if c[3] != "judged yes":
        print(" ", c[:4])
# The cases, for term_search_sim.py (PR #138 review, finding 4).
(Path(__file__).parent / "loss_cases.json").write_text(json.dumps(
    [{"qid": q, "ticker": t, "year": y, "stage": s, "accession": a} for q, t, y, s, a in cases], indent=1),
    encoding="utf-8")
# The second search's queries.
qs = [(s.get("inputs") or {}).get("queries") for r in run for s in r["steps"] if s["kind"] == "research"]
print("\nresearch steps:", len(qs), "example:", qs[:2])

