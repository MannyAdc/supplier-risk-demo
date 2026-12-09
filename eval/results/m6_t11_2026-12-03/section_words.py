"""D84's note for T11: how often Level 4's router named a section of the filing as a search word.
Free, no model call. Reads the Level 4 log only. Usage: python section_words.py"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOG = ROOT / "eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl"
SECTION = re.compile(r"\b(?:item\s*\d+[a-z]?|risk factors?|md&a|management's discussion|10-k|annual report)\b", re.I)

rows = [json.loads(line) for line in LOG.open(encoding="utf-8")]
with_terms = [r for r in rows if r.get("terms")]
flagged = [(r["qid"], [t for t in r["terms"] if SECTION.search(t)]) for r in with_terms]
flagged = [(q, t) for q, t in flagged if t]
print(f"{len(rows)} records, {len(with_terms)} with search words, {len(flagged)} with a section word")
for qid, terms in flagged:
    print(f"  {qid}: {terms}")
