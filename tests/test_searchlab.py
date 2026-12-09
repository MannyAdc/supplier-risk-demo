"""The core of the M8 search tuning (specs/007-search-tuning/plan.md, step 2): pure functions on lists and
texts, no database and no model call."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import searchlab as lab  # noqa: E402

DOCS = {"a": "Net sales of bicycles grew because of new stores.",
        "b": "The lawsuit about bicycles was settled in June.",
        "c": "Our stores sell shoes, shirts and hats.",
        "d": "Net sales grew. Net sales grew. Net sales of hats and bicycles grew."}


def test_words_are_lower_case_without_common_words_and_plurals():
    assert lab.words("The Companies' net sales, and U.S. risks") == ["company", "net", "sale", "risk"]


def test_bm25_puts_the_document_that_fits_best_first():
    ranked = lab.bm25(DOCS, "bicycle lawsuit")
    assert ranked[0] == "b" and "c" not in ranked           # c holds neither word
    assert lab.bm25(DOCS, "unknownword") == []


def test_bm25_does_not_reward_a_long_document_for_repeating_a_word():
    short = {"one": "dividend paid", "two": "dividend " + "other words about the business " * 60 + "dividend dividend"}
    assert lab.bm25(short, "dividend")[0] == "one"


def test_merging_weighs_the_two_lists():
    assert lab.merge([["x", "y"], ["y", "z"]])[0] == "y"                      # in both lists
    assert lab.merge([["x"], ["z"]], weights=(1.0, 3.0)) == ["z", "x"]
    assert lab.merge([["b"], ["a"]]) == ["a", "b"]                            # a tie is settled by the ID


def test_nearest_ranks_by_the_dot_product_and_breaks_ties_by_id():
    vecs = {"q": [1.0, 0.0], "b": [1.0, 0.0], "a": [1.0, 0.0], "c": [0.0, 1.0]}
    assert lab.nearest([1.0, 0.0], {k: v for k, v in vecs.items() if k != "q"}) == ["a", "b", "c"]


def test_fill_never_sends_more_text_than_the_limit():
    texts = {"a": "x" * 60, "b": "x" * 50, "c": "x" * 20}
    assert lab.fill(["a", "b", "c"], texts, 100) == ["a", "c"]               # b does not fit, c still does
    assert lab.fill(["a", "b", "c"], texts, 60) == ["a"]
    assert lab.fill(["a"], texts, 10) == []


NEW_Q = {"qid": "M8-T-01", "needs": [[{"accession": "N", "phrase": "Net sales of bicycles grew because of new stores."},
                                      {"accession": "O", "phrase": "Bicycle sales rose 8% in the year before."}],
                                     [{"accession": "N", "phrase": "The lawsuit about bicycles was settled in June."}]]}


def test_a_question_is_found_only_when_every_fact_is_found():
    n1 = {"accession": "N", "item": "7", "text": DOCS["a"]}
    n2 = {"accession": "N", "item": "3", "text": DOCS["b"]}
    old = {"accession": "O", "item": "7", "text": "Bicycle sales rose 8% in the year before."}
    assert lab.found(NEW_Q, [n1, n2]) and lab.found(NEW_Q, [old, n2])       # any place of a fact counts
    assert not lab.found(NEW_Q, [n1]) and not lab.found(NEW_Q, [])
    assert not lab.found(NEW_Q, [{**n1, "accession": "X"}, n2])              # the right words in another filing


def test_an_old_question_uses_its_old_evidence():
    q = {"qid": "A", "qtype": "A", "evidence": [{"accession": "N", "ticker": "T", "phrase": "settled in June"}]}
    assert lab.found(q, [{"accession": "N", "item": "3", "text": DOCS["b"]}])
    assert not lab.found(q, [{"accession": "N", "item": "3", "text": DOCS["a"]}])
    assert lab.found({"qid": "R", "qtype": "R", "evidence": []}, []) is None   # nothing to find: left out


ROW = "Net revenue | $ | 34,639 | $ | 25,785"


@pytest.mark.parametrize("text, year_there", [("2025 | 2024\n" + ROW, True), (ROW, False), ("Fiscal 2025\n" + ROW, True)])
def test_a_table_figure_counts_only_with_its_year(text, year_there):
    """The design check of 3 Dec 2026: a number without its year is no answer."""
    chunk = {"accession": "N", "item": "7", "fiscal_year": 2025, "text": text}
    old = {"qid": "B", "qtype": "B", "evidence": [{"accession": "N", "ticker": "T", "phrase": "34,639"}]}
    new = {"qid": "M8-T-9", "needs": [[{"accession": "N", "phrase": ROW}]]}
    assert lab.found(old, [chunk]) is year_there
    assert lab.found(new, [chunk]) is year_there


def test_a_sentence_needs_no_year_of_its_own():
    chunk = {"accession": "N", "item": "7", "fiscal_year": 2025, "text": DOCS["b"]}
    assert lab.found({"qid": "A", "qtype": "A", "evidence": [{"accession": "N", "ticker": "T", "phrase": "settled in June"}]}, [chunk])


def test_compare_counts_wins_losses_and_the_chance():
    old = {"a": True, "b": False, "c": False, "d": None}
    new = {"a": True, "b": True, "c": True, "d": True}
    r = lab.compare(old, new)
    assert (r["old"], r["new"], r["n"], r["wins"], r["losses"]) == (1, 3, 3, 2, 0)
    assert r["p"] == pytest.approx(0.5)


@pytest.mark.parametrize("wins,losses,keep", [(4, 1, "new"), (3, 0, "new"), (3, 1, "old"), (2, 0, "old")])
def test_a_tuning_setting_replaces_the_old_one_only_with_3_more_wins(wins, losses, keep):
    old = {**{f"w{i}": False for i in range(wins)}, **{f"l{i}": True for i in range(losses)}}
    new = {k: not v for k, v in old.items()}
    assert lab.choose(lab.compare(old, new)) == keep
