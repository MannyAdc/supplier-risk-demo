"""M5 task S6: the small development run with the AI router (docs/DECISIONS.md D62).

The figures in D62 must match the two run logs: the stopped run (a Bedrock read timeout) and
the rerun of the four questions it did not finish.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STOPPED = ROOT / "eval/runs/20261201_1439_level3_deepseek.v3.2.jsonl"
RERUN = ROOT / "eval/runs/20261201_1446_level3_deepseek.v3.2.jsonl"


def rows(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def d62():
    text = (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8")
    return text.split("## D62.")[1].split("\n## ")[0]


def test_both_logs_are_kept():
    assert len(rows(STOPPED)) == 3 and rows(STOPPED)[-1]["failed"] is True
    assert len(rows(RERUN)) == 4 and not any(r["failed"] for r in rows(RERUN))


def test_d62_gives_the_logged_calls_and_cost():
    text = d62()
    for path in (STOPPED, RERUN):
        rs = rows(path)
        calls = sum(r["calls"] for r in rs)
        usd = sum(r["cost_usd"] for r in rs)
        assert f"{calls} model calls" in text, (path.name, calls)
        assert f"USD {usd:.4f}" in text, (path.name, usd)
    total = sum(r["cost_usd"] for p in (STOPPED, RERUN) for r in rows(p))
    assert f"USD {total:.4f} in all" in text


def table_row(text, qid):
    line = next(l for l in text.splitlines() if l.startswith(f"| `{qid}` |"))
    return [c.strip() for c in line.strip("|").split("|")]


def test_d62_gives_each_router_choice_in_its_own_row():
    # PR #123 review, finding 3: each path, company list, year list and token pair is tied to its row.
    text = d62()
    done = [r for p in (STOPPED, RERUN) for r in rows(p) if not r["failed"]]
    assert len(done) == 6
    for r in done:
        assert r["router"] == "ai" and r["fallback"] == ""
        step = r["steps"][0]
        _, path, who, tokens = table_row(text, r["qid"])
        assert path == r["path"], r["qid"]
        tickers = ", ".join(step["outputs"]["tickers"]) or "none"
        years = " and ".join(str(y) for y in step["outputs"]["fiscal_years"]) or "none"
        assert who == f"{tickers}, {years}", (r["qid"], who)
        assert tokens == f"{step['input_tokens']}, {step['output_tokens']}", r["qid"]


def test_d62_tags_its_sources():
    # PR #123 review, findings 1 and 4.
    text = d62()
    assert "console output" in text and "not in a committed file" in text
    assert '"Yes, run it"' in text and '"Yes, rerun the 4"' in text and "the owner's words in chat" in text
    assert "USD 0.0504" in text and "USD 0.0111" in text and "USD 0.1755" in text
    assert round(0.0504 - sum(r["cost_usd"] for r in rows(STOPPED)), 4) == 0.0111


def test_d62_says_what_the_run_does_not_show():
    text = d62()
    for needle in ("ReadTimeoutError", "rule 6", "not a measurement", "S8", "[tested"):
        assert needle in text, needle
