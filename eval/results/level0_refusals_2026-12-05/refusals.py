"""Why Level 0 (no search) refuses. Free: it reads saved runs only.

Usage:
    python eval/results/level0_refusals_2026-12-05/refusals.py > eval/results/level0_refusals_2026-12-05/refusals.txt

The answer instructions say "refused: true if the excerpts do not contain the answer" (src/procrisk/answer.py). Level 0 gets
no excerpts, and its own note asks for an answer from memory. So many refusals may come from that instruction, not from what the
model knows. A refusal counts here when its answer mentions the excerpts.
"""
import json
from pathlib import Path

RUNS = Path(__file__).resolve().parents[3] / "eval" / "runs"
SETS = (("99 draft questions", "20261125_0646_level0_deepseek.v3.2.jsonl"), ("148 draft questions", "20261125_0919_level0_deepseek.v3.2.jsonl"),
        ("50 sealed questions", "20261125_2218_level0_deepseek.v3.2_test.jsonl"))


def main_text() -> str:
    out = []
    for name, file in SETS:
        rows = [json.loads(x) for x in (RUNS / file).read_text(encoding="utf-8").splitlines() if x]
        refused = [r["reply"] for r in rows if (r["reply"] or {}).get("refused")]
        named = sum("excerpt" in str(r.get("answer", "")).lower() for r in refused)
        out.append(f"{name}: {named} of {len(refused)} refusals name the missing text\n")
    return "".join(out)


if __name__ == "__main__":
    print(main_text(), end="")
