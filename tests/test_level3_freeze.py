"""The Level 3 freeze (M2, task T019; specs/001 research R9 step 4).

eval/level3_freeze.json records the frozen commit and a SHA-256 for each file that holds
Level 3's prompts, settings or run wiring. This test fails if any of those files changes,
so a change to Level 3 after the freeze shows in a pull request together with a new
freeze record. Hashes are taken with line endings set to LF, so a Windows checkout and
CI give the same hash.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FREEZE = ROOT / "eval" / "level3_freeze.json"
FROZEN_FILES = [
    "config/companies.json",
    "config/prices.json",
    "scripts/run_answers.py",
    "src/procrisk/agent/__init__.py",
    "src/procrisk/agent/ai_router.py",     # M5, task S7 (D63)
    "src/procrisk/agent/assemble.py",
    "src/procrisk/agent/budget.py",
    "src/procrisk/agent/graph.py",
    "src/procrisk/agent/nodes.py",
    "src/procrisk/agent/router.py",
    "src/procrisk/agent/wiring.py",
    "src/procrisk/answer.py",
    "src/procrisk/config.py",
    "src/procrisk/embed.py",
    "src/procrisk/htmltext.py",
    "src/procrisk/quotecheck.py",
    "src/procrisk/retrieve.py",
]


def lf_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def freeze():
    return json.loads(FREEZE.read_text(encoding="utf-8"))


def test_freeze_record_names_a_commit_and_the_models():
    f = freeze()
    assert len(f["commit"]) == 40 and all(c in "0123456789abcdef" for c in f["commit"])
    assert f["models"] == {"ANSWER_MODEL": "deepseek.v3.2", "EMBED_MODEL": "amazon.titan-embed-text-v2:0"}


def all_frozen() -> dict:
    """The M2 files and the M5 section's files (D63). The M2 record is not rewritten."""
    f = freeze()
    return {**f["files"], **f.get("m5", {}).get("files", {})}


def test_freeze_record_lists_exactly_the_frozen_files():
    assert sorted(all_frozen()) == FROZEN_FILES


def test_frozen_files_are_unchanged():
    # M7 may change a frozen file only through a whole chain in the m7 section (tests/freeze_records.py).
    from freeze_records import recorded
    changed = [p for p, h in all_frozen().items() if lf_sha256(ROOT / p) != h and not recorded(p, h)]
    assert changed == [], f"changed after the Level 3 freeze without an m7 record: {changed}"


def test_lf_hash_ignores_line_endings(tmp_path):
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_bytes(b"x = 1\r\ny = 2\r\n")
    b.write_bytes(b"x = 1\ny = 2\n")
    assert lf_sha256(a) == lf_sha256(b)
