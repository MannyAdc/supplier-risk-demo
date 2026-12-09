"""M7: the owner's checks on the sealed set, one question left out, and the unseal (D124).

The owner ran the three checks of AGENTS.md (the M7 sealed-set rule) and pasted their output, which holds only counts,
IDs and file names. The owner unseals by merging this pull request. The hash of the question file stays pinned in
tests/test_test_set_m7_seal.py, so the file still cannot change unseen. Reads committed files only.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# measurement-rules.md as the owner approved it (D113), unchanged since. It changes only with the owner's yes and a
# record in docs/DECISIONS.md (its own rule), so its hash is pinned here, as tests/test_m6_unseal.py does for M6.
RULES_SHA256 = "431798579a3c4209bce9b2e1b133ca02ae02795bf5f0375204569bc8bf2d5ac7"


def d124() -> str:
    return (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8").split("## D124.")[1].split("\n## D")[0]


def test_the_seal_record_says_unsealed_and_names_the_question_left_out():
    seal = json.loads((ROOT / "eval" / "test_set_m7_seal.json").read_text(encoding="utf-8"))
    assert seal["unsealed"] is True and seal["sealed"] == "2026-12-03"
    assert re.fullmatch(r"2026-12-\d\d", seal["unsealed_on"]) and seal["unsealed_on"] >= seal["sealed"]
    assert seal["sha256"] == "cc6772f0816a6adeb1556fb596def459a0f1ab36959624b38d8cd10b08d4f170"
    assert seal["left_out"] == "M7-L-01" and "tests/test_unit_rule.py" in seal["left_out_why"]


def test_the_rules_are_pinned_after_the_unseal():
    data = (ROOT / "specs" / "006-judge-fix" / "measurement-rules.md").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == RULES_SHA256


def test_d124_records_the_three_checks_as_the_owner_pasted_them():
    text = d124()
    for needle in ("questions: 24", "kinds: level2 4, many 8, many_two_years 12", "kind equals expected_path: 24",
                   "scorer dry run: 24 of 24 right", "rules broken: none", "check: pass",
                   "1 failed, 5 passed", "close: M7-L-01", "tests/test_unit_rule.py", "25 passed"):
        assert needle in text, needle


def test_d124_records_the_guards_of_the_earlier_unseals():
    text = d124()
    for needle in ("--drop", "returns to `main` after each push", "only through the tools", "git-ignored",
                   "tests/test_test_set_m7_seal.py", "made-up answers", "question vectors", "6 keys"):
        assert needle in text, needle
