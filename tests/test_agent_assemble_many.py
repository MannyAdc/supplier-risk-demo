"""The many-companies answer, built by code from one finding per company (M2, task T014; User Story 2).

Each listed company needs a "yes" with a quote that passes the quote check. Filings that
were not searched, or whose result is unclear, are named in the answer and never listed.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk.agent import assemble, nodes  # noqa: E402


def acc(t):
    return f"ACC-{t}"


def sentence(t):
    return f"{t} notes that the war in Ukraine affects some of its suppliers and its costs."


TEXTS = {acc(t): f"Item 1A. {sentence(t)} Other text." for t in ("AAPL", "F", "PFE", "XOM", "WMT")}


def f(t, verdict):
    if verdict == "yes":
        return nodes.Finding(acc(t), t, 2026, verdict="yes", quote=sentence(t), chunk_id=f"{acc(t)}:2", searches=1)
    return nodes.Finding(acc(t), t, 2026, verdict=verdict, searches=0 if verdict == "not_searched" else 1)


def test_companies_are_the_yes_filings_with_passing_quotes():
    reply, quotes = assemble.many([f("AAPL", "yes"), f("F", "no"), f("PFE", "yes")], TEXTS)
    assert reply["companies"] == ["AAPL", "PFE"]
    assert reply["refused"] is False and reply["format_error"] is False
    assert [q["chunk_id"] for q in reply["quotes"]] == [f"{acc('AAPL')}:2", f"{acc('PFE')}:2"]
    assert [q["status"] for q in quotes] == ["exact", "exact"]
    assert "AAPL" in reply["answer"] and "PFE" in reply["answer"]


def test_a_yes_whose_quote_fails_the_recheck_is_not_listed():
    texts = {**TEXTS, acc("PFE"): "Item 1A. That sentence is not in this filing."}
    reply, quotes = assemble.many([f("AAPL", "yes"), f("PFE", "yes")], texts)
    assert reply["companies"] == ["AAPL"] and [q["chunk_id"] for q in quotes] == [f"{acc('AAPL')}:2"]
    assert "Unclear: PFE fiscal 2026" in reply["answer"]


def test_not_searched_and_unclear_filings_are_named_and_never_listed():
    reply, _ = assemble.many([f("AAPL", "yes"), f("F", "not_searched"), f("XOM", "unclear"), f("WMT", "no")], TEXTS)
    assert reply["companies"] == ["AAPL"] and reply["refused"] is False
    assert "Not searched: F fiscal 2026" in reply["answer"]
    assert "Unclear: XOM fiscal 2026" in reply["answer"]
    assert "WMT" not in reply["companies"]


def test_no_yes_among_searched_filings_is_an_empty_list_not_a_refusal():
    reply, quotes = assemble.many([f("AAPL", "no"), f("F", "no")], TEXTS)
    assert reply["companies"] == [] and reply["refused"] is False and quotes == []
    assert "No mention found in: AAPL fiscal 2026, F fiscal 2026." in reply["answer"]
    # Owner's decision, option c (D23): an empty list carries a plain caution line.
    assert reply["answer"].endswith(assemble.EMPTY_LIST_CAUTION)
    assert assemble.EMPTY_LIST_CAUTION == "A search can miss a passage, so 'no mention found' is not proof."


def test_a_non_empty_list_has_no_caution_line():
    reply, _ = assemble.many([f("AAPL", "yes"), f("F", "no")], TEXTS)
    assert assemble.EMPTY_LIST_CAUTION not in reply["answer"]


def test_every_group_is_named_and_unclear_is_never_called_no_mention():
    reply, _ = assemble.many([f("AAPL", "yes"), f("F", "no"), f("XOM", "unclear"), f("WMT", "not_searched")], TEXTS)
    assert "Companies whose filing mentions it: AAPL." in reply["answer"]
    assert "No mention found in: F fiscal 2026." in reply["answer"]
    assert "Unclear: XOM fiscal 2026." in reply["answer"] and "Not searched: WMT fiscal 2026." in reply["answer"]
    reply, _ = assemble.many([f("F", "no"), f("XOM", "unclear")], TEXTS)
    assert "No mention found in: F fiscal 2026." in reply["answer"] and "XOM" not in reply["answer"].split("Unclear")[0]


@pytest.mark.parametrize("verdicts", [["unclear", "unclear"], ["unclear", "not_searched"]])
def test_no_clear_yes_or_no_is_a_refusal(verdicts):
    reply, quotes = assemble.many([f("AAPL", verdicts[0]), f("F", verdicts[1])], TEXTS)
    assert reply["refused"] is True and reply["companies"] == [] and quotes == []


def test_nothing_searched_is_a_refusal():
    reply, _ = assemble.many([f("AAPL", "not_searched"), f("F", "not_searched")], TEXTS)
    assert reply["refused"] is True and reply["companies"] == []
    assert "Not searched: AAPL fiscal 2026, F fiscal 2026" in reply["answer"]


def test_more_than_12_companies_can_be_listed():
    tickers = [f"T{i:02d}" for i in range(15)]
    texts = {acc(t): f"Item 1A. {sentence(t)}" for t in tickers}
    reply, _ = assemble.many([f(t, "yes") for t in tickers], texts)
    assert reply["companies"] == tickers


def test_one_finding_per_company():
    with pytest.raises(ValueError):
        assemble.many([f("AAPL", "yes"), nodes.Finding("ACC-2", "AAPL", 2025, verdict="no")], TEXTS)


def test_the_reply_scores_with_the_existing_scoring_script():
    spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
    sa = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sa)
    aliases = {"AAPL": ["Apple"], "F": ["Ford"], "PFE": ["Pfizer"]}
    q = {"qid": "D-x", "qtype": "D", "answer_kind": "set", "answer": ["AAPL", "PFE"], "tickers": [],
         "fiscal_years": []}
    reply, quotes = assemble.many([f("AAPL", "yes"), f("F", "no"), f("PFE", "yes")], TEXTS)
    assert sa.correct(q, reply, aliases)
    assert sa.set_metrics(q, reply, aliases) == {"recall": 1.0, "wrong": 0}
    ranks = {acc("AAPL"): ("AAPL", "newer"), acc("F"): ("F", "newer"), acc("PFE"): ("PFE", "newer")}
    assert sa.quote_support(q, {"reply": reply, "quotes": quotes}, ranks, aliases) == "supported"
