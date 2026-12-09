"""Time and cost of one question at Levels 2, 3 and 4, from the saved runs on the same 48 hidden questions (D88). Free.

Usage: python eval/results/levels_2026-12-03_m6/cost_time.py > eval/results/levels_2026-12-03_m6/cost_time.txt
"""
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PRICES = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"]
RUNS = {"2": "20261203_0652_level2_deepseek.v3.2_m6.jsonl", "3": "20261203_0642_level3_deepseek.v3.2_ai_m6.jsonl",
        "4": "20261203_0629_level4_deepseek.v3.2_m6.jsonl"}

for level, name in RUNS.items():
    rows = [json.loads(x) for x in (ROOT / "eval" / "runs" / name).read_text(encoding="utf-8").splitlines() if x.strip()]
    rows = [r for r in rows if "qid" in r]
    cost = []
    for r in rows:
        if isinstance(r.get("cost_usd"), (int, float)):
            cost.append(r["cost_usd"])
        else:                                                             # Level 2 logs only the tokens
            p = PRICES[r["model"]]
            cost.append((r["input_tokens"] * p["input_per_million"] + r["output_tokens"] * p["output_per_million"]) / 1e6)
    seconds = [r["seconds"] for r in rows]
    print(f"Level {level}: {len(rows)} questions, average USD {sum(cost) / len(cost):.4f}, median {st.median(seconds):.1f} seconds, "
          f"slowest {max(seconds):.0f} seconds")
