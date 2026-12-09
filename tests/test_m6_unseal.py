"""M6 task T10, last step: the owner's checks on the sealed set, and the unseal (D86).

The owner ran the three checks of D85 and pasted their output, which holds only counts, field names
and pass or fail. The owner unseals by merging this pull request (AGENTS.md, the M6 sealed-set rule).
The hash stays pinned in tests/test_test_set_m6_seal.py, so the file still cannot change unseen.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# measurement-rules.md as written before the unseal, with the PR #156 review fixes. It changes only with
# the owner's yes and a record in docs/DECISIONS.md (its own rule), so its hash is pinned here.
RULES_SHA256 = "b005ef8ce4584b06275d09b5ccb4fdc953da1a869adf262f123946f9799b1a91"


def d86() -> str:
    return (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8").split("## D86.")[1].split("\n## D")[0]


def test_the_seal_record_says_unsealed():
    seal = json.loads((ROOT / "eval" / "test_set_m6_seal.json").read_text(encoding="utf-8"))
    # The date is the day this pull request was written. The merge commit gives the exact unseal time
    # (PR #156 review, finding 9).
    assert seal["unsealed"] is True and seal["sealed"] == "2026-12-02"
    assert re.fullmatch(r"2026-12-\d\d", seal["unsealed_on"]) and seal["unsealed_on"] >= seal["sealed"]
    assert seal["sha256"] == "96454809fc69f97741605984ad4cacc80435dbdf912d3e8c79068ee68030eb42"


def test_the_rules_are_pinned_after_the_unseal():
    data = (ROOT / "specs" / "005-level3-search" / "measurement-rules.md").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == RULES_SHA256


def test_d86_records_the_three_checks_as_the_owner_pasted_them():
    text = d86()
    for needle in ("questions: 48", "ids ok: True", "kinds: level2 12, many 12, many_two_years 12, two_years 12",
                   "kind equals expected_path: 48", "missing fields: none", "no evidence: 1", "check 1: fail",
                   "evidence items: 136", "needs_meaning true: 16",
                   "wording check: 0 of 48 questions close to an example (pass)", "close: none",
                   "1 passed, 15 deselected", "1 passed, 23 deselected",
                   "of them with a negative answer (no, neither, or an empty set): 1"):
        assert needle in text, needle


def test_d86_explains_the_one_failed_rule_and_names_the_next_steps():
    text = d86()
    for needle in ("stricter than", "writer-format.md", "the passages that hold the answer", "BUILD_LOG",
                   "in the owner's own commit", "eight blocks", "8 keys", "before any paid run",
                   "measurement-rules.md"):
        assert needle in text, needle


def test_d86_closes_the_gaps_of_the_pr_156_review():
    text = d86()
    for needle in ("returns to main",                                     # finding 1, as in D64
                   "e = [r for r in rs if not r.get('evidence')]",        # finding 2: the command itself
                   "[inference]", "on every point check 1 tests",        # finding 3
                   "made-up replies over all 48 keys",                    # finding 3
                   "company recall", "no pattern",                        # finding 4
                   "worked out by hand", "D68",                          # finding 5
                   "git-ignored until the results pull request",          # finding 9
                   "By merging this pull request, the owner accepts"):   # the reading of the failed rule
        assert needle in text, needle
    assert "So the set matches its format" not in text
