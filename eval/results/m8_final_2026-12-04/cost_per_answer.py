"""The average cost of an answer in the final test, from its saved replies (git-ignored). Counts and costs only, no question.

Usage: python eval/results/m8_final_2026-12-04/cost_per_answer.py > eval/results/m8_final_2026-12-04/cost_per_answer.txt
"""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
rows = [json.loads(x) for x in (ROOT / "data" / "processed" / "m8_hidden" / "replies.jsonl").read_text(encoding="utf-8").splitlines() if x]
first = defaultdict(list)
for r in rows:
    if r["prompt"].endswith("/1"):                                   # the first run of each version, without the repeats
        first[r["prompt"][:-2]].append(r)
for version in ("today", "today24", "new24"):
    decisive = [r for r in first[version] if r["qid"].startswith("M8-C-")]
    print(f"{version}: {len(decisive)} deciding questions, average USD {sum(r['usd'] for r in decisive) / len(decisive):.4f} an answer, "
          f"{sum(r['input_tokens'] for r in decisive) / len(decisive):.0f} input tokens")
