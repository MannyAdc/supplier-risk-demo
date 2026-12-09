"""The wording check for the M6 sealed set (specs/005-level3-search research R6, task T1 part 2).

The separate writer session runs this file with M6_OVERLAP_QUESTIONS pointing at its sealed file.
The check compares each question with every wording the building session has seen, and prints
the IDs of close questions (never their text) in the writer's own transcript, so they can be
rewritten. The building session never sets M6_OVERLAP_QUESTIONS. Without it, only the tests on
made-up files below run, so CI needs no git-ignored file.

M6_OVERLAP_ROOT is set only by the subprocess tests below, to point the check at a made-up
repository. The writer never sets it, so its run reads this repository.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import wording_overlap as wo  # noqa: E402

M5_FILE = "eval/sealed_m5/questions_m5.jsonl"


def git(root, *args):
    # Git variables from a hook must not point these commands at the real repository.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", *args], cwd=root, env=env, check=True, capture_output=True)


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def make_root(tmp_path, skip=()):
    """A made-up git repository with every source the M6 check reads, minus the ones in `skip`."""
    files = {
        "specs/004-ai-router/spec.md": 'Ask "Which firms mention tariffs?" or "in both of its last two filings".',
        "specs/005-level3-search/plan.md": 'Say "Who worries about hydrogen fuel?" and "how many years" and '
                                           '"the newest filing of each listed manufacturing company".',
        "src/procrisk/agent/ai_router.py": 'P = "Which carmakers discuss recalls?"',
        "src/procrisk/agent/router4.py": 'R = "Which shippers mention canal delays?"',
        "src/procrisk/questions.py": (
            'def f(label, name, x):\n'
            '    a = f"Which of the companies in this corpus mention {label} in their most recent 10-K?"\n'
            '    b = (f"By how much did {name} change its {x}? "\n'
            '         "Give a negative number for a decrease.")\n'
            '    c = "does this regex match?"\n'
            '    return a, b, c\n'),
        "docs/LIMITS.md": 'Wordings such as "Did Boeing mention tariffs in both fiscal 2024 and fiscal 2025?" go Level 2.',
        "tests/test_x.py": 'Q = "Which companies, among Apple and Ford, mention tariffs in their 10-Ks?"',
        "eval/sealed/questions_test.jsonl": json.dumps({"qid": "T", "question": "How many employees did Apple have at year end?"}),
        "eval/questions_draft.jsonl": json.dumps({"qid": "D", "question": "Who audits Microsoft"}),
        "eval/questions_handmade.jsonl": json.dumps({"qid": "H", "question": "Did Intel name Intel 14A as a risk?"}),
        "eval/grader_check.jsonl": json.dumps({"id": "G", "question": "Did Examplo Corp mention drought in both years"}),
    }
    for rel, text in files.items():
        if rel not in skip:
            write(tmp_path, rel, text)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "-A")
    if M5_FILE not in skip:   # git-ignored in the real repository, so it is never tracked
        write(tmp_path, M5_FILE, json.dumps({"id": "N", "question": "Which firms talk about wildfires?"}))
    return tmp_path


def test_the_examples_hold_every_source_named_in_r6(tmp_path):
    root = make_root(tmp_path)
    ex = wo.m6_examples(root)
    for text in ("Which firms mention tariffs?", "Who worries about hydrogen fuel?", "Which carmakers discuss recalls?",
                 "Did Boeing mention tariffs in both fiscal 2024 and fiscal 2025?",
                 "Which companies, among Apple and Ford, mention tariffs in their 10-Ks?",
                 "How many employees did Apple have at year end?", "Who audits Microsoft?",
                 "Did Intel name Intel 14A as a risk?", "Did Examplo Corp mention drought in both years?",
                 "Which firms talk about wildfires?",
                 "the newest filing of each listed manufacturing company"):
        assert text in ex, text
    # Templates keep their fixed words up to the last "?", and placeholders are dropped.
    assert "Which of the companies in this corpus mention in their most recent 10-K?" in ex
    assert "By how much did change its?" in ex
    # A plain string with "?" is not a template. (Quoted in a tracked file, it still counts as a
    # seen question through the general scan.) A phrase under 5 content words is not an example.
    assert "does this regex match?" not in wo.template_wordings(root / "src/procrisk/questions.py")
    assert "how many years" not in ex and "in both of its last two filings" not in ex


@pytest.mark.parametrize("missing", ["specs/004-ai-router/spec.md", "specs/005-level3-search/plan.md",
                                     "src/procrisk/agent/ai_router.py", "src/procrisk/questions.py",
                                     "eval/sealed/questions_test.jsonl", "eval/questions_draft.jsonl",
                                     "eval/questions_handmade.jsonl", M5_FILE])
def test_each_missing_source_stops_the_check(tmp_path, missing):
    # The writer's run must not pass because a source is absent from its checkout.
    with pytest.raises((FileNotFoundError, wo.CheckError)):
        wo.m6_examples(make_root(tmp_path, skip=(missing,)))


def test_close_ids_names_only_the_close_questions(tmp_path):
    ex = wo.m6_examples(make_root(tmp_path))
    records = [{"id": "M6-M-01", "question": "Which firms talk about wildfires in their filings?"},
               {"id": "M6-M-02", "question": "Which of the companies in this corpus mention cyber attacks in their most recent 10-K?"},
               {"id": "M6-T-01", "question": "Did Boeing describe supply chain strain in both of its last two reports?"},
               {"id": "M6-L-01", "question": "Over how many years did Apple mention tariffs?"}]
    assert wo.close_ids(records, ex) == ["M6-M-01", "M6-M-02"]


def run_check(tmp_path, sealed_text, root=None):
    sealed = tmp_path / "q.jsonl"
    sealed.write_text(sealed_text, encoding="utf-8")
    env = {**os.environ, "M6_OVERLAP_QUESTIONS": str(sealed), "M6_OVERLAP_ROOT": str(root or make_root(tmp_path / "repo"))}
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider",
                          str(Path(__file__)) + "::test_the_sealed_set_has_no_close_match"],
                         capture_output=True, text=True, env=env, cwd=ROOT)
    return run.returncode, run.stdout + run.stderr


def test_a_failing_run_prints_ids_and_no_question_text(tmp_path):
    code, out = run_check(tmp_path, json.dumps({"id": "M6-L-07",
                                                 "question": "How many employees did Apple have at year end SECRETWORD?"}))
    assert code != 0 and "(fail)" in out and "M6-L-07" in out
    assert "SECRETWORD" not in out


def test_a_failing_run_names_the_sources_of_each_close_question(tmp_path):
    # PR #155 review, finding 2: a flag from a source written after the seal can only be judged
    # when the run says which source matched. File names are not sealed text.
    code, out = run_check(tmp_path, json.dumps({"id": "M6-M-04", "question": "Which carmakers discuss recalls SECRETWORD?"}))
    assert code != 0 and "M6-M-04: src/procrisk/agent/ai_router.py" in out
    assert "SECRETWORD" not in out and "carmakers" not in out


def test_a_malformed_line_prints_no_text(tmp_path):
    code, out = run_check(tmp_path, '{"id": "M6-M-01", "question": "SECRETWORD is here" BROKEN\n')
    assert code != 0 and "line 1" in out
    assert "SECRETWORD" not in out


def test_a_record_without_an_id_prints_no_text(tmp_path):
    code, out = run_check(tmp_path, json.dumps({"question": "How many employees did Apple have at year end SECRETWORD?"}))
    assert code != 0 and "line 1" in out and "id" in out
    assert "SECRETWORD" not in out and "Apple" not in out


def test_a_malformed_source_line_prints_no_text(tmp_path):
    root = make_root(tmp_path / "repo")
    write(root, M5_FILE, '{"id": "N", "question": "SOURCESECRET here" BROKEN\n')
    code, out = run_check(tmp_path, json.dumps({"id": "M6-M-01", "question": "Which banks discuss deposit flight?"}), root)
    assert code != 0 and "line 1" in out
    assert "SOURCESECRET" not in out


def test_the_sealed_set_has_no_close_match():
    path = os.environ.get("M6_OVERLAP_QUESTIONS")
    if not path:
        pytest.skip("M6_OVERLAP_QUESTIONS is not set (only the separate writer session sets it)")
    root = Path(os.environ.get("M6_OVERLAP_ROOT") or ROOT)
    try:
        records = wo.load_records(path)
        sources = wo.m6_sources(root)
    except (wo.CheckError, FileNotFoundError) as e:
        pytest.fail(str(e), pytrace=False)       # fixed messages: a line number and a field, no text
    except Exception as e:                       # anything else: its name only, no traceback
        pytest.fail(f"{type(e).__name__} (no text shown)", pytrace=False)
    examples = list(sources)
    ids = wo.close_ids(records, examples)
    print(wo.report([r["question"] for r in records], examples))
    print("close: " + (", ".join(ids) if ids else "none"))
    # The source files of each close question, so a flag from a file written after the seal can be
    # told apart (PR #155 review, finding 2). File names only.
    for qid, srcs in wo.close_sources(records, sources).items():
        print(f"{qid}: {', '.join(srcs)}")
    del records, sources, examples
    # Assert on a plain number: a call inside the assert would make pytest print its arguments,
    # which are the sealed questions (PR #117 review, finding 1).
    n = len(ids)
    assert n == 0, f"{n} close"
