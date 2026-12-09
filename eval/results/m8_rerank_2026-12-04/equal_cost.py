"""Free: re-ranking against the search alone at the same cost per question (rerank.md).

Usage:
    python eval/results/m8_rerank_2026-12-04/equal_cost.py            # the 131 tuning questions, first prompt
    python eval/results/m8_rerank_2026-12-04/equal_cost.py --confirm  # the 88 confirming ones, second prompt, needs the database

Costs: the real re-ranking calls, and the answer model's input price for the text sent (4.1 characters a token).
It reads the saved replies. Counts only.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import m8_rerank as t  # noqa: E402
from procrisk import rerank  # noqa: E402
from procrisk import searchlab as lab  # noqa: E402

REPLIES = Path(__file__).resolve().parent / "replies.jsonl"
CONFIRM = "--confirm" in sys.argv[1:]
if CONFIRM:
    a, d, *rest = t.m8_confirm.load()
    s, prompt, shares = t.Search(a + d, *rest), 2, (0.5, 0.75, 1.0)
else:
    s, prompt, shares = t.Search.tuning(), 1, (0.5, 1.0)
model = next(iter(t.MODELS))
lines = [r for r in t._lines(REPLIES) if r["model"] == model and r.get("prompt", 1) == prompt and r["qid"] in s.questions]
call = sum(r["usd"] for r in lines) / len(lines)
order = {r["qid"]: rerank.reorder(s.ranked[r["qid"]], s.pools[r["qid"]], rerank.picks(r["text"], len(s.pools[r["qid"]]))) for r in lines}
price = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"]["deepseek.v3.2"]["input_per_million"] / 1e6
full = dict(s.limit)
today = sum(full.values()) / len(full) / 4.1 * price


def results(ranked, share):
    s.limit = {q: int(n * share) for q, n in full.items()}
    return {q: s.found(q, ranked[q]) for q in order}


print(f"One re-ranking call: USD {call:.5f}. Today's text read by the answer model: USD {today:.5f}.")
for share in (0.5, 0.75, 1.0, 1.16, 1.33, 1.66, 2.0):
    print(f"search alone, {share:.0%} of today's text: {sum(map(bool, results(s.ranked, share).values()))} of {len(order)}, USD {today * share:.5f}")
for share in shares:
    cost = today * share + call
    c = lab.compare(results(s.ranked, cost / today), results(order, share))
    print(f"re-ranking, {share:.0%} of today's text: {c['new']}, USD {cost:.5f}. Search alone at that cost "
          f"({cost / today:.0%} of the text): {c['old']}. Re-ranking won {c['wins']}, lost {c['losses']}")
