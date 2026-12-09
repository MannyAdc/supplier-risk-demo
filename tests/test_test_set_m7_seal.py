"""The M7 sealed set (M7 task 5; specs/006-judge-fix/measurement-rules.md).

- A separate session wrote 24 questions into the git-ignored eval/sealed_m7/ folder.
- eval/test_set_m7_seal.json holds the file's SHA-256, the counts and "unsealed".
- While "unsealed" is false, .claude/settings.json must hold all eight blocks on the folder.
- This test only hashes the sealed file. It never prints or parses its content.
"""
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SEAL = ROOT / "eval" / "test_set_m7_seal.json"
SEALED_FILE = ROOT / "eval" / "sealed_m7" / "questions_m7.jsonl"
BS = "\\"
REQUIRED_DENY = [
    "Read(eval/sealed_m7/**)", "Read(**/eval/sealed_m7/**)",
    "Edit(eval/sealed_m7/**)", "Edit(**/eval/sealed_m7/**)",
    "Bash(*eval/sealed_m7*)", "PowerShell(*eval/sealed_m7*)",
    f"Bash(*eval{BS}sealed_m7*)", f"PowerShell(*eval{BS}sealed_m7*)",
]
COUNTS = {"many_two_years": 12, "many": 8, "level2": 4}

# Pinned, so that changing the sealed file and the record together fails a test, as for M6.
SEALED_SHA256 = "cc6772f0816a6adeb1556fb596def459a0f1ab36959624b38d8cd10b08d4f170"   # sealed 3 Dec 2026


def seal():
    assert SEAL.exists(), "the M7 seal record is missing"
    return json.loads(SEAL.read_text(encoding="utf-8"))


def test_the_sealed_file_has_the_pinned_hash():
    if not SEALED_FILE.exists():
        pytest.skip("the sealed file is not in this checkout (git-ignored)")
    assert hashlib.sha256(SEALED_FILE.read_bytes()).hexdigest() == SEALED_SHA256


def test_the_record_has_the_pinned_hash_the_counts_and_the_state():
    s = seal()
    assert s["sha256"] == SEALED_SHA256
    assert ROOT / s["file"] == SEALED_FILE
    assert s["counts_by_kind"] == COUNTS and s["total"] == 24
    assert s["needs_meaning"] == 6
    assert isinstance(s["unsealed"], bool) and s["sealed"].startswith("2026-12-")
    assert "reported" in s["wording_check"] and "reported" in s["key_check"]


def test_the_agents_rule_names_this_test():
    """PR #167 review, finding 4."""
    rule = next(l for l in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
                if l.startswith("- **While the M7 test set is sealed**"))
    assert "tests/test_test_set_m7_seal.py" in rule


def test_the_record_gives_the_key_check_in_full():
    """PR #167 review, findings 1, 2 and 5."""
    key_check = seal()["key_check"]
    for s in ("24 of 24", '"22 of 24"', "4 of 4", "needs_meaning confirmed on 24 of 24"):
        assert s in key_check, s


def test_all_eight_blocks_exist_while_sealed():
    if seal()["unsealed"]:
        pytest.skip("the M7 test set is unsealed")
    deny = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
    missing = [r for r in REQUIRED_DENY if r not in deny]
    assert not missing, f"sealed, but these blocks are missing: {missing}"
