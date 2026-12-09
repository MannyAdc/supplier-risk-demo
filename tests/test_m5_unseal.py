"""M5 task S7c, last step: the owner unseals the M5 set (AGENTS.md, the M5 sealed-set rule).

The owner said yes to removing the eight blocks ("Yes, remove them", 1 Dec 2026). The hash stays
pinned in tests/test_test_set_m5_seal.py, so the file can still not change unseen.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_the_seal_record_says_unsealed():
    seal = json.loads((ROOT / "eval/test_set_m5_seal.json").read_text(encoding="utf-8"))
    assert seal["unsealed"] is True and seal["sealed"] == "2026-12-01" and seal["unsealed_on"] == "2026-12-01"


def test_d64_records_the_unseal():
    text = (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8").split("## D64.")[1].split("\n## ")[0]
    for needle in ('"Yes, remove them"', "eight blocks", "measurement-rules.md", "git-ignored", "hash"):
        assert needle in text, needle


def test_the_owner_removes_the_blocks_in_their_own_commit():
    # PR #127 review, finding 1: Claude must not weaken its own permission settings, even when
    # asked, so the owner removes the blocks, as in M2 (D29, D32). This pull request does not.
    text = (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8").split("## D64.")[1].split("\n## ")[0]
    assert "in the owner's own commit" in text and "D29" in text
    assert "failed first and passed on one rerun" in text       # finding 3
    assert "returns to main" in text                           # finding 2
