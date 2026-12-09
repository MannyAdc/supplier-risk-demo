import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk import evaluate, retrieve  # noqa: E402

ALIASES = {"AAPL": ["Apple"], "F": ["Ford", "Ford Motor"], "PG": ["Procter & Gamble", "P&G"]}


def test_retrieval_score_needs_same_filing_and_phrase():
    q = {"evidence": [{"accession": "a1", "phrase": "131,000"}, {"accession": "a0", "phrase": "120,000"}]}
    got = [{"accession": "a1", "text": "Net income | $ | 131,000"},
           {"accession": "a9", "text": "120,000 in another filing"}]
    assert evaluate.evidence_found(q, got) == [True, False]
    assert evaluate.retrieval_score(q, got) == 0.5


def test_item_restricted_evidence_and_no_evidence():
    e = {"accession": "a1", "phrase": "x", "pattern": "Intel 14A", "nocase": True, "item": "1A"}
    q = {"evidence": [e]}
    in_mdna = [{"accession": "a1", "item": "7", "text": "Intel 14A capex"}]
    in_1a = [{"accession": "a1", "item": "1A", "text": "Risk: Intel 14A"}]
    assert evaluate.retrieval_score(q, in_mdna) == 0.0      # right filing, wrong Item
    assert evaluate.retrieval_score(q, in_1a) == 1.0
    assert evaluate.retrieval_score({"evidence": []}, in_1a) is None


def test_summarize_by_type():
    rows = [{"qtype": "A", "score": 1.0}, {"qtype": "A", "score": 0.0}, {"qtype": "D", "score": 0.5},
            {"qtype": "R", "score": 1.0}, {"qtype": "R", "score": None}]
    s = evaluate.summarize(rows)
    assert s["A"] == {"mean": 0.5, "full": 0.5, "n": 2}
    assert s["ABCD"]["n"] == 3 and s["all"]["n"] == 4      # None skipped, R kept out of ABCD
    assert s["R"]["n"] == 1


def test_parse_and_compare_numbers():
    assert abs(evaluate.parse_number("$132.2 billion") - 132.2e9) < 1
    assert evaluate.parse_number("(267)") == -267
    assert evaluate.parse_number("1,234,000") == 1234000
    assert evaluate.number_correct("132,175 million", 132_175_000_000)
    assert not evaluate.number_correct("$140 billion", 132_175_000_000)
    assert not evaluate.number_correct("unknown", 1.0)


def test_set_scores():
    assert evaluate.set_scores(["A", "B", "X"], ["A", "B", "C", "D"]) == {"precision": 2 / 3, "recall": 0.5}
    assert evaluate.set_scores([], ["A"]) == {"precision": 0.0, "recall": 0.0}


def test_extract_filters_company_and_year():
    f = retrieve.extract_filters("What was Apple's net income for fiscal year 2026?", ALIASES)
    assert f.tickers == ["AAPL"] and f.fiscal_years == [2026]
    f = retrieve.extract_filters("How did P&G's employees change between fiscal 2025 and fiscal 2026?", ALIASES)
    assert f.tickers == ["PG"] and f.fiscal_years == [2025, 2026]
    assert retrieve.extract_filters("Which companies mention the Red Sea?", ALIASES).empty()
    assert retrieve.extract_filters("Affordable products", ALIASES).tickers == []   # 'Ford' inside a word


def test_keyword_query_drops_names_years_and_question_words():
    q = retrieve._keyword_query("What was Apple's total revenue for fiscal year 2026, in US dollars?", ALIASES)
    assert q == "total or revenue"


def test_keyword_query_keeps_words_that_can_be_the_topic():
    # D119: the 11 words, most of them from the wording of Claude's draft questions, are no longer left out.
    assert retrieve._keyword_query("Which companies mention new tariffs?", ALIASES) == "mention or new or tariffs"
    assert retrieve._keyword_query("Did revenue decrease between fiscal 2023 and fiscal 2024?", ALIASES) == \
        "revenue or decrease or between"


def test_the_list_keeps_the_words_every_10k_uses():
    words = set(retrieve._STOP.pattern[3:-3].split("|"))
    assert len(words) == 40
    assert {"report", "reported", "10-k", "fiscal", "year", "company", "companies", "dollars"} <= words
    assert {"inc", "corp", "co", "com", "ltd", "plc", "holdings"} <= words
    assert not words & {"according", "corpus", "recent", "mention", "change", "between", "give", "negative",
                        "number", "decrease", "new"}


def test_rrf_rewards_agreement():
    a = [{"chunk_id": "x"}, {"chunk_id": "y"}]
    b = [{"chunk_id": "y"}, {"chunk_id": "z"}]
    assert [r["chunk_id"] for r in retrieve.rrf([a, b], 3)] == ["y", "x", "z"]
