"""Write src/procrisk/static/profiles.json, the snapshot the pages read (M4 task 7).

Reads the laptop's tables (the latest finished paid profile run, the ratios and the risk-heading
compare), config/sectors.json, config/figure_notes.json, config/party_notes.json, the names in config/companies.json,
docs/checks/theme-check.jsonl and docs/checks/party-check.jsonl. Free: no model call and no outside request. The file is committed
and goes into the image. The rules are in src/procrisk/snapshot.py.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import config, db, snapshot  # noqa: E402

OUT = ROOT / "src" / "procrisk" / "static" / "profiles.json"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def read_lines(path):
    return [json.loads(l) for l in (ROOT / path).read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    config.load_env()
    with db.connect(config.db_conninfo()) as conn:
        run = conn.execute("SELECT run_id FROM profile_runs WHERE NOT dry_run AND finished_at IS NOT NULL "
                           "AND error IS NULL ORDER BY run_id DESC LIMIT 1").fetchone()
        if not run:
            print("No finished paid profile run found.")
            return 1
        rows = snapshot.gather(conn, run[0])
    snap = snapshot.assemble(rows, read("config/sectors.json")["companies"], read("config/companies.json")["aliases"],
                             read_lines("docs/checks/theme-check.jsonl"), read("config/figure_notes.json")["notes"],
                             read_lines("docs/checks/party-check.jsonl"), read("config/party_notes.json")["notes"])
    snapshot.write(OUT, snap)
    themes = [t for c in snap["companies"] for t in c["themes"]]
    quotes = [q for t in themes for q in t["quotes"]]
    parties = [p for c in snap["companies"] for p in c["parties"]]
    print(f"profiles.json: run {snap['profile_run']}, {len(snap['companies'])} companies, {len(themes)} themes, "
          f"{len(quotes)} theme quotes ({sum(q['checked'] for q in quotes)} checked), "
          f"{sum(t['check'] is not None for t in themes)} flagged themes, {len(parties)} parties shown, "
          f"{sum(c['parties_left_out'] for c in snap['companies'])} left out, {OUT.stat().st_size:,} bytes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
