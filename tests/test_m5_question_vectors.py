"""M5 task S7b: the question vectors for the 48 M5 questions, and their retrieval scores (D68)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULT = ROOT / "eval/results/retrieval_2026-12-01_m5.json"


def d68():
    return (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8").split("## D68.")[1].split("\n## ")[0]


def test_the_result_is_the_m5_set():
    r = json.loads(RESULT.read_text(encoding="utf-8"))
    assert r["questions"] == "eval/test_set_m5_seal.json (M5 set)" and r["n_questions"] == 48


def test_d68_gives_the_scores_from_the_file():
    r = json.loads(RESULT.read_text(encoding="utf-8"))
    s = r["full"]["level2_1024"]["20"]["summary"]
    text = d68()
    for kind in ("level2", "many", "two_years"):
        assert f"{kind} {s[kind]['mean']:.2f}" in text, kind
    assert f"{s['all']['n']} of the 48" in text
    # PR #131 review, finding 3: the per-kind counts of unscored questions come from the file.
    missing = {k: 16 - s[k]["n"] for k in ("level2", "many", "two_years")}
    assert missing == {"level2": 1, "many": 0, "two_years": 3}
    assert f"{missing['level2']} Level 2-kind and {missing['two_years']} two-year questions have none" in text
    # finding 4: the higher Level 1 score for Level 2-kind questions is given too
    l1 = r["full"]["level1_1024"]["20"]["summary"]["level2"]["mean"]
    assert f"{l1:.2f}" in text and "the largest k" in text


def test_d68_says_where_the_token_count_was_read():
    # PR #131 review, finding 2.
    text = d68()
    assert "1,832 tokens" in text and "the script's printed output" in text and "not in the result file" in text
    assert '"yes"' in text.lower()


def test_the_answer_runs_use_k_8():
    # PR #131 review, finding 3: read the default from run_answers, not from D68's text.
    import importlib.util
    spec = importlib.util.spec_from_file_location("run_answers", ROOT / "scripts" / "run_answers.py")
    ra = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ra)
    assert ra.build_parser().parse_args(["--level", "3"]).k == 8
    assert "k=8" in d68()


def test_d68_does_not_overstate():
    # PR #131 review, finding 1.
    text = d68()
    assert "well under half" not in text and "[inference]" in text
