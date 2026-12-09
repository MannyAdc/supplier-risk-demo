"""Upper-bound simulation of a whole-word term search inside one filing. No model call, no database.

For each real search miss in loss_cases.json (the key's passage was not retrieved), the key's own
word pattern stands in for a term a model might choose. The search is a case-insensitive whole-word
match on the chunk text of that filing, which is what the plan proposes (PR #138 review, finding 3).
Chunks that match are ranked by the number of matches, then by their place in the filing, and the
check is whether the chunk that holds the key's passage is within the first 4 (the cap, plan R2).
Because the term is the key's own, this is an upper bound: a model may choose worse terms.
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]   # specs/005-level3-search/analysis/ -> the repository
sys.path.insert(0, str(ROOT / "src"))
from procrisk import testset  # noqa: E402

CAP = 4
keys = {q["qid"]: q for q in testset.questions("m5", ROOT)}
by_acc = {}
with open(ROOT / "data/processed/chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        by_acc.setdefault(c["accession"], []).append(c)
cases = json.loads((Path(__file__).parent / "loss_cases.json").read_text(encoding="utf-8"))
misses = [c for c in cases if c["stage"].startswith("not retrieved")]


def norm(s):
    return " ".join(str(s).lower().split())


found = within = 0
hits_all = []
for c in misses:
    q = keys[c["qid"]]
    pat = re.compile(q["mention_pattern"], re.I)
    ev = [e if isinstance(e, dict) else ast.literal_eval(e) for e in q.get("evidence") or []]
    phrase = next(norm(e["phrase"])[:60] for e in ev if e.get("accession") == c["accession"])
    chunks = sorted(by_acc[c["accession"]], key=lambda x: x["seq"])
    hits = [x for x in chunks if pat.search(x["text"])]
    ranked = sorted(hits, key=lambda x: (-len(pat.findall(x["text"])), x["seq"]))
    place = next((i for i, x in enumerate(ranked) if phrase in norm(x["text"])), None)
    hits_all.append(len(hits))
    found += place is not None
    within += place is not None and place < CAP
    print(f"{c['qid']} {c['ticker']} {c['year']}: {len(hits)} matching chunks, the key's passage is "
          f"{'not matched' if place is None else 'number ' + str(place + 1)} by rank")
print(f"\nfound by exact term search: {found} of {len(misses)} missed filings; hits per filing: "
      f"min {min(hits_all)}, median {sorted(hits_all)[len(hits_all) // 2]}, max {max(hits_all)}")
print(f"evidence chunk within the first {CAP}: {within} of {len(misses)}")
