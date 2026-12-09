"""The M5 sealed natural-wording set (M5 task S1; specs/004-ai-router research R7).

- The approved question set is included in this publishing copy after unsealing.
- eval/test_set_m5_seal.json holds the file's SHA-256, the counts and "unsealed".
  Until it exists, the seal checks below skip, but the AGENTS.md rule already applies.
- While "unsealed" is false, .claude/settings.json must hold all eight blocks on the folder.
- This test only hashes the sealed file. It never prints or parses its content.
"""
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SEAL = ROOT / "eval" / "test_set_m5_seal.json"
SEALED_FILE = ROOT / "eval" / "sealed_m5" / "questions_m5.jsonl"
BS = "\\"
REQUIRED_DENY = [
    "Read(eval/sealed_m5/**)", "Read(**/eval/sealed_m5/**)",
    "Edit(eval/sealed_m5/**)", "Edit(**/eval/sealed_m5/**)",
    "Bash(*eval/sealed_m5*)", "PowerShell(*eval/sealed_m5*)",
    f"Bash(*eval{BS}sealed_m5*)", f"PowerShell(*eval{BS}sealed_m5*)",
]


def agents_rule():
    return next(l for l in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
                if l.startswith("- **While the M5 test set is sealed**"))


def test_agents_md_has_the_m5_sealed_set_rule():
    rule = agents_rule()
    for needle in ("eval/sealed_m5/", "eval/test_set_m5_seal.json", "before the seal record exists",
                   "git grep", "tests/test_test_set_m5_seal.py", "M5_OVERLAP_QUESTIONS",
                   "LEAK_CHECK_QUESTIONS", "pass or fail with the counts", "The building session never runs",
                   "owner's own yes", "The owner unseals",
                   # PR #117 review, finding 5: routes the first version did not name
                   "git grep --no-index", "Glob tool", "memory",
                   # finding 2: after the blocks, the owner runs the checks (D28)
                   "D28", "the owner runs", "prints 48"):
        assert needle in rule, needle


def test_a_missing_seal_record_fails_once_the_hash_is_pinned(monkeypatch, tmp_path):
    # PR #117 review, finding 6. SEALED_SHA256 is pinned when the seal record is made (S1).
    import sys
    mod = sys.modules[__name__]
    monkeypatch.setattr(mod, "SEALED_SHA256", "0" * 64)
    monkeypatch.setattr(mod, "SEAL", tmp_path / "missing.json")
    with pytest.raises(AssertionError):
        seal()


def test_the_seal_hash_is_the_pinned_one():
    if SEALED_SHA256 is None:
        pytest.skip("not sealed yet: the hash is pinned when the seal record is made (S1)")
    assert seal()["sha256"] == SEALED_SHA256


def test_the_approved_question_file_can_be_tracked():
    assert seal()["unsealed"] is True
    assert SEALED_FILE.is_file()
    relative_path = SEALED_FILE.relative_to(ROOT).as_posix()
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", "--quiet", "--", relative_path],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1, result.stderr or f"{relative_path} is ignored"


# Pinned when the seal record is made (S1), so that changing the sealed file and the record
# together fails a test, as in M2 (PR #30 review). None means not sealed yet.
SEALED_SHA256 = "14a3ab19a36cef55df5f5edf66ebc5a2ac21af0a5b0ecee54f18114df3e77d75"   # D60, sealed 1 Dec 2026


def seal():
    if not SEAL.exists():
        # Once the hash is pinned, a missing record is a failure, not a skip (PR #117 review, finding 6).
        assert SEALED_SHA256 is None, "the M5 seal record is missing, but the hash is pinned"
        pytest.skip("not sealed yet: the separate session has not finished (task S1)")
    return json.loads(SEAL.read_text(encoding="utf-8"))


def test_seal_file_has_hash_counts_and_state():
    s = seal()
    assert len(s["sha256"]) == 64 and int(s["sha256"], 16) >= 0
    assert isinstance(s["unsealed"], bool)
    assert s["counts_by_kind"] == {"many": 16, "two_years": 16, "level2": 16} and s["total"] == 48


def test_the_record_names_the_sealed_file_and_tags_what_was_reported():
    # PR #118 review, findings 2 and 3.
    s = seal()
    assert ROOT / s["file"] == SEALED_FILE
    assert "reported" in s["wording_check"]   # the building session may not run that check


def test_build_log_records_the_progress_note_slip():
    # PR #118 review, finding 1: D60's slip is an AI mistake, so BUILD_LOG has a row for it.
    log = (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")
    assert any(l.startswith("| 1 Dec") and "PR #118" in l and "progress note" in l for l in log.splitlines())


def test_all_eight_blocks_exist_while_sealed():
    if seal()["unsealed"]:
        pytest.skip("the M5 test set is unsealed")
    deny = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
    missing = [r for r in REQUIRED_DENY if r not in deny]
    assert not missing, f"sealed, but these blocks are missing: {missing}"


def test_sealed_file_matches_the_seal_when_present():
    s = seal()
    if not SEALED_FILE.exists():
        pytest.skip("the sealed file is not in this checkout (git-ignored)")
    assert hashlib.sha256(SEALED_FILE.read_bytes()).hexdigest() == s["sha256"]
