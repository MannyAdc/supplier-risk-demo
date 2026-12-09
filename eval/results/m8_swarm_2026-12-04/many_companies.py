"""Free: what would the swarm cost for questions about many companies? Calculated, never run (swarm.md).

Usage: python eval/results/m8_swarm_2026-12-04/many_companies.py

For each question about many companies in the saved M6 runs (in the git-ignored eval/runs/), it takes exactly the
reports that Level 3 or 4 searched. The cost comes from their text, the price, and the characters a token and output
tokens that the swarm of the paid test really used. Next to it stands the measured cost of that level.
"""
import json
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import m8_swarm as s  # noqa: E402

price = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"]["deepseek.v3.2"]
I, O = price["input_per_million"] / 1e6, price["output_per_million"] / 1e6
rows = [json.loads(x) for x in (Path(__file__).parent / "replies.jsonl").read_text(encoding="utf-8").splitlines() if x]
agents = [r for r in rows if r["prompt"] == "part/1"]
lead = [r for r in rows if r["prompt"] == "lead/1"]
note_out = st.mean(r["output_tokens"] for r in agents)
items: dict = {}
for x in (ROOT / "data" / "processed" / "chunks.jsonl").read_text(encoding="utf-8").splitlines():
    if x:
        c = json.loads(x)
        items.setdefault(c["accession"], []).append((c["char_start"], c["item"]))
cut = {}
for x in (ROOT / "data" / "processed" / "filings.jsonl").read_text(encoding="utf-8").splitlines():
    if x:
        r = json.loads(x)
        cut[r["accession"]] = [len(p) for p in s.parts(r["text"], sorted(items[r["accession"]]))]
# characters a token, from the swarm's own calls: the prompt is the part, the question and the instructions
t_in = sum(r["input_tokens"] for r in agents)
chars = sum(cut[r["qid"].split("|")[1]][int(r["qid"].split("|")[2])] for r in agents) + len(agents) * (len(s.AGENT) + 180)
per_token = chars / t_in
print(f"{per_token:.2f} characters a token, {note_out:.0f} output tokens for each agent")
# Level 3 has no path for many companies over two years, so only Level 4 stands next to those.
for level, log, kind, name in ((3, "20261203_0642_level3_deepseek.v3.2_ai_m6", "many", "one year"),
                               (4, "20261203_0629_level4_deepseek.v3.2_m6", "many", "one year"),
                               (4, "20261203_0629_level4_deepseek.v3.2_m6", "many_two_years", "two years")):
    swarm, measured = [], []
    for r in map(json.loads, (ROOT / "eval" / "runs" / f"{log}.jsonl").read_text(encoding="utf-8").splitlines()):
        if r["qtype"] == kind:
            reports = {x["accession"] for x in r["filings_searched"]}
            n = sum(len(cut[a]) for a in reports)
            text = sum(sum(cut[a]) for a in reports) + n * (len(s.AGENT) + 180)
            swarm.append(text / per_token * I + n * note_out * O + st.mean(x["usd"] for x in lead))
            measured.append(r["cost_usd"])
    print(f"Which companies, {name}: {len(swarm)} questions, swarm calculated USD {st.mean(swarm):.2f}, Level {level} measured "
          f"USD {st.mean(measured):.3f}, {sum(swarm) / sum(measured):.0f} times")
