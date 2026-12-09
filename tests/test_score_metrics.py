"""New scoring metrics for M2 (task T005, research R10; spec SC-002 and SC-004).

Revised after the review of PR #10: type D needs a quote from the company's newer filing,
filings are ranked from the committed data/filing_list.json, refused or malformed replies
are skipped, and answers that name nothing are counted, not hidden.
"""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
sa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sa)

ALIASES = {"AAA": ["Alpha"], "BBB": ["Beta"], "CCC": ["Gamma"]}
# accession -> (ticker, "newer" or "older")
ACC = {"a1": ("AAA", "newer"), "a0": ("AAA", "older"), "b1": ("BBB", "newer"), "c1": ("CCC", "newer")}


def q_set(key):
    return {"qid": "D-x", "qtype": "D", "answer_kind": "set", "answer": key}


def quote(acc, status="exact"):
    return {"chunk_id": f"{acc}:00001", "quote": "q", "status": status, "in_cited_chunk": True}


def test_filing_ranks_come_from_the_committed_filing_list():
    ranks = sa.filing_ranks(ROOT / "data" / "filing_list.json")
    listed = json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))
    assert len(ranks) == len(listed) == 40
    for t in {f["ticker"] for f in listed}:
        mine = sorted((f["report_date"], f["accession"]) for f in listed if f["ticker"] == t)
        assert ranks[mine[0][1]] == (t, "older") and ranks[mine[1][1]] == (t, "newer")


def test_set_metrics_recall_and_wrong_companies():
    m = sa.set_metrics(q_set(["AAA", "BBB"]), {"companies": ["AAA", "CCC"]}, ALIASES)
    assert m == {"recall": 0.5, "wrong": 1}
    assert sa.set_metrics({"answer_kind": "number", "answer": 1}, {"value": 1}, ALIASES) is None


def test_type_d_needs_a_passing_quote_from_the_companys_newer_filing():
    q = q_set(["AAA", "BBB"])
    ok = {"reply": {"companies": ["AAA", "BBB"]}, "quotes": [quote("a1"), quote("b1")]}
    assert sa.quote_support(q, ok, ACC, ALIASES) == "supported"
    older_only = {"reply": {"companies": ["AAA"]}, "quotes": [quote("a0")]}
    assert sa.quote_support(q, older_only, ACC, ALIASES) == "unsupported"
    missing = {"reply": {"companies": ["AAA", "BBB"]}, "quotes": [quote("a1")]}
    assert sa.quote_support(q, missing, ACC, ALIASES) == "unsupported"
    failed = {"reply": {"companies": ["AAA"]}, "quotes": [quote("a1", status="not_found")]}
    assert sa.quote_support(q, failed, ACC, ALIASES) == "unsupported"
    nothing = {"reply": {"companies": []}, "quotes": []}
    assert sa.quote_support(q, nothing, ACC, ALIASES) == "named nothing"


def test_two_year_answers_need_a_quote_from_each_named_filing():
    q = {"qid": "R-mention-AAA-x", "qtype": "R", "answer_kind": "choice", "tickers": ["AAA"],
         "fiscal_years": [2024, 2025], "answer": "both",
         "options": ["both", "only fiscal 2025", "only fiscal 2024", "neither"]}
    both = {"reply": {"answer": "both"}, "quotes": [quote("a0"), quote("a1")]}
    assert sa.quote_support(q, both, ACC, ALIASES) == "supported"
    one_quote = {"reply": {"answer": "both"}, "quotes": [quote("a1")]}
    assert sa.quote_support(q, one_quote, ACC, ALIASES) == "unsupported"
    older = {"reply": {"answer": "only fiscal 2024"}, "quotes": [quote("a0")]}
    assert sa.quote_support(q, older, ACC, ALIASES) == "supported"
    neither = {"reply": {"answer": "neither"}, "quotes": []}
    assert sa.quote_support(q, neither, ACC, ALIASES) == "named nothing"
    unclear = {"reply": {"answer": "maybe"}, "quotes": []}
    assert sa.quote_support(q, unclear, ACC, ALIASES) == "named nothing"


def test_refused_or_malformed_replies_are_skipped_and_other_types_do_not_apply():
    q = q_set(["AAA"])
    assert sa.quote_support(q, {"reply": {"refused": True, "companies": ["AAA"]}, "quotes": []},
                            ACC, ALIASES) == "skipped"
    assert sa.quote_support(q, {"reply": {"format_error": True}, "quotes": []}, ACC, ALIASES) == "skipped"
    a = {"qid": "A-x", "qtype": "A", "answer_kind": "number", "answer": 5}
    assert sa.quote_support(a, {"reply": {"value": 5}, "quotes": []}, ACC, ALIASES) is None


def test_failed_records_and_records_without_an_answer_are_left_out():
    ok = {"qid": "A-1", "reply": {"answer": "x"}, "quotes": []}
    failed = {"qid": "A-2", "reply": {}, "quotes": [], "failed": True}
    no_answer = {"qid": "D-1", "reply": {}, "quotes": [], "failed": False}   # Level 3 before T012 and T014
    kept, left_out = sa.scorable([ok, failed, no_answer])
    assert kept == [ok] and left_out == [failed, no_answer]


def test_unknown_accessions_are_counted():
    q = q_set(["AAA"])
    rec = {"reply": {"companies": ["AAA"]}, "quotes": [quote("zz"), quote("a1")]}
    assert sa.unknown_accessions(rec, ACC) == ["zz"]


# A stricter count next to quote_support (owner's approval, 27 Nov 2026, after an outside review):
# a quote from the right filing is not enough, it must also contain the term the question asks
# about. The term rule is the one that made the answer key: the evidence pattern with its own
# case flag for type D, and mention_pattern, case-insensitive, for two-year questions.

def said(acc, text, status="exact"):
    return {"chunk_id": f"{acc}:00001", "quote": text, "status": status, "in_cited_chunk": True}


def q_set_term(key, pattern="Lithium", nocase=False):
    q = q_set(key)
    q["evidence"] = [{"accession": "x", "ticker": t, "phrase": "p", "pattern": pattern, "nocase": nocase}
                     for t in key]
    return q


def q_two_years(answer="both", pattern="Mellanox"):
    return {"qid": "R-mention-AAA-x", "qtype": "R", "answer_kind": "choice", "tickers": ["AAA"],
            "fiscal_years": [2024, 2025], "answer": answer, "mention_pattern": pattern,
            "options": ["both", "only fiscal 2025", "only fiscal 2024", "neither"]}


def test_type_d_needs_the_term_inside_the_quote_from_each_named_company():
    q = q_set_term(["AAA", "BBB"])
    ok = {"reply": {"companies": ["AAA", "BBB"]},
          "quotes": [said("a1", "Lithium prices rose."), said("b1", "We buy Lithium.")]}
    assert sa.quote_has_term(q, ok, ACC, ALIASES) == "term quoted"
    one_without = {"reply": {"companies": ["AAA", "BBB"]},
                   "quotes": [said("a1", "Lithium prices rose."), said("b1", "Battery costs rose.")]}
    assert sa.quote_support(q, one_without, ACC, ALIASES) == "supported"   # the old count passes it
    assert sa.quote_has_term(q, one_without, ACC, ALIASES) == "term missing"
    # A second quote from the same filing that has the term is enough.
    two_quotes = {"reply": {"companies": ["AAA"]},
                  "quotes": [said("a1", "Battery costs rose."), said("a1", "Lithium supply is tight.")]}
    assert sa.quote_has_term(q, two_quotes, ACC, ALIASES) == "term quoted"


def test_the_term_must_be_in_a_passing_quote_from_the_right_filing():
    q = q_set_term(["AAA"])
    failed = {"reply": {"companies": ["AAA"]}, "quotes": [said("a1", "Lithium", status="not_found")]}
    assert sa.quote_has_term(q, failed, ACC, ALIASES) == "term missing"
    older = {"reply": {"companies": ["AAA"]}, "quotes": [said("a0", "Lithium")]}
    assert sa.quote_has_term(q, older, ACC, ALIASES) == "term missing"   # type D asks about the newer 10-K
    other_company = {"reply": {"companies": ["AAA"]}, "quotes": [said("b1", "Lithium")]}
    assert sa.quote_has_term(q, other_company, ACC, ALIASES) == "term missing"


def test_the_case_rule_follows_the_answer_key():
    exact_case = q_set_term(["AAA"], pattern=r"\bDMA\b", nocase=False)
    lower = {"reply": {"companies": ["AAA"]}, "quotes": [said("a1", "the dma rules")]}
    assert sa.quote_has_term(exact_case, lower, ACC, ALIASES) == "term missing"
    any_case = q_set_term(["AAA"], pattern=r"\blithium\b", nocase=True)
    assert sa.quote_has_term(any_case, {"reply": {"companies": ["AAA"]},
                                        "quotes": [said("a1", "Lithium")]}, ACC, ALIASES) == "term quoted"
    # Two-year questions: mention_pattern is matched case-insensitively, as when the key was made.
    q = q_two_years(pattern="mellanox")
    rec = {"reply": {"answer": "both"}, "quotes": [said("a0", "Mellanox deal"), said("a1", "MELLANOX")]}
    assert sa.quote_has_term(q, rec, ACC, ALIASES) == "term quoted"


def test_a_term_split_by_typography_still_counts():
    # PR #76 review: a "normalized" quote can hold a non-breaking space, a line break or a special
    # hyphen where the filing has a plain one. The term is also looked for in the cleaned text
    # (procrisk.htmltext.normalize, the clean-up the quote check uses).
    q = q_set_term(["AAA"], pattern="Pillar Two")
    nbsp = {"reply": {"companies": ["AAA"]}, "quotes": [said("a1", "the Pillar Two rules", "normalized")]}
    assert sa.quote_has_term(q, nbsp, ACC, ALIASES) == "term quoted"
    split = {"reply": {"companies": ["AAA"]}, "quotes": [said("a1", "the Pillar\nTwo rules", "normalized")]}
    assert sa.quote_has_term(q, split, ACC, ALIASES) == "term quoted"
    hyphen = q_set_term(["AAA"], pattern=r"\bGLP-1\b")
    rec = {"reply": {"companies": ["AAA"]}, "quotes": [said("a1", "GLP‑1 drugs", "normalized")]}
    assert sa.quote_has_term(hyphen, rec, ACC, ALIASES) == "term quoted"


def test_two_year_answers_need_the_term_in_a_quote_from_each_named_filing():
    q = q_two_years()
    one_without = {"reply": {"answer": "both"},
                   "quotes": [said("a0", "China regulators are investigating."),
                              said("a1", "commitments at the close of our Mellanox acquisition")]}
    assert sa.quote_support(q, one_without, ACC, ALIASES) == "supported"
    assert sa.quote_has_term(q, one_without, ACC, ALIASES) == "term missing"
    newer = {"reply": {"answer": "only fiscal 2025"}, "quotes": [said("a1", "Mellanox")]}
    assert sa.quote_has_term(q, newer, ACC, ALIASES) == "term quoted"


def test_the_stricter_count_keeps_the_other_outcomes():
    q = q_set_term(["AAA"])
    assert sa.quote_has_term(q, {"reply": {"companies": []}, "quotes": []}, ACC, ALIASES) == "named nothing"
    assert sa.quote_has_term(q, {"reply": {"refused": True}, "quotes": []}, ACC, ALIASES) == "skipped"
    a = {"qid": "A-x", "qtype": "A", "answer_kind": "number", "answer": 5}
    assert sa.quote_has_term(a, {"reply": {"value": 5}, "quotes": []}, ACC, ALIASES) is None
    no_rule = q_set(["AAA"])   # no evidence pattern: refuse to guess a term
    try:
        sa.quote_has_term(no_rule, {"reply": {"companies": ["AAA"]}, "quotes": [said("a1", "x")]},
                          ACC, ALIASES)
    except ValueError:
        pass
    else:
        raise AssertionError("a question without a term rule must raise")


def test_the_logged_nvidia_answer_passes_the_old_count_but_not_the_new_one():
    # The case the outside review found (27 Nov 2026): Level 3 answered "both" correctly, but its
    # quote from the fiscal 2025 filing does not contain "Mellanox". The test set is unsealed (D33).
    keys = sa.load_keys(test_set=True)
    log = ROOT / "eval" / "runs" / "20261125_2316_level3_deepseek.v3.2_test.jsonl"
    rec = next(json.loads(line) for line in log.open(encoding="utf-8")
               if json.loads(line)["qid"] == "T-R-mention-NVDA")
    q, ranks, aliases = keys["T-R-mention-NVDA"], sa.filing_ranks(), sa._aliases()
    assert sa.correct(q, rec["reply"], aliases)
    assert sa.quote_support(q, rec, ranks, aliases) == "supported"
    assert sa.quote_has_term(q, rec, ranks, aliases) == "term missing"
