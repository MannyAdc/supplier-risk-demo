"""M6 task T10: the owner's first check on the sealed set (D85, PR #155 review finding 4).

scripts/check_m6_set.py prints only counts, field names and pass or fail, never a question or a key.
These tests run it on made-up files only. No test opens a sealed folder.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_m6_set.py"
KINDS = {"M": "many", "T": "two_years", "B": "many_two_years", "L": "level2"}


def records():
    out = []
    for letter, kind in KINDS.items():
        for n in range(1, 13):
            r = {"id": f"M6-{letter}-{n:02d}", "kind": kind, "expected_path": kind,
                 "question": f"SECRETQUESTION {letter}{n}?", "expected_tickers": [], "expected_fiscal_years": [],
                 "expected_relation": "", "needs_meaning": n <= 4, "answer_kind": "number", "answer": 1,
                 "alternatives": [], "options": [], "tolerance_abs": None,
                 "evidence": [{"accession": "a", "ticker": "AAPL", "phrase": "SECRETPHRASE"}]}
            if kind == "many_two_years":
                r.update(expected_relation="both", answer_kind="set", answer=["SECRETTICKER"], not_compared=[])
            if kind == "two_years":
                r.update(answer_kind="choice", answer="both", options=["both", "neither"])
            out.append(r)
    return out


def run(tmp_path, rows, extra_lines=()):
    path = tmp_path / "set.jsonl"
    path.write_text("\n".join([json.dumps(r) for r in rows] + list(extra_lines)) + "\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True, cwd=ROOT)
    return p.returncode, p.stdout + p.stderr


def no_secret(out):
    return not any(s in out for s in ("SECRETQUESTION", "SECRETPHRASE", "SECRETTICKER"))


def test_a_good_set_passes_with_counts_and_names_only(tmp_path):
    code, out = run(tmp_path, records())
    assert code == 0 and no_secret(out)
    for line in ("questions: 48", "not objects: 0", "ids ok: True", "kinds: level2 12, many 12, many_two_years 12, two_years 12",
                 "kind equals expected_path: 48", "missing fields: none", "evidence items: 48",
                 "needs_meaning true: 16", "check 1: pass"):
        assert line in out, line


def test_a_missing_field_or_a_bad_id_fails_by_name(tmp_path):
    rows = records()
    del rows[0]["answer"]
    rows[1]["id"] = "M6-M-99"
    rows[13]["options"] = []                       # a choice key with no options
    rows[30]["expected_relation"] = "sometimes"    # not a relation
    del rows[31]["evidence"][0]["phrase"]
    code, out = run(tmp_path, rows)
    assert code == 1 and no_secret(out) and "check 1: fail" in out
    for line in ("ids ok: False", "answer: 1", "choice without options: 1", "bad relation: 1",
                 "evidence item without accession or phrase: 1"):
        assert line in out, line


def test_a_line_that_is_not_an_object_is_counted_without_its_text(tmp_path):
    code, out = run(tmp_path, records(), extra_lines=['["SECRETQUESTION list"]', '{"broken SECRETQUESTION'])
    assert code == 1 and no_secret(out)
    assert "questions: 50" in out and "not objects: 2" in out
