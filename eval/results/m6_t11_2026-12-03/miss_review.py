"""The miss review of T11: every question Level 4 got wrong on the M6 set. Free, no model call.

For each miss it prints the kind, the path, the router's words and relation, the key, the reply's
answer, and for each evidence filing the judge's verdict. It also counts the chunks of that filing
the router's words reach (termsearch.term_pattern, Level 4's own word search), so a miss can be
sorted into "the words did not reach the passage" or "the words reached it and the judge said no".
It reads the git-ignored M6 set (through testset.load) and data/processed/chunks.jsonl, so it runs
only where those exist. Usage: python miss_review.py
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import termsearch, testset  # noqa: E402

LOG = ROOT / "eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl"
keys = {q["qid"]: q for q in testset.load(ROOT, "m6")}
rows = {r["qid"]: r for r in map(json.loads, LOG.open(encoding="utf-8"))}

# Right or wrong per question, from the comparison the frozen tools wrote.
wrong = []
for line in (HERE / "compare.md").read_text(encoding="utf-8").splitlines():
    m = re.match(r"\s+(M6-\w-\d\d) \w+: (right|wrong),", line)
    if m and m.group(2) == "wrong" and m.group(1) not in wrong:
        wrong.append(m.group(1))

listed = json.loads((ROOT / "data/filing_list.json").read_text(encoding="utf-8"))
name = {f["accession"]: f"{f['ticker']} {f['report_date'][:4]}" for f in listed}
chunks = defaultdict(list)
with open(ROOT / "data/processed/chunks.jsonl", encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        chunks[(c.get("chunk_id") or c.get("id")).split(":")[0]].append(c.get("text", ""))


def as_list(v):
    return json.loads(v) if isinstance(v, str) else (v or [])


def hits(acc, terms):
    """Chunks of one filing that any of the words match, with Level 4's own pattern
    (termsearch.term_pattern, matched without regard to case, as termsearch.search does in Postgres)."""
    pats = [re.compile(termsearch.term_pattern(w), re.I) for w in termsearch.usable(terms)]
    return sum(1 for t in chunks[acc] if any(p.search(t) for p in pats))


print(f"Level 4 wrong answers: {len(wrong)} of {len(keys)}")
for qid in wrong:
    q, r = keys[qid], rows[qid]
    reply = json.loads(r["reply"]) if isinstance(r["reply"], str) else r["reply"]
    terms = r.get("terms") or []
    print(f"\n{qid} {q['kind']} path={r['path']} relation={r.get('relation')} terms={terms}")
    print(f"  key: {json.dumps(q['answer'])[:200]}")
    print(f"  reply: refused={reply.get('refused')} checked_no={reply.get('checked_no', False)} "
          f"companies={reply.get('companies')} value={reply.get('value')}")
    print(f"  answer: {(reply.get('answer') or '')[:220]}")
    found = {f["accession"]: f for f in as_list(r.get("filings_searched"))}
    for e in q.get("evidence", []):
        acc = e["accession"]
        f = found.get(acc, {})
        note = f" note: {f['note']}" if f.get("note") else ""
        print(f"  evidence {name.get(acc, acc)}: verdict={f.get('verdict', 'not searched')}, "
              f"chunks the words reach={hits(acc, terms) if terms else 'no words'}{note}")
