"""M5 task S7d: the scorer handles the M5 question shapes (specs/004-ai-router measurement-rules.md).

Every record here is made up. The shapes come from the unsealed M5 set (D65): yes or no choice
questions about one year, "which companies" questions limited to one fiscal year, and Level 2
set questions about two years.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
sa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sa)

ALIASES = sa._aliases()
RANKS = sa.filing_ranks()
YEARS = sa.year_ranks()
YES_NO = ["yes", "no"]


def test_yes_or_no_answers_are_read_only_when_exact():
    # PR #129 review, findings 1 and 2: free text goes to the grader, not to word rules.
    assert sa.choice_of("Yes", YES_NO) == "yes" and sa.choice_of("no.", YES_NO) == "no"
    assert sa.choice_of("Yes, the fiscal 2025 10-K mentions it.", YES_NO) is None
    # the M2 two-year reading is unchanged
    assert sa.choice_of("Both filings mention it.", ["both", "only fiscal 2025", "only fiscal 2024", "neither"]) == "both"


def test_a_grade_decides_a_choice_question():
    q = {"qid": "x", "answer_kind": "choice", "options": YES_NO, "answer": "no"}
    reply = {"answer": "The filing does not mention it.", "refused": False}
    assert sa.correct(q, reply, grade="no")
    assert not sa.correct(q, reply, grade="unclear")
    assert not sa.correct(q, reply)          # no grade: free text is not read


def test_year_ranks_is_read_once():
    # PR #129 review, finding 4.
    assert sa.year_ranks() is sa.year_ranks()


def test_the_docstring_names_choice_answers_and_the_grader():
    # PR #129 review, finding 6.
    assert "choice" in sa.__doc__ and "grades" in sa.__doc__


def test_the_plan_moves_the_route_check_to_s8():
    # PR #129 review, finding 3.
    plan = (ROOT / "specs/004-ai-router/plan.md").read_text(encoding="utf-8")
    s7d = next(l for l in plan.splitlines() if l.startswith("| S7d |"))
    s8 = next(l for l in plan.splitlines() if l.startswith("| S8 |"))
    assert "keyword_routes.json" not in s7d and "keyword_routes.json" in s8 and "grader" in s7d


def accession(ticker, year):
    return next(a for a, (t, r) in RANKS.items() if t == ticker and YEARS[(ticker, year)] == r)


def test_year_ranks_follow_the_filing_list():
    for (ticker, year), rank in YEARS.items():
        assert rank in ("newer", "older")
    newest = {t: max(y for (tt, y) in YEARS if tt == t) for (t, _) in YEARS}
    assert all(YEARS[(t, y)] == "newer" for t, y in newest.items())


def test_a_set_answer_for_one_named_year_needs_that_years_filing():
    ba_old = min(y for (t, y) in YEARS if t == "BA")
    q = {"qid": "x", "answer_kind": "set", "fiscal_years": [ba_old], "tickers": [], "expected_path": "many"}
    need = sa._named_filings(q, {"companies": ["BA"], "refused": False}, ALIASES)
    assert need == {("BA", "older")}
    record = {"reply": {"companies": ["BA"], "refused": False},
              "quotes": [{"chunk_id": accession("BA", ba_old) + ":00001", "status": "exact", "quote": "q"}]}
    assert sa.quote_support(q, record, RANKS, ALIASES) == "supported"


def test_a_set_answer_with_no_year_still_needs_the_newer_filing():
    q = {"qid": "x", "answer_kind": "set", "fiscal_years": [], "tickers": [], "expected_path": "many"}
    assert sa._named_filings(q, {"companies": ["BA"], "refused": False}, ALIASES) == {("BA", "newer")}
    # M2 type D questions have no expected_path, and keep the old rule
    assert sa._named_filings({"answer_kind": "set"}, {"companies": ["BA"], "refused": False}, ALIASES) == {("BA", "newer")}


def test_a_two_year_set_question_is_not_quote_checked():
    # "Both filings mention X", or "mentioned X in 2024 but not 2025": the filings a quote must come
    # from depend on the wording, so the quote check does not apply. The answer is still scored.
    for years in ([], [2024, 2025]):
        q = {"qid": "x", "answer_kind": "set", "fiscal_years": years, "tickers": [], "expected_path": "level2"}
        assert sa._named_filings(q, {"companies": ["BA"], "refused": False}, ALIASES) is None
        assert sa.correct(q | {"answer": ["BA"]}, {"companies": ["Boeing"], "refused": False}, ALIASES)


def test_a_yes_or_no_question_is_not_quote_checked():
    q = {"qid": "x", "answer_kind": "choice", "options": YES_NO, "fiscal_years": [2025], "tickers": ["BA"],
         "expected_path": "level2"}
    assert sa._named_filings(q, {"answer": "yes", "refused": False}, ALIASES) is None
