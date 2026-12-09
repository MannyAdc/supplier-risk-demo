"""Writes the "m7_measure" section of eval/level3_freeze.json (specs/006-judge-fix/measurement-rules.md, section 7). No model call.

Usage (with the database running): python scripts/m7_freeze.py

Before the first run of section 2, so also before the unseal, the section records the SHA-256 of every file on the measured
path, of the tuned search of M8 and of every tool that decides a result, the router prompts and the judge note, and a
SHA-256 of the chunk data (chunk IDs, texts and vectors) in Postgres. tests/test_m7_measure_freeze.py then fails if a file changes
without a new step in the section's "changed" chains, and scripts/m7_runs.py stops a paid run on another database.
"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

FREEZE = ROOT / "eval" / "level3_freeze.json"
SECTION = "m7_measure"
MEASURED = ("scripts/m7_runs.py", "scripts/run_level4.py", "scripts/run_answers.py", "src/procrisk/agent/__init__.py", "src/procrisk/agent/ai_router.py",
            "src/procrisk/agent/assemble.py", "src/procrisk/agent/assemble4.py", "src/procrisk/agent/budget.py", "src/procrisk/agent/graph.py",
            "src/procrisk/agent/graph4.py", "src/procrisk/agent/nodes.py", "src/procrisk/agent/router.py", "src/procrisk/agent/router4.py",
            "src/procrisk/agent/wiring.py", "src/procrisk/agent/wiring4.py", "src/procrisk/quotecheck.py", "src/procrisk/termsearch.py")
SEARCH = ("src/procrisk/retrieve.py", "src/procrisk/search_text.py", "src/procrisk/embed.py", "src/procrisk/config.py",
          "src/procrisk/answer.py", "src/procrisk/chunking.py", "config/companies.json", "config/prices.json", "data/filing_list.json")
DECIDING = ("scripts/score_answers.py", "scripts/grade_choices.py", "scripts/compare_levels.py", "scripts/compare_m7_runs.py", "scripts/harm_check_m6.py",
            "scripts/compare_m5_runs.py", "src/procrisk/testset.py", "src/procrisk/route_scoring.py", "scripts/check_m7_set.py",
            "scripts/eval_retrieval.py", "scripts/m8_answers.py", "tests/test_answer.py",
            # SC-B's allowance: the saved M6 run it compares with, its grades, and the saved Level 3 logs that give its group
            # sizes (PR #215 review)
            "eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl", "eval/runs/20261203_0629_level4_deepseek.v3.2_m6.grades.json",
            "eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl", "eval/runs/20261125_2316_level3_deepseek.v3.2_test.jsonl")
GUARDS = ("scripts/m7_freeze.py", "scripts/m8_hidden.py")      # the checks a paid run makes before any call
FILES = MEASURED + SEARCH + DECIDING + GUARDS


def lf_sha256(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def prompts() -> dict:
    """The router prompts of Levels 3 and 4 and the M7 judge note, by their SHA-256."""
    from procrisk.agent import ai_router, graph4, router4
    return {"level3_router_prompt": text_sha256(ai_router.SYSTEM), "level4_router_prompt": text_sha256(router4.SYSTEM),
            "judge_note": text_sha256(graph4.JUDGE_NOTE)}


def file_problems(record: dict) -> list[str]:
    """Every frozen file whose hash is not its recorded one, or the last 'to' of its chain in 'changed', and every prompt
    that changed. A chain step holds from, to, task and reason, and starts where the chain stands, as in the m7 section."""
    out = []
    for f, frozen in record["files"].items():
        now, prev = lf_sha256(f), frozen
        for n, s in enumerate(record.get("changed", {}).get(f, []), 1):
            if s.get("from") != prev or not (s.get("to") and s.get("task") and s.get("reason")):
                out.append(f"{f}: step {n} of its chain is broken")
                break
            prev = s["to"]
        else:
            if now != prev:
                out.append(f"{f}: changed")
    out += [f"{name}: changed" for name, h in prompts().items() if record.get(name) != h]
    return out


def chunk_line(chunk_id, text, vector) -> bytes:
    """One chunk's part of the hash: its ID, text and vector, with separators that cannot occur in them."""
    return f"{chunk_id}\x1f{text or ''}\x1f{vector or ''}\x1e".encode("utf-8")


def database_hash(conn) -> str:
    """A SHA-256 of the chunk data (chunk IDs, texts and vectors) in the database, in chunk ID order (rules, section 7)."""
    h = hashlib.sha256()
    with conn.cursor(name="m7_chunk_hash") as cur:          # a server-side cursor: the vectors are not all held at once
        cur.execute("SELECT chunk_id, text, emb_1024::text FROM public.chunks ORDER BY chunk_id")
        for row in cur:
            h.update(chunk_line(*row))
    return h.hexdigest()


def section(conn, today: str) -> dict:
    return {"task": "6", "frozen_on": today, "plan": "specs/006-judge-fix/measurement-rules.md",
            "note": "Recorded before the first run of section 2 of the rules, so before the unseal. A file changes only through a step in "
                    "'changed' (a chain as in the m7 section), and scripts/m7_runs.py stops a paid run when the database differs.",
            "files": {f: lf_sha256(f) for f in FILES}, **prompts(), "database": database_hash(conn), "changed": {}}


def rewrite_problem(record: dict, runs: Path = ROOT / "eval" / "runs" / "m7") -> str | None:
    """None when the section may be written: before the first answer of scripts/m7_runs.py, and with no recorded step.
    After that, a change needs a step in 'changed', never a new section (PR #215 review)."""
    if SECTION not in record:
        return None
    if record[SECTION].get("changed"):
        return f"the {SECTION} section has changes recorded. Add a step instead of writing it again"
    if any(Path(runs).glob("*.jsonl")):
        return f"answers exist in {runs.name}/, so the freeze stands. Add a step in 'changed' instead of writing it again"
    return None


def main() -> int:
    from procrisk import config, db
    config.load_env()
    record = json.loads(FREEZE.read_text(encoding="utf-8"))
    why = rewrite_problem(record)
    if why:
        print(f"Stopped: {why}.", file=sys.stderr)
        return 2
    with db.connect(config.db_conninfo()) as conn:
        record[SECTION] = section(conn, str(date.today()))
    FREEZE.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")      # the file's own format
    print(f"Wrote the {SECTION} section: {len(FILES)} files, the prompts and the database hash.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
