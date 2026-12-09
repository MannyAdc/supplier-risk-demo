"""The owner's tiny test (3 Dec 2026, D89): does a one-filing note fix the judge's lost "yes" on the new path?

Same chunks as the logged judge step, two calls per filing: A = the question as in the run, B = the same
question plus a short general note. So a flip from A to B comes from the note alone.
Lost: key filings the judge said "no" to. Controls: filings the key says do not mention the topic
(the dropped year or the not-yet year), which must stay "no".
--plan is free. --confirm-cost calls the ANSWER_MODEL, one attempt each, and stops before USD 0.05.
COSTS MONEY with --confirm-cost: AGENTS.md rule 6. It ran once, with the owner's yes; its output is
judge_probe_result.json beside it (a new run would overwrite it).

Committed after the run (PR #163 review): the root is now relative, and it reads the tracked M6 Level 4
log (eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl) instead of a local copy of it. The note,
the targets and the calls are unchanged.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LOG = ROOT / "eval" / "runs" / "20261203_0629_level4_deepseek.v3.2_m6.jsonl"
sys.path.insert(0, str(ROOT / "src"))
from procrisk import answer, config, db, embed, termsearch, testset  # noqa: E402
from procrisk.agent import nodes  # noqa: E402
from procrisk.agent.budget import load_prices  # noqa: E402

CAP_USD = 0.05
NOTE = "\n\n" + "You see one filing only. Decide only whether this filing mentions what the question is about. Do not judge conditions about other years, other filings or other companies: the tool checks those itself."  # noqa: E501
# (qid, ticker, fiscal_year, group), in run order, so an early stop still leaves both groups.
TARGETS = [
    ("M6-B-01", "TSLA", 2024, "lost"), ("M6-B-01", "TSLA", 2025, "control"),
    ("M6-B-06", "NVDA", 2025, "lost"), ("M6-B-04", "INTC", 2024, "control"),
    ("M6-B-03", "LMT", 2025, "lost"), ("M6-B-02", "F", 2025, "control"),
    ("M6-B-02", "LMT", 2024, "lost"), ("M6-B-05", "INTC", 2024, "lost"),
    ("M6-B-04", "F", 2025, "lost"), ("M6-B-11", "NVDA", 2025, "lost"),
]


def norm(s):
    return re.sub(r"\s+", " ", s).strip().lower()


def load():
    keys = {q["qid"]: q for q in testset.load(ROOT, "m6")}
    rows = {r["qid"]: r for r in map(json.loads, LOG.open(encoding="utf-8"))}
    return keys, rows


def pick_step(conn, q, r, ticker, year):
    """The filing's accession, its logged verdict, and the first judge step on it, preferring one whose
    chunks hold the key's evidence phrase (lost filings)."""
    fs = r["filings_searched"]
    fs = json.loads(fs) if isinstance(fs, str) else fs
    f = next(x for x in fs if x["ticker"] == ticker and x["fiscal_year"] == year)
    acc = f["accession"]
    phrases = [norm(e["phrase"]) for e in q["evidence"] if e["accession"] == acc]
    steps = [s for s in r["steps"] if s.get("kind") == "judge" and s["inputs"].get("accession") == acc
             and s.get("input_tokens")]
    for s in steps:
        chunks = termsearch.fetch(conn, s["inputs"]["chunk_ids"])
        has = any(p[:60] in norm(c["text"]) for p in phrases for c in chunks) if phrases else None
        if has or not phrases:
            return acc, f["verdict"], s, chunks, has
    s = steps[0]
    return acc, f["verdict"], s, termsearch.fetch(conn, s["inputs"]["chunk_ids"]), False


def main():
    confirm = "--confirm-cost" in sys.argv
    config.load_env()
    model_id = config.model("ANSWER_MODEL")
    price = load_prices()[model_id]
    keys, rows = load()
    out, spent = [], 0.0
    with db.connect(config.db_conninfo()) as conn:
        texts = dict(conn.execute("SELECT accession, text FROM filings").fetchall())
        plan = []
        for qid, ticker, year, group in TARGETS:
            q, r = keys[qid], rows[qid]
            acc, logged, step, chunks, has = pick_step(conn, q, r, ticker, year)
            worst = 2 * ((step["input_tokens"] + 200) * price["input_per_million"]
                         + nodes.JUDGE_MAX_TOKENS * price["output_per_million"]) / 1e6
            likely = 2 * (step["input_tokens"] * price["input_per_million"] + 60 * price["output_per_million"]) / 1e6
            plan.append((qid, ticker, year, group, acc, logged, step, chunks, has, worst, likely))
            print(f"{qid} {ticker} {year} {group}: logged verdict {logged}, {len(chunks)} chunks, "
                  f"evidence phrase in them: {has}, {step['input_tokens']} input tokens, "
                  f"2 calls likely USD {likely:.4f}, worst USD {worst:.4f}")
        print(f"All: likely USD {sum(p[10] for p in plan):.4f}, worst USD {sum(p[9] for p in plan):.4f}, cap USD {CAP_USD}")
        if not confirm:
            return 0

        import boto3
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                                region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
        for qid, ticker, year, group, acc, logged, step, chunks, has, worst, likely in plan:
            if spent + worst > CAP_USD:
                print(f"Stopped before {qid} {ticker} {year}: the worst case would pass USD {CAP_USD}.")
                break
            finding = nodes.Finding(acc, ticker, year)
            res = {}
            for variant, text in (("A", keys[qid]["question"]), ("B", keys[qid]["question"] + NOTE)):
                def call(prompt):
                    nonlocal spent
                    r = answer.call_model(runtime, model_id, prompt, max_tokens=nodes.JUDGE_MAX_TOKENS,
                                          system=nodes.JUDGE_SYSTEM)
                    r["cost_usd"] = (r["input_tokens"] * price["input_per_million"]
                                     + r["output_tokens"] * price["output_per_million"]) / 1e6
                    spent += r["cost_usd"]
                    return r
                f, s = nodes.judge_filing(text, finding, chunks, texts[acc], call)
                res[variant] = {"verdict": s["outputs"]["verdict"], "note": s["outputs"].get("note", ""),
                                "quote": s["outputs"].get("quote") or s["outputs"].get("model_quote", ""),
                                "reason": s["outputs"].get("reason", "")}
            row = {"qid": qid, "ticker": ticker, "year": year, "group": group, "logged": logged,
                   "phrase_in_chunks": has, **res}
            out.append(row)
            print(f"{qid} {ticker} {year} {group}: logged {logged} | A {res['A']['verdict']} | B {res['B']['verdict']}"
                  f" {res['B']['note']} | spent USD {spent:.4f}")
    (HERE / "judge_probe_result.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"Spent USD {spent:.4f} in all.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
