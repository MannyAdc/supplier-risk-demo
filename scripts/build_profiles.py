"""Make the company risk profiles: themes and named parties per 10-K (M4 task 4).

    python scripts/build_profiles.py --dry-run          # free: counts the real prompts, no model call
    python scripts/build_profiles.py --confirm-cost     # paid: one call per filing

A paid run needs the owner's yes in chat on the dry run's cost (AGENTS.md rule 6, FR-010). It
uses the named setting ANSWER_MODEL, makes one attempt per call (no retries) and stops at the
first error, keeping what was made. It also stops before any call that could pass RUN_CAP_USD.
Reads the filings, chunks (Item 1A range) and risk_headings tables. Writes profile_runs,
risk_themes, named_parties and profile_quotes. The rules are in src/procrisk/profiles.py.
"""
import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, embed, profiles  # noqa: E402
from procrisk.agent.budget import load_prices  # noqa: E402

RUN_CAP_USD = 3.0   # same cap as the Level 3 runs (owner's decision, specs/001 FR-008)
# The estimate uses the AWS price list figures, the higher ones (research R4: USD 0.64 and 1.91
# per million, read 29 Nov 2026). The recorded cost uses config/prices.json, as every run so far.
PRICE_LIST = {"input_per_million": 0.64, "output_per_million": 1.91}


def load_filings(conn, only=None):
    rows = conn.execute(
        "SELECT f.ticker, f.company, f.fiscal_year, f.accession, f.text, min(c.char_start), max(c.char_end) "
        "FROM filings f JOIN chunks c ON c.accession = f.accession AND c.item = '1A' "
        "GROUP BY f.ticker, f.company, f.fiscal_year, f.accession, f.text ORDER BY f.ticker, f.fiscal_year").fetchall()
    heads = {}
    for acc, text in conn.execute("SELECT accession, text FROM risk_headings ORDER BY accession, position"):
        heads.setdefault(acc, []).append(text)
    return [{"ticker": t, "name": name, "fiscal_year": fy, "accession": acc, "text": text, "start": s, "end": e,
             "headings": heads.get(acc, [])}
            for t, name, fy, acc, text, s, e in rows if not only or t in only]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--confirm-cost", action="store_true")
    ap.add_argument("--only", nargs="*", help="tickers, for a smaller run")
    args = ap.parse_args()
    if args.dry_run == args.confirm_cost:
        ap.error("give --dry-run, or --confirm-cost after the owner's yes on the dry run's cost")
    config.load_env()
    model_id = config.model("ANSWER_MODEL")
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    with db.connect(config.db_conninfo()) as conn:
        db.apply_schema(conn)
        filings = load_filings(conn, args.only)
        e = profiles.estimate(filings, PRICE_LIST)
        print(f"{e['calls']} filings, one call each. Prompts: {e['prompt_chars']:,} characters, "
              f"about {e['input_tokens']:,} input tokens [inference: 4 characters a token].")
        print(f"Estimate: USD {e['cost_usd']:.2f} with {profiles.ASSUMED_OUTPUT} output tokens a filing. "
              f"Worst case: USD {e['cost_usd_max']:.2f} (one token a character, {profiles.MAX_TOKENS} output "
              f"tokens a filing). Prices: USD {PRICE_LIST['input_per_million']} and "
              f"{PRICE_LIST['output_per_million']} per million. Run cap: USD {RUN_CAP_USD:.2f}.")
        profiles.start_run(conn, run_id, "ANSWER_MODEL", dry_run=args.dry_run)
        if args.dry_run:
            profiles.finish_run(conn, run_id, profiles.RunResult())
            print(f"Dry run {run_id}: no model call, cost 0.")
            return 0
        import boto3
        session = boto3.Session(profile_name=os.environ.get("AWS_PROFILE", "proc-risk-assess"),
                                region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
        runtime = session.client("bedrock-runtime", config=embed.no_retry_config())
        # run() catches call errors, failed saves and Ctrl+C, so the money spent is recorded.
        # The placeholder below is recorded only if run() itself breaks (PR #93 review, finding 3).
        out = profiles.RunResult(error="the run did not finish: see the console")
        try:
            out = profiles.run(filings, runtime, model_id, RUN_CAP_USD, load_prices(),
                               on_result=lambda r: profiles.save_result(conn, run_id, r))
        finally:
            conn.rollback()        # end any failed transaction, so the run record can be written
            profiles.finish_run(conn, run_id, out)
    for r in out.results:
        if r.problems:
            print(f"{r.filing['ticker']} {r.filing['fiscal_year']}: {'; '.join(r.problems)}")
    checked = [q for r in out.results for x in r.themes + r.parties for q in x["checked"]]
    print(f"Run {run_id}: {len(out.results)} of {len(filings)} filings, {out.input_tokens:,} input and "
          f"{out.output_tokens:,} output tokens, USD {out.cost_usd:.4f}. Quotes passing the check: "
          f"{sum(q['check_passed'] for q in checked)} of {len(checked)}. "
          f"Problems: {sum(len(r.problems) for r in out.results)}.")
    if out.error:
        print(f"Stopped at the first error (no retry): {out.error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
