"""Loading the test set after the unseal (M2, task T020; specs/001 research R9 step 5).

Every test here uses a fake seal and a fake question file in tmp_path. None opens the real
test file.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import testset  # noqa: E402

MARKER = "MARKER-TEXT-THAT-MUST-NOT-BE-PRINTED"


def make(tmp_path, unsealed=True, rows=2, sha=None, total=None, write_file=True):
    data = "".join(json.dumps({"qid": f"T-{i}", "qtype": "A", "question": f"{MARKER} {i}?"}) + "\n"
                   for i in range(rows)).encode("utf-8")
    (tmp_path / "eval" / "sealed").mkdir(parents=True)
    if write_file:
        (tmp_path / "eval" / "sealed" / "questions_test.jsonl").write_bytes(data)
    seal = {"file": "eval/sealed/questions_test.jsonl", "sha256": sha or hashlib.sha256(data).hexdigest(),
            "total": rows if total is None else total, "unsealed": unsealed}
    (tmp_path / "eval" / "test_set_seal.json").write_text(json.dumps(seal), encoding="utf-8")
    return tmp_path


def test_loads_the_questions_when_unsealed_and_the_hash_matches(tmp_path):
    questions = testset.load(make(tmp_path))
    assert [q["qid"] for q in questions] == ["T-0", "T-1"]


def test_refuses_while_sealed(tmp_path):
    with pytest.raises(testset.SealError, match="sealed"):
        testset.load(make(tmp_path, unsealed=False))


def test_refuses_a_file_whose_hash_does_not_match(tmp_path):
    with pytest.raises(testset.SealError, match="SHA-256") as e:
        testset.load(make(tmp_path, sha="0" * 64))
    assert MARKER not in str(e.value)


def test_refuses_a_missing_file(tmp_path):
    with pytest.raises(testset.SealError, match="missing"):
        testset.load(make(tmp_path, write_file=False))


def test_refuses_a_count_that_does_not_match_the_seal(tmp_path):
    with pytest.raises(testset.SealError, match="50") as e:
        testset.load(make(tmp_path, total=50))
    assert MARKER not in str(e.value)


def test_the_real_seal_is_unsealed():
    seal = json.loads((ROOT / "eval" / "test_set_seal.json").read_text(encoding="utf-8"))
    assert seal["unsealed"] is True
