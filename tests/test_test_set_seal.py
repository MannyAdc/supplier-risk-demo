"""The sealed test set (M2, task T002; specs/001 research R9).

- eval/test_set_seal.json holds the test file's SHA-256, counts, and "unsealed".
- While "unsealed" is false, .claude/settings.json must hold all eight blocks on the sealed
  folder, so removing any of them shows in a pull request together with the unseal.
- If the sealed file is present (it is git-ignored, so absent in CI), its SHA-256 must
  match. This test only hashes the file; it never prints or parses its content.
"""
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SEAL = ROOT / "eval" / "test_set_seal.json"
SEALED_FILE = ROOT / "eval" / "sealed" / "questions_test.jsonl"
BS = "\\"
REQUIRED_DENY = [
    "Read(eval/sealed/**)", "Read(**/eval/sealed/**)",
    "Edit(eval/sealed/**)", "Edit(**/eval/sealed/**)",
    "Bash(*eval/sealed*)", "PowerShell(*eval/sealed*)",
    f"Bash(*eval{BS}sealed*)", f"PowerShell(*eval{BS}sealed*)",
]


def seal():
    return json.loads(SEAL.read_text(encoding="utf-8"))


def test_seal_file_has_hash_counts_and_state():
    s = seal()
    assert len(s["sha256"]) == 64 and int(s["sha256"], 16) >= 0
    assert isinstance(s["unsealed"], bool)
    assert sum(s["counts_by_type"].values()) == s["total"]
    assert sum(s["r_mention_answers"].values()) + s["r_reading_questions"] == s["counts_by_type"]["R"]


SEALED_SHA256 = "0987a6ca411bab92f54142891432958ee517ba406ba4a09255c88b895213aab0"   # D21, sealed 25 Nov 2026


def test_seal_hash_is_the_one_recorded_at_the_seal():
    # PR #30 review: changing the test file and the seal's hash together must fail a test.
    assert seal()["sha256"] == SEALED_SHA256


def test_all_eight_blocks_exist_while_sealed():
    if seal()["unsealed"]:
        pytest.skip("the test set is unsealed")
    deny = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
    missing = [r for r in REQUIRED_DENY if r not in deny]
    assert not missing, f"sealed, but these blocks are missing: {missing}"


def test_sealed_file_matches_the_seal_when_present():
    if not SEALED_FILE.exists():
        pytest.skip("the sealed file is not in this checkout (git-ignored)")
    assert hashlib.sha256(SEALED_FILE.read_bytes()).hexdigest() == seal()["sha256"]
