"""The test of a standard list of ignored words (specs/007-search-tuning/stoplist.md). No database, no model call."""
import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import retrieve  # noqa: E402

_spec = importlib.util.spec_from_file_location("stoplist_test", ROOT / "scripts" / "stoplist_test.py")
st = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(st)

ELEVEN = {"according", "corpus", "recent", "mention", "change", "between", "give", "negative", "number", "decrease", "new"}


def words(pattern) -> set:
    return set(re.findall(r"[\w-]+", pattern.pattern[3:-3]))


def test_the_shown_list_is_the_old_one_without_the_eleven_words():
    old, trimmed = words(st.LISTS["old"]), words(st.LISTS["trimmed"])
    assert len(old) == 51
    assert trimmed == old - ELEVEN


def test_the_tool_keeps_the_tested_list_and_the_product_uses_the_shown_one():
    # D119: the product dropped the 11 words. The tool still names the 51-word list it tested.
    assert words(retrieve._STOP) == words(st.LISTS["trimmed"])
    assert st.LISTS["old"] is not retrieve._STOP


def test_the_standard_list_adds_no_word_to_postgres_own_list():
    text = "which companies in US dollars mention negative cash in this corpus"
    assert st.LISTS["standard"].sub(" ", text) == text


def test_the_list_is_set_only_while_the_search_runs():
    before = retrieve._STOP
    with st.using(st.LISTS["standard"]):
        assert retrieve._STOP is st.LISTS["standard"]
        assert "corpus" in retrieve._keyword_query("Did Boeing report a negative number in this corpus?", {})
    assert retrieve._STOP is before
    with pytest.raises(RuntimeError):
        with st.using(st.LISTS["trimmed"]):
            raise RuntimeError
    assert retrieve._STOP is before


@pytest.mark.parametrize("wins, losses, choice", [(0, 0, "standard"), (0, 1, "standard"), (2, 3, "standard"),
                                                  (0, 2, "old"), (1, 3, "old"), (5, 0, "standard")])
def test_the_standard_list_passes_when_it_loses_at_most_one_more_than_it_wins(wins, losses, choice):
    assert st.decide({"wins": wins, "losses": losses}) == choice


def test_older_questions_about_any_one_company_with_a_key_are_taken():
    rows = [
        {"qid": "a", "tickers": ["BA"], "qtype": "level2", "evidence": [{"accession": "x", "phrase": "p"}]},
        {"qid": "b", "tickers": ["BA", "F"], "qtype": "level2", "evidence": [{"accession": "x", "phrase": "q"}]},
        {"qid": "c", "tickers": ["BA"], "qtype": "many", "evidence": [{"accession": "x", "phrase": "r"}]},
        {"qid": "d", "tickers": ["BA"], "qtype": "level2", "evidence": []},
        {"qid": "e", "ticker": "BA", "qtype": "R", "evidence": [{"accession": "x", "phrase": "s"}]},
    ]
    assert [q["qid"] for q in st.older(rows, template=False)] == ["a"]
    assert [q["qid"] for q in st.older(rows, template=True)] == ["a", "c", "e"]


def test_older_questions_with_the_same_passages_count_once():
    rows = [{"qid": q, "tickers": ["BA"], "qtype": "level2", "evidence": [{"accession": "x", "phrase": "p"}]} for q in "ab"]
    assert [q["qid"] for q in st.older(rows, template=False)] == ["a"]


def test_the_search_is_the_live_one(monkeypatch):
    seen = []

    def fake(conn, question, qvec, dimensions, k, aliases, exact=True):
        seen.append((question, dimensions, k, exact))
        return [{"chunk_id": "c1", "accession": "x", "item": "1A", "text": "t"}], None

    monkeypatch.setattr(st.search_text, "level2_text", fake)
    rows = st.pieces(None, {"question": "q?"}, "[0.1]", {})
    assert seen == [("q?", 1024, 8, True)] and rows[0]["chunk_id"] == "c1"


def _no_real_run(monkeypatch):
    """Nothing in these tests may load the questions or reach the database, even if the guard breaks."""
    def boom(*a, **k):
        raise AssertionError("the real test would run")
    for name in ("question_sets", "run"):
        monkeypatch.setattr(st, name, boom)
    monkeypatch.setattr(st.config, "load_env", boom)


def test_the_test_runs_once_even_with_another_folder(tmp_path, monkeypatch, capsys):
    _no_real_run(monkeypatch)
    monkeypatch.setattr(st, "RESULTS", tmp_path)
    monkeypatch.setattr(st, "RESULT", tmp_path / "stoplist_2026-12-06" / "result.txt")
    (tmp_path / "stoplist_2026-12-07").mkdir()
    (tmp_path / "stoplist_2026-12-07" / "result.txt").write_text("done\n", encoding="utf-8")
    assert st.main([]) == 2
    assert "runs once" in capsys.readouterr().err
    assert not st.RESULT.exists()


def test_the_result_has_one_fixed_place():
    assert st.RESULT == ROOT / "eval" / "results" / "stoplist_2026-12-06" / "result.txt"
    assert st.RESULTS == ROOT / "eval" / "results"


def test_the_report_counts_the_questions_that_get_the_larger_text():
    sets = {"open M8": ([{"qid": "a", "question": "Did Apple mention tariffs?"},
                         {"qid": "b", "question": "Did Apple or Microsoft mention tariffs?"}], True)}
    found = {name: {"a": True, "b": False} for name in st.LISTS}
    lines = st.report(sets, found, {"AAPL": ["Apple"], "MSFT": ["Microsoft"]})
    assert any("open M8" in l and "1 of 2 get up to 24,000 characters" in l for l in lines)


def test_a_missing_question_vector_stops_the_run_before_any_search():
    with pytest.raises(SystemExit, match="missing"):
        st.vectors([{"qid": "a", "question": "never embedded?"}], {})
