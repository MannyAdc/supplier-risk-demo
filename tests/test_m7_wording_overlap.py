"""The wording check for the M7 sealed set (specs/006-judge-fix/plan.md, task 4).

The separate writer session runs this file with M7_OVERLAP_QUESTIONS pointing at its sealed file. It
compares each question with every wording the building session has seen, which since M6 also holds
the M6 set (unsealed, D86) and the M7 plan folder, and prints only the IDs of close questions and
their source files, never their text. The building session never sets M7_OVERLAP_QUESTIONS. Without
it, only the tests on made-up repositories run, so CI needs no git-ignored file. The writer runs this
file and does not read it (specs/006-judge-fix/writer-brief.md).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import test_m6_wording_overlap as m6t  # noqa: E402
from procrisk import wording_overlap as wo  # noqa: E402

M6_FILE = "eval/sealed_m6/questions_m6.jsonl"


# Every made-up wording below uses topics that no M5 or M6 question has (orchard frost, violin
# strings, ferries, lighthouses, beekeeping), checked through testset.load on 3 Dec 2026, so this file
# reveals no real question and nothing of the M7 changes (PR #166 review, finding 1).
SET_LINE = {"id": "M6-X-01", "question": "Which firms named orchard frost in the older report only?"}
PLAN_PHRASE = "a made-up plan phrase about violin strings and ferry timetables"
SEALED_LINE = {"id": "M7-X-01", "question": "Which firms mention lighthouse upkeep in their reports?"}


def make_root(tmp_path, skip=()):
    """The M6 made-up repository, plus a made-up M7 plan, a made-up M6 set (git-ignored in the real
    repository, so untracked here) and a file in the M7 sealed folder, which the check must leave out."""
    root = m6t.make_root(tmp_path)
    if "specs/006-judge-fix/plan.md" not in skip:
        m6t.write(root, "specs/006-judge-fix/plan.md", f'The plan says "{PLAN_PHRASE}".')
    m6t.write(root, "eval/sealed_m7/questions_m7.jsonl", json.dumps(SEALED_LINE))
    m6t.git(root, "add", "-A", "-f")
    if M6_FILE not in skip:
        m6t.write(root, M6_FILE, json.dumps(SET_LINE))
    return root


def test_the_m7_sources_hold_the_m6_set_and_the_m7_plan(tmp_path):
    ex = wo.m7_examples(make_root(tmp_path))
    assert SET_LINE["question"] in ex                                      # the M6 set
    assert PLAN_PHRASE in ex                                               # an M7 plan phrase
    assert "Which firms talk about wildfires?" in ex                       # the M5 set, as in M6
    assert SEALED_LINE["question"] not in ex                               # the M7 sealed folder


@pytest.mark.parametrize("missing", [M6_FILE, "specs/006-judge-fix/plan.md"])
def test_each_missing_m7_source_stops_the_check(tmp_path, missing):
    with pytest.raises((FileNotFoundError, wo.CheckError)):
        wo.m7_examples(make_root(tmp_path, skip=(missing,)))


def run_check(tmp_path, sealed_text):
    sealed = tmp_path / "q.jsonl"
    sealed.write_text(sealed_text, encoding="utf-8")
    env = {**os.environ, "M7_OVERLAP_QUESTIONS": str(sealed), "M7_OVERLAP_ROOT": str(make_root(tmp_path / "repo"))}
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider",
                          str(Path(__file__)) + "::test_the_sealed_set_has_no_close_match"],
                         capture_output=True, text=True, env=env, cwd=ROOT)
    return run.returncode, run.stdout + run.stderr


def test_a_question_close_to_the_m6_set_fails_with_its_id_and_source_only(tmp_path):
    code, out = run_check(tmp_path, json.dumps({"id": "M7-X-02", "question": SET_LINE["question"][:-1] + " SECRETWORD?"}))
    assert code != 0 and "(fail)" in out and "M7-X-02: " + M6_FILE in out
    assert "SECRETWORD" not in out and "orchard" not in out


def test_a_fresh_question_passes(tmp_path):
    code, out = run_check(tmp_path, json.dumps({"id": "M7-X-03", "question": "Which banks discuss beekeeping grants?"}))
    assert code == 0 and "(pass)" in out


def test_the_sealed_set_has_no_close_match():
    path = os.environ.get("M7_OVERLAP_QUESTIONS")
    if not path:
        pytest.skip("M7_OVERLAP_QUESTIONS is not set (only the separate writer session sets it)")
    root = Path(os.environ.get("M7_OVERLAP_ROOT") or ROOT)
    try:
        records = wo.load_records(path)
        sources = wo.m7_sources(root)
    except (wo.CheckError, FileNotFoundError) as e:
        pytest.fail(str(e), pytrace=False)       # fixed messages: a line number and a field, no text
    except Exception as e:                       # anything else: its name only, no traceback
        pytest.fail(f"{type(e).__name__} (no text shown)", pytrace=False)
    examples = list(sources)
    ids = wo.close_ids(records, examples)
    print(wo.report([r["question"] for r in records], examples))
    print("close: " + (", ".join(ids) if ids else "none"))
    for qid, srcs in wo.close_sources(records, sources).items():
        print(f"{qid}: {', '.join(srcs)}")
    del records, sources, examples
    n = len(ids)                                 # a plain number: pytest would print a call's arguments
    assert n == 0, f"{n} close"
