"""The M8 sealed questions (M8 step 1; specs/007-search-tuning/plan.md).

- A separate session wrote 52 hidden questions into the git-ignored eval/sealed_m8/ folder.
- eval/test_set_m8_seal.json holds the file's SHA-256, the counts and "unsealed".
- While "unsealed" is false, .claude/settings.json must hold all eight blocks on the folder.
- This test only hashes the sealed file. It never prints or parses its content.
"""
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SEAL = ROOT / "eval" / "test_set_m8_seal.json"
SEALED_FILE = ROOT / "eval" / "sealed_m8" / "questions_m8.jsonl"
BS = "\\"
REQUIRED_DENY = [
    "Read(eval/sealed_m8/**)", "Read(**/eval/sealed_m8/**)",
    "Edit(eval/sealed_m8/**)", "Edit(**/eval/sealed_m8/**)",
    "Bash(*eval/sealed_m8*)", "PowerShell(*eval/sealed_m8*)",
    f"Bash(*eval{BS}sealed_m8*)", f"PowerShell(*eval{BS}sealed_m8*)",
]
COUNTS = {"C": {"terms": 14, "number": 13, "explain": 13}, "N": {"terms": 4, "number": 4, "explain": 4}}

# Pinned, so that changing the sealed file and the record together fails a test, as for M6 and M7.
SEALED_SHA256 = "50987968c7473f816253e6f9712d90f43577a76c82ec4b0f89302e4a009c0430"   # sealed 3 Dec 2026


def seal():
    assert SEAL.exists(), "the M8 seal record is missing"
    return json.loads(SEAL.read_text(encoding="utf-8"))


def test_the_sealed_file_has_the_pinned_hash():
    if not SEALED_FILE.exists():
        pytest.skip("the sealed file is not in this checkout (git-ignored)")
    assert hashlib.sha256(SEALED_FILE.read_bytes()).hexdigest() == SEALED_SHA256


def test_the_record_has_the_pinned_hash_the_counts_and_the_state():
    s = seal()
    assert s["sha256"] == SEALED_SHA256
    assert ROOT / s["file"] == SEALED_FILE
    assert s["counts"] == COUNTS and s["total"] == 52
    assert isinstance(s["unsealed"], bool) and s["sealed"].startswith("2026-12-")
    for field in ("set_check", "wording_check", "key_check"):
        assert "reported" in s[field]


def test_the_open_questions_are_committed_and_pass_their_check():
    import importlib.util
    spec = importlib.util.spec_from_file_location("check_m8_set", ROOT / "scripts" / "check_m8_set.py")
    chk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(chk)
    lines = (ROOT / "eval" / "questions_m8_tune.jsonl").read_text(encoding="utf-8").splitlines()
    if not all(p.exists() for p in chk.FILES):
        pytest.skip("the filing texts are not in this checkout (git-ignored)")
    out, ok = chk.check(lines, "tune", chk.load_texts())
    assert ok, out


def test_the_agents_rule_names_this_test():
    """PR #170 review, finding 5, as for M7."""
    rule = next(l for l in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
                if l.startswith("- **While the M8 test set is sealed**"))
    assert "tests/test_test_set_m8_seal.py" in rule


def test_the_record_says_every_changed_question_was_checked_again():
    """PR #170 review, finding 2."""
    key_check = seal()["key_check"]
    assert "21 questions changed" in key_check and "all 21 were checked again" in key_check


def test_all_eight_blocks_exist_while_sealed():
    if seal()["unsealed"]:
        pytest.skip("the M8 questions are unsealed")
    deny = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
    missing = [r for r in REQUIRED_DENY if r not in deny]
    assert not missing, f"sealed, but these blocks are missing: {missing}"
