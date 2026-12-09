"""Froze the final M8 test before the hidden questions were opened. The test is done, and the freeze ended with its result (D110).

Usage (with the database running): python scripts/m8_freeze.py     # writes eval/m8_final_test_freeze.json

It loads the test in a new process and lists every file of this repository that this reads, so none can be forgotten. The
rules, the settings, the database schema and the search data are added by name. Text files are hashed with LF line endings.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ["specs/007-search-tuning/confirm.md", "specs/007-search-tuning/grader.md", "specs/007-search-tuning/key-check.md", "db/schema.sql",
         "config/companies.json", "config/m8_new_companies.json", "config/prices.json", "config/rerank_models.json"]
TOOLS = ("m8_hidden", "m8_answers", "m8_grader", "m8_keys")
TUNE, PARTS = "data/processed/m8_tune", ("chunks.jsonl", "vector_ids.json", "vectors.f32")
DATA = [f"{TUNE}/{v}/{p}" for v in ("today", "today_new", *(f"{v}{s}" for v in ("tables", "p500") for s in ("", "_confirm", "_new"))) for p in PARTS]
DATA += ["data/processed/filings.jsonl", "data/processed/m8_new/filings.jsonl"]
LOADED = """
import sys
from pathlib import Path
root = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(root / "scripts"), str(root / "src")]
for name in sys.argv[2:]:
    __import__(name)
files = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
print("\\n".join(f.relative_to(root).as_posix() for f in files if root in f.parents and f.relative_to(root).parts[0] in ("src", "scripts")))
"""


def files() -> dict:
    env = {**os.environ, "AWS_PROFILE": "none-for-the-freeze"}
    out = subprocess.run([sys.executable, "-c", LOADED, str(ROOT), *TOOLS], capture_output=True, text=True, check=True, env=env).stdout
    return {f: hashlib.sha256((ROOT / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in sorted({*out.split(), *RULES})}


def data() -> dict:
    out = {}
    for f in DATA:
        with open(ROOT / f, "rb") as fh:
            out[f] = hashlib.file_digest(fh, "sha256").hexdigest()
    return out


def database() -> str:
    """Of the reports and pieces that today's search reads in Postgres. m8_hidden.py compares it before each run."""
    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
    import m8_hidden
    from procrisk import config, db
    config.load_env()
    with db.connect(config.db_conninfo()) as conn:
        return m8_hidden.database_hash(conn)


if __name__ == "__main__":
    record = {"what": "The rules, tools and search data of the final M8 test, frozen before the hidden questions are opened",
              "files": files(), "data": data(), "database": database()}
    (ROOT / "eval" / "m8_final_test_freeze.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"{len(record['files'])} files and {len(record['data'])} data files frozen")
