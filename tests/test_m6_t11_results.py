"""The T11 results record (D88): the three runs on the M6 set, their grades, the comparison and the
miss review. The checks read committed files only, so they also run in CI."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "eval" / "runs"
RESULTS = ROOT / "eval" / "results" / "m6_t11_2026-12-03"
LOGS = {
    "level4": "20261203_0629_level4_deepseek.v3.2_m6",
    "level3": "20261203_0642_level3_deepseek.v3.2_ai_m6",
    "level2": "20261203_0652_level2_deepseek.v3.2_m6",
}


def _records(stem):
    return [json.loads(line) for line in (RUNS / f"{stem}.jsonl").open(encoding="utf-8") if line.strip()]


def _d88():
    text = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
    start = text.index("## D88.")
    nxt = text.find("\n## D", start + 1)
    return text[start:] if nxt == -1 else text[start:nxt]


@pytest.mark.parametrize("name", LOGS)
def test_each_log_holds_the_48_questions_once_with_no_error(name):
    rows = _records(LOGS[name])
    assert len(rows) == 48
    assert len({r["qid"] for r in rows}) == 48
    assert all(r["qid"].startswith("M6-") for r in rows)
    assert not [r["qid"] for r in rows if r.get("error")]


@pytest.mark.parametrize("name", LOGS)
def test_each_log_was_graded_once(name):
    assert (RUNS / f"{LOGS[name]}.grades.json").exists()


def test_level4_and_level3_costs_match_the_record_and_the_question_limit():
    for name, total in (("level4", 1.2882), ("level3", 0.9013)):
        costs = [r["cost_usd"] for r in _records(LOGS[name])]
        assert round(sum(costs), 4) == total
        assert max(costs) <= 0.25


def test_level2_tokens_match_the_record():
    rows = _records(LOGS["level2"])
    assert sum(r["input_tokens"] for r in rows) == 190552
    assert sum(r["output_tokens"] for r in rows) == 8302


def test_the_tools_results_are_kept():
    compare = (RESULTS / "compare.md").read_text(encoding="utf-8")
    assert "Overall, SC-001: failed" in compare
    assert "Overall, SC-002: passed" in compare
    assert "SC-004: the most one question cost" in compare and "(cap 0.25): passed" in compare
    sc005 = (RESULTS / "sc005.md").read_text(encoding="utf-8")
    assert "Overall, SC-005: passed" in sc005
    assert "Level 4 wrong answers: 20 of 48" in (RESULTS / "miss_review.txt").read_text(encoding="utf-8")


def test_d88_records_the_results_and_the_negative_one():
    d = _d88()
    for s in ("28 of 48", "25 of 48", "10 of 48", "SC-001", "SC-002", "SC-004", "SC-005",
              "USD 1.2882", "USD 0.9013", "USD 0.1375", "USD 0.0012", "0 of 98", "20 of 79",
              "M6-L-12", "Yes, up to ceilings", "negative result"):
        assert s in d, s
    assert "SC-003" in d and "T12" in d


def test_d88_reports_the_unit_misses_and_the_miss_review_counts():
    d = _d88()
    assert "M6-L-01" in d and "M6-L-02" in d and "millions" in d
    assert "20 wrong answers" in d
    for s in ("7 questions", "3 questions", "M6-M-03", "4 questions", "6 questions"):
        assert s in d, s


# PR #158 review: cross-checks of D88 against the committed files.

def _compare_rows():
    """{qid: (kind, level4, level3, level2)} from compare.md's per-question lines."""
    out = {}
    for line in (RESULTS / "compare.md").read_text(encoding="utf-8").splitlines():
        parts = line.strip().split(" ")
        if len(parts) >= 5 and parts[0].startswith("M6-") and parts[1].endswith(":"):
            kind = parts[1][:-1]
            res = " ".join(parts[2:]).split(";")[0].split(", ")
            out[parts[0]] = (kind, *res)
    return out


def test_d88_table_matches_the_per_question_rows():
    rows = _compare_rows()
    assert len(rows) == 48
    d = _d88()
    for kind in ("many", "two_years", "many_two_years", "level2"):
        right = [sum(1 for r in rows.values() if r[0] == kind and r[i] == "right") for i in (1, 2, 3)]
        assert f"| {kind} (12) | {right[0]} | {right[1]} | {right[2]} |" in d, kind


def test_level3_paths_and_grader_calls_match_d88():
    l3 = _records(LOGS["level3"])
    paths = {}
    for r in l3:
        paths[r["path"]] = paths.get(r["path"], 0) + 1
    assert paths == {"many": 20, "level2": 16, "two_years": 12}
    assert sum(1 for r in l3 if r["qid"].startswith("M6-B-") and r["path"] == "many") == 8
    calls = []
    for name in ("level4", "level3", "level2"):
        grades = json.loads((RUNS / f"{LOGS[name]}.grades.json").read_text(encoding="utf-8"))["grades"]
        calls.append(sum(1 for g in grades.values() if g.get("source") == "grader"))
    assert calls == [0, 0, 7]
    assert "Calls 48," in (RESULTS / "run_l2.txt").read_text(encoding="utf-8")
    assert "Spent USD 0.0012" in (RESULTS / "run_grader.txt").read_text(encoding="utf-8")


def test_the_miss_review_shows_the_judges_note_for_the_quote_group():
    assert "note" in (RESULTS / "miss_review.py").read_text(encoding="utf-8")
    text = (RESULTS / "miss_review.txt").read_text(encoding="utf-8")
    blocks = {b.split(" ", 1)[0]: b for b in text.split("\n\n") if b.startswith("M6-")}
    for qid in ("M6-M-01", "M6-M-03", "M6-M-05"):
        assert "quote failed the quote check" in blocks[qid], qid
    for qid in ("M6-B-01", "M6-B-02", "M6-B-03", "M6-B-04", "M6-B-05", "M6-B-06", "M6-B-11"):
        assert "verdict=no" in blocks[qid], qid


def test_d88_is_plain_about_the_level3_ceiling_and_its_inferences():
    d = _d88()
    assert "did not fit" in d and "BUILD_LOG" in d
    assert '"Yes, it counts"' in d and "is asked in the pull request" not in d
    assert "--m6-set --confirm-cost" in d.split("The grader")[1].split("\n")[0]
    assert "page break" in d
    assert "did not run" in d.split("M6-L-04")[1].split("\n")[0]
    assert d.count("[inference]") >= 3
    assert "Why the scores are low" in d and "2 of 8" in d
