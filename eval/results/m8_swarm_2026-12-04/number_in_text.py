"""Free: how many answers hold the right number only in their text, not in the field the scorer reads? (swarm.md)

Usage: python eval/results/m8_swarm_2026-12-04/number_in_text.py

The scorer reads the reply's "value" field for number questions. A reply with an empty field counts as wrong, also when
its text states the right number. Counted after the result was known (review of the pull request), so it is shown next to
the scores and replaces nothing.
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import m8_answers as tool  # noqa: E402
from procrisk import answer, testset  # noqa: E402

NAMES = {"today/1": "today", "today166/1": "today166", "new/1": "new", "new166/1": "new166", "lead/1": "swarm"}
keys = {q["qid"]: q for s in (False, True, "m5", "m6") for q in testset.questions(s, ROOT)}


def in_text(qid: str, text: str) -> bool:
    key, reply = keys[qid], answer.parse_reply(text)
    if key["answer_kind"] != "number" or reply.get("value") is not None:
        return False
    stated = {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*\.?\d*", reply.get("answer") or "")}
    return any(float(x) in stated for x in (key["answer"], *(key.get("alternatives") or [])) if isinstance(x, (int, float)))


right, more = defaultdict(int), defaultdict(list)
for line in (Path(__file__).parent / "replies.jsonl").read_text(encoding="utf-8").splitlines():
    r = json.loads(line) if line else {}
    if r.get("prompt") in NAMES and "text" in r:
        name = NAMES[r["prompt"]]
        if tool.right(tool.key_of(keys[r["qid"]], "swarm"), r["text"]):
            right[name] += 1
        elif in_text(r["qid"], r["text"]):
            more[name].append(r["qid"])
for name in NAMES.values():
    print(f"{name}: {right[name]} right, {right[name] + len(more[name])} with the numbers stated only in the text ({', '.join(more[name]) or 'none'})")
