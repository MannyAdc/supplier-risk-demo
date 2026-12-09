"""No fixed prompt holds an answer or a passage of the M8 questions.

The check of test_answer.py reads the older formats only (its file is frozen for M6), so it found no passages in an M8 file.
This one uses its functions on the M8 format. It reads the open questions, and the hidden file when the owner sets
M8_LEAK_QUESTIONS. The building session never sets it. Every assert compares plain numbers, so a failure prints no key.
"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import test_answer as leak  # noqa: E402
from procrisk import explain_grader  # noqa: E402

MIN_PHRASE = 25                                 # the quote check's minimum, as in test_answer.py


def m8_keys(path) -> tuple:
    """Numbers, text answers and passages of an M8 file. `needs` holds a list of passages for each fact. A file that cannot be
    read fails without a traceback, because a traceback would print a line of it."""
    try:
        numbers, texts, _ = leak.answer_keys(path)
        rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
        return numbers, texts, {p["phrase"] for r in rows for fact in r["needs"] for p in fact if len(p["phrase"]) >= MIN_PHRASE}
    except Exception as e:                                          # noqa: BLE001
        problem = type(e).__name__
    pytest.fail(f"the question file cannot be read ({problem})", pytrace=False)


def company_names() -> dict:
    """The 20 companies and the 4 new ones."""
    new = json.loads((ROOT / "config" / "m8_new_companies.json").read_text(encoding="utf-8"))["companies"]
    return (json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
            | {c["ticker"]: c.get("aliases") or [c["company"]] for c in new})


def test_an_unreadable_file_prints_no_line_of_it(tmp_path):
    path = tmp_path / "q.jsonl"
    path.write_text('{"question": "SECRET', encoding="utf-8")
    with pytest.raises(pytest.fail.Exception) as e:
        m8_keys(path)
    assert "SECRET" not in str(e.value) and e.value.pytrace is False and e.value.__context__ is None


def test_the_names_of_the_new_companies_are_checked():
    assert {"DIS", "BMY", "AXP", "LRCX", "AAPL"} <= set(company_names())


def prompts() -> dict:
    return leak.checked_prompts() | {"explain_grader.SYSTEM": explain_grader.SYSTEM}


def test_the_passages_of_the_m8_format_are_read(tmp_path):
    path = tmp_path / "q.jsonl"
    path.write_text(json.dumps({"answer": 2.5, "alternatives": [], "needs": [[{"phrase": "a passage that is long enough to count"}, {"phrase": "short"}]]}),
                    encoding="utf-8")
    assert m8_keys(path) == ({2.5}, set(), {"a passage that is long enough to count"})


def test_a_planted_leak_is_found():
    key = (set(), set(), {"a passage that is long enough to count here in this test"})
    assert len(leak.leaks("Say: a passage that is long enough to count here in this test.", key, {})) > 0


def test_no_prompt_holds_an_m8_answer_or_passage():
    keys = m8_keys(os.environ.get("M8_LEAK_QUESTIONS") or ROOT / "eval" / "questions_m8_tune.jsonl")
    n_keys, n_phrases = sum(len(k) for k in keys), len(keys[2])
    assert n_keys > 0 and n_phrases > 0, "the file gave no keys or no passages"
    found = {name: leak.leaks(prompt, keys, company_names()) for name, prompt in prompts().items()}
    report, n_leaks = leak.leak_report(found), sum(len(v) for v in found.values())
    del found, keys
    assert n_leaks == 0, report
    print(f"prompt-leak check: 0 leaks, {n_phrases} passages read (pass)")
