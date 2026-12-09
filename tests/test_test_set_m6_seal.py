"""The M6 sealed set (M6 task T1; specs/005-level3-search research R6).

- The approved question set is included in this publishing copy after unsealing.
- eval/test_set_m6_seal.json holds the file's SHA-256, the counts and "unsealed".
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
SEAL = ROOT / "eval" / "test_set_m6_seal.json"
SEALED_FILE = ROOT / "eval" / "sealed_m6" / "questions_m6.jsonl"
BS = "\\"
REQUIRED_DENY = [
    "Read(eval/sealed_m6/**)", "Read(**/eval/sealed_m6/**)",
    "Edit(eval/sealed_m6/**)", "Edit(**/eval/sealed_m6/**)",
    "Bash(*eval/sealed_m6*)", "PowerShell(*eval/sealed_m6*)",
    f"Bash(*eval{BS}sealed_m6*)", f"PowerShell(*eval{BS}sealed_m6*)",
]
COUNTS = {"many": 12, "two_years": 12, "many_two_years": 12, "level2": 12}

# Pinned when the seal record is made (T1), so that changing the sealed file and the record
# together fails a test, as in M2 and M5. None means not sealed yet.
SEALED_SHA256 = "96454809fc69f97741605984ad4cacc80435dbdf912d3e8c79068ee68030eb42"   # D73, sealed 2 Dec 2026


def agents_rule():
    return next(l for l in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
                if l.startswith("- **While the M6 test set is sealed**"))


def test_agents_md_has_the_m6_sealed_set_rule():
    rule = agents_rule()
    for needle in ("eval/sealed_m6/", "eval/test_set_m6_seal.json", "before the seal record exists",
                   "git grep --no-index", "Glob tool", "memory", "tests/test_test_set_m6_seal.py",
                   "M6_OVERLAP_QUESTIONS", "LEAK_CHECK_QUESTIONS", "pass or fail with the counts",
                   "The building session never", "owner's own yes", "The owner unseals", "D28",
                   "prints 48", "specs/005-level3-search/writer-brief.md",
                   # PR #141 review, findings 5 and 8
                   "tests/test_m6_wording_overlap.py", "the owner runs"):
        assert needle in rule, needle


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


def seal():
    if not SEAL.exists():
        # Once the hash is pinned, a missing record is a failure, not a skip.
        assert SEALED_SHA256 is None, "the M6 seal record is missing, but the hash is pinned"
        pytest.skip("not sealed yet: the separate session has not finished (task T1)")
    return json.loads(SEAL.read_text(encoding="utf-8"))


def test_a_missing_seal_record_fails_once_the_hash_is_pinned(monkeypatch, tmp_path):
    import sys
    mod = sys.modules[__name__]
    monkeypatch.setattr(mod, "SEALED_SHA256", "0" * 64)
    monkeypatch.setattr(mod, "SEAL", tmp_path / "missing.json")
    with pytest.raises(AssertionError):
        seal()


def test_the_seal_hash_is_the_pinned_one():
    if SEALED_SHA256 is None:
        pytest.skip("not sealed yet: the hash is pinned when the seal record is made (T1)")
    assert seal()["sha256"] == SEALED_SHA256


def test_seal_file_has_hash_counts_and_state():
    s = seal()
    assert len(s["sha256"]) == 64 and int(s["sha256"], 16) >= 0
    assert isinstance(s["unsealed"], bool)
    assert s["counts_by_kind"] == COUNTS and s["total"] == 48
    assert ROOT / s["file"] == SEALED_FILE
    assert "reported" in s["wording_check"] and "reported" in s["key_check"]
    # PR #141 review, finding 8: the fields data-model.md promises.
    assert isinstance(s["needs_meaning"], int) and 0 < s["needs_meaning"] < 48
    assert len(s["sealed"]) == 10 and s["sealed"].startswith("2026-")


def test_all_eight_blocks_exist_while_sealed():
    if seal()["unsealed"]:
        pytest.skip("the M6 test set is unsealed")
    deny = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
    missing = [r for r in REQUIRED_DENY if r not in deny]
    assert not missing, f"sealed, but these blocks are missing: {missing}"


# ---- PR #143 review fixes ----

def d73():
    text = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    start = text.index("## D73.")
    nxt = text.find("\n## D", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def test_review_1_and_2_d73_states_the_limits():
    text = d73()
    assert "describes M6 in one sentence" not in text
    assert "does not cover" in text and "AGENTS.md" in text          # finding 1: the quote in rule 12
    assert "1 of the 41 kept questions" in text and "with and without" in text   # finding 2


def test_review_2_the_kept_question_is_reported_apart():
    qid = seal()["reported_apart"]
    import re
    assert re.fullmatch(r"M6-[MTBL]-\d\d", qid)
    assert qid in d73()
    plan = (ROOT / "specs" / "005-level3-search" / "plan.md").read_text(encoding="utf-8")
    assert qid in plan and "with and without" in plan


def test_review_3_the_order_is_given():
    text = d73()
    assert "before the building session asked for counts only" in text
    row = next(l for l in (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8").splitlines()
               if l.startswith("| 2 Dec, 11:43"))
    assert "counted the affected questions itself: 7" in row and "named the 7 questions' count itself" not in row


def test_review_4_writer_claims_are_tagged():
    assert d73().count("[reported by the separate session, not checked by the building session]") >= 3


def test_review_5_and_6_the_record_says_what_was_reported():
    s = seal()
    assert "15 passed" in s["wording_check"] and "not captured" in s["wording_check"]
    assert "close to a wording the builder has seen" not in s["wording_check"]
    assert "needs_meaning confirmed on 48 of 48" in s["key_check"]


def test_the_rule_for_messages_from_a_session_that_read_a_sealed_folder():
    # The owner asked that the rule cover only such sessions, so normal agents keep reporting in full.
    rule = next(l for l in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
                if l.startswith("- **Messages from a session that has read a sealed folder**"))
    for needle in ("counts", "pass or fail", "turn-end", "progress", "only while", "report in full",
                   "D60", "D73"):
        assert needle in rule, needle


def test_sealed_file_matches_the_seal_when_present():
    s = seal()
    if not SEALED_FILE.exists():
        pytest.skip("the sealed file is not in this checkout (git-ignored)")
    assert hashlib.sha256(SEALED_FILE.read_bytes()).hexdigest() == s["sha256"]
