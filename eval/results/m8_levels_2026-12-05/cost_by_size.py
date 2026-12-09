"""What the AI calls would cost with more companies. Free: only arithmetic on saved runs. Calculated, not tested.

Usage:
    python eval/results/m8_levels_2026-12-05/cost_by_size.py > eval/results/m8_levels_2026-12-05/cost_by_size.txt

- Adding a company: the embedding and the risk themes of its two yearly reports (tokens from docs/DECISIONS.md, the first
  embedding run and the profile run, both for 40 reports).
- A question about one company: Level 2's average of the 40 hidden questions (table.txt). It searches that company only.
- A "which companies" question: Level 3 searches one report of each company, and the AI judges the passages. The cost and the
  time of one report come from the questions on that path in the two saved runs with the AI router. After a "no", the tool
  searches a report again, but its limit of 30 calls skips some of these second searches. With more than 20 companies that limit
  must go, so the skipped ones are added at their average cost.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
REPORTS, PER_COMPANY = 40, 2
EMBEDDING_TOKENS = 4_360_839
PROFILE_TOKENS = (566_215, 68_720)
RUNS = ("20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl", "20261203_0642_level3_deepseek.v3.2_ai_m6.jsonl")
SIZES = (20, 500, 5_000)


def read_cost(many: list) -> dict:
    """Cost and time of one report, as the runs were, and with every second search that the limit of 30 calls skipped."""
    reports = [f for r in many for f in r["filings_searched"]]
    second = [(b["cost_usd"], a["seconds"] + b["seconds"]) for r in many for a, b in zip(r["steps"], r["steps"][1:])
              if a["kind"] == "research" and b["kind"] == "judge"]
    skipped = sum(f["verdict"] != "yes" and f["searches"] == 1 for f in reports)
    usd, seconds = (sum(r[k] for r in many) for k in ("cost_usd", "seconds"))
    more_usd, more_seconds = (skipped * sum(x[i] for x in second) / len(second) for i in (0, 1))
    n = len(reports)
    return {"report_read": usd / n, "report_read_fully": (usd + more_usd) / n, "seconds": seconds / n, "seconds_fully": (seconds + more_seconds) / n}


def costs() -> dict:
    prices = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))["models"]
    llm, emb = prices["deepseek.v3.2"], prices["amazon.titan-embed-text-v2:0"]
    added = (EMBEDDING_TOKENS * emb["input_per_million"] + PROFILE_TOKENS[0] * llm["input_per_million"]
             + PROFILE_TOKENS[1] * llm["output_per_million"]) / 1e6
    rows = [json.loads(x) for f in RUNS for x in (ROOT / "eval" / "runs" / f).read_text(encoding="utf-8").splitlines() if x]
    many = [r for r in rows if r.get("path") == "many"]
    one = float(re.search(r"^\| Level 2 \|.*USD ([\d.]+)", (HERE / "table.txt").read_text(encoding="utf-8"), re.M).group(1))
    return {"report_added": added / REPORTS, "one_company": one, **read_cost(many)}


def which_companies(companies: int) -> float:
    """The tool covers 20 companies now. More need the limit of 30 calls lifted."""
    return companies * costs()["report_read" if companies <= 20 else "report_read_fully"]


def usd(x: float) -> str:
    """Two figures that count, because the numbers behind it are rough."""
    return f"USD {x:.3f}" if x < 0.01 else f"USD {float(f'{x:.2g}'):,.2f}" if x < 10 else f"USD {float(f'{x:.2g}'):,.0f}"


def duration(seconds: float) -> str:
    return f"{seconds:.0f} seconds" if seconds < 90 else f"{seconds / 60:.0f} minutes" if seconds < 5_400 else f"{seconds / 3600:.1f} hours"


def main_text() -> str:
    c = costs()
    rows = [["AI cost", *[f"{n:,} companies" for n in SIZES]], ["---"] * 4,
            ["Adding the companies, once, with two yearly reports each", *[usd(n * PER_COMPANY * c["report_added"]) for n in SIZES]],
            ["A question about one company and one report (Level 2)", *[usd(c["one_company"])] * len(SIZES)],
            ['A "which companies" question (Level 3)', *[usd(which_companies(n)) for n in SIZES]],
            ["The time of that question", *[duration(n * c["seconds" if n <= 20 else "seconds_fully"]) for n in SIZES]]]
    return "\n".join("| " + " | ".join(r) + " |" for r in rows) + "\n"


if __name__ == "__main__":
    print(main_text(), end="")
