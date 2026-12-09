import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk import questions as q  # noqa: E402


def filing(ticker, year, text, acc=None):
    return {"ticker": ticker, "company": f"{ticker} Inc.", "fiscal_year": year,
            "report_date": f"{year}-12-31", "accession": acc or f"000-{ticker}-{year}", "text": text}


def fact(ticker, year, value, acc, concept="NetIncomeLoss", start=None):
    return {"ticker": ticker, "concept": concept, "unit": "USD", "value": value,
            "period_start": start or date(year, 1, 1), "period_end": date(year, 12, 31), "accession": acc}


def test_employee_and_auditor_patterns():
    t = "As of December 31, 2025, we had approximately 31,000 employees in our global workforce."
    assert q.employees(t) == (31000, "had approximately 31,000 employees")
    assert q.employees("comprised of 85,1001 people") is None   # footnote digit glued on
    assert q.auditor("text /s/ ERNST & YOUNG LLP more")[0] == "Ernst & Young LLP"


def test_millions_phrase_needs_whole_number_and_a_comma():
    assert q.millions_phrase(132_175_000_000, "Net income | $ | 132,175 | $ | 112,010") == ("132,175", 1e6)
    assert q.millions_phrase(132_175_000_000, "Net income 1,132,175") is None
    assert q.millions_phrase(267_000_000, "Net loss (267) and 267 elsewhere") is None


def test_annual_fact_ignores_quarters_and_other_years_in_same_filing():
    facts = [fact("T", 2025, 10e9, "acc1", start=date(2025, 10, 1)),   # a quarter
             fact("T", 2024, 8e9, "acc1"),                             # prior year, same filing
             fact("T", 2025, 12e9, "acc1")]
    assert q.annual_fact(facts, "acc1", "2025-12-31", q.NET_INCOME) == ("NetIncomeLoss", 12e9)


def test_types_b_and_c_build_evidence_from_both_filings():
    new = filing("T", 2025, "Net income | 12,000 | 8,000\nwe had approximately 1,200 employees", "acc1")
    old = filing("T", 2024, "Net income | 8,000 | 7,000\nwe had approximately 1,000 employees", "acc0")
    facts = {"T": [fact("T", 2025, 12e9, "acc1"), fact("T", 2024, 8e9, "acc0")]}
    b = q.type_b([new, old], facts)
    assert [x.qid for x in b] == ["B-ni-T"] and b[0].evidence[0]["phrase"] == "12,000"
    c = {x.qid: x for x in q.type_c([new, old], facts)}
    assert c["C-ni-T"].answer["change"] == 4e9
    assert c["C-emp-T"].answer == {"from": 1000, "to": 1200, "change": 200}
    assert {e["accession"] for e in c["C-emp-T"].evidence} == {"acc0", "acc1"}
    assert all(x.needs_review for x in b + list(c.values()))


def test_type_d_uses_newest_filing_and_hit_limits():
    fs = [filing("A", 2025, "We buy wafers from TSMC."), filing("A", 2024, "old"),
          filing("B", 2025, "Taiwan Semiconductor Manufacturing Company supplies us."),
          filing("C", 2025, "No mention."), filing("C", 2024, "TSMC in an old filing only")]
    d = {x.qid: x for x in q.type_d(fs)}
    assert d["D-tsmc"].answer == ["A", "B"]
    assert "D-glp1" not in d     # fewer than two companies


def test_type_d_evidence_credits_any_mention_and_question_names_the_term():
    fs = [filing("A", 2025, "First: TSMC makes our chips.\n" + "x " * 500 + "\nLater: TSMC capacity."),
          filing("B", 2025, "We use TSMC.")]
    d = {x.qid: x for x in q.type_d(fs)}["D-tsmc"]
    assert "TSMC" in d.question
    e = d.evidence[0]
    assert q.chunk_matches("Later: TSMC capacity.", e)          # not the first mention
    assert not q.chunk_matches("Later: capacity.", e)


def test_chunk_hit_respects_number_boundaries():
    assert not q.chunk_has_evidence("Net income 14,335", "4,335")
    assert q.chunk_has_evidence("Net income 4,335 and more", "4,335")


def test_names_used_in_question_text_and_revenue_skips():
    new = filing("CVX", 2025, "Revenues | 189,031", "acc1")
    facts = {"CVX": [fact("CVX", 2025, 189_031e6, "acc1", concept="Revenues")]}
    assert q.type_b([new], facts, {"CVX": "Chevron"}) == []       # documented skip
    a = q.type_a([filing("T", 2025, "we had approximately 1,200 employees")], {"T": "Tee"})
    assert a[0].question.startswith("How many employees did Tee report")


def test_net_income_questions_say_attributable():
    new = filing("T", 2025, "Net income | 12,000 | 8,000", "acc1")
    old = filing("T", 2024, "Net income | 8,000 | 7,000", "acc0")
    facts = {"T": [fact("T", 2025, 12e9, "acc1"), fact("T", 2024, 8e9, "acc0")]}
    b = q.type_b([new, old], facts, {"T": "Tee"})[0]
    assert b.question == "What was the net income attributable to Tee for fiscal year 2025, in US dollars?"
    c = {x.qid: x for x in q.type_c([new, old], facts, {"T": "Tee"})}["C-ni-T"]
    assert "net income attributable to Tee change" in c.question


def test_apply_review_adds_alternatives_with_evidence():
    f = filing("T", 2025, "we had approximately 1,200 employees\nEmployees | 1,300 | 1,250", "acc1")
    a = q.type_a([f])
    review = {"A-emp-T": {"alternatives": [1300], "reason": "two figures",
                          "evidence": [{"accession": "acc1", "phrase": "Employees | 1,300"}]}}
    q.apply_review(a, review, [f])
    assert a[0].alternatives == [1300] and "Review: two figures" in a[0].note
    assert len(a[0].evidence) == 1          # retrieval evidence unchanged
    assert a[0].alternative_evidence[0]["phrase"] == "Employees | 1,300"
    import pytest
    with pytest.raises(ValueError):
        q.apply_review(a, {"A-emp-X": {"reason": "gone"}}, [f])
    bad_entries = [
        {"alternatives": [9], "reason": "r", "evidence": [{"accession": "acc1", "phrase": "9,999"}]},  # not in text
        {"alternatives": [9], "reason": "r", "evidence": [{"accession": "nope", "phrase": "x"}]},     # unknown filing
        {"alternatives": [9], "evidence": [{"accession": "acc1", "phrase": "Employees"}]},           # no reason
        {"alternatives": [9], "reason": "r"},                                                        # no evidence
    ]
    for entry in bad_entries:
        with pytest.raises(ValueError):
            q.apply_review(a, {"A-emp-T": entry}, [f])


def test_choice_key_recomputed_from_item_text():
    new = filing("T", 2025, "Intro\nRisk: Intel 14A may slip.\nOther item", "acc1")
    old = filing("T", 2024, "Intro\nRisk: nothing new.\nIntel 14A only outside Item 1A", "acc0")
    chunks = [{"accession": "acc1", "item": "1A", "char_start": 6, "char_end": 27},
              {"accession": "acc0", "item": "1A", "char_start": 6, "char_end": 24}]
    texts = q.item_texts([new, old], chunks)
    assert "Intel 14A" in texts[("T", 2025)]
    assert "Intel 14A" not in texts[("T", 2024)]      # only outside Item 1A in the old filing
    x = q.Question("R-mention-T", "R", "?", ["T"], [2024, 2025], "only fiscal 2025", "choice",
                   [{"accession": "acc1", "ticker": "T", "phrase": "Intel 14A", "pattern": "Intel 14A",
                     "nocase": True, "item": "1A"}],
                   options=["both", "only fiscal 2025", "only fiscal 2024", "neither"], mention_pattern="intel 14a")
    assert q.choice_key(x, texts) == "only fiscal 2025"       # case-insensitive
    assert q.check_choices([x], texts) == []
    x.answer = "both"
    assert q.check_choices([x], texts) == [("R-mention-T", "both", "only fiscal 2025")]
    x.mention_pattern = "GLP-1"
    assert q.choice_key(x, texts) == "neither"


def test_type_p_ratios_from_xbrl_with_printed_evidence():
    text = "Total current assets | 12,000\nInventories | 2,000\nTotal current liabilities | 8,000\n" \
           "Operating income | 1,500\nTotal revenue | 10,000"
    f = filing("T", 2025, text, "acc1")
    inst = lambda c, v: {"ticker": "T", "concept": c, "unit": "USD", "value": v, "period_start": None,
                         "period_end": date(2025, 12, 31), "accession": "acc1"}
    facts = {"T": [inst("AssetsCurrent", 12e9), inst("InventoryNet", 2e9), inst("LiabilitiesCurrent", 8e9),
                   fact("T", 2025, 1.5e9, "acc1", concept="OperatingIncomeLoss"),
                   fact("T", 2025, 10e9, "acc1", concept="Revenues")]}
    p = {x.qid: x for x in q.type_p([f], facts, {"T": "Tee"})}
    assert p["P-acid-T"].answer == 1.25 and p["P-acid-T"].tolerance_abs == 0.006
    assert [e["phrase"] for e in p["P-acid-T"].evidence] == ["12,000", "2,000", "8,000"]
    assert p["P-margin-T"].answer == 15.0 and "percentage" in p["P-margin-T"].question
    facts["T"] = facts["T"][1:]                       # no current assets: no acid question
    assert [x.qid for x in q.type_p([f], facts)] == ["P-margin-T"]
    import pytest
    facts["T"] += [inst("InventoryNet", 3e9)]         # two different values for one date
    with pytest.raises(ValueError):
        q.instant_fact(facts["T"], "acc1", "2025-12-31", "InventoryNet")


def test_check_evidence_and_chunk_hit():
    f = filing("T", 2025, "Revenue | $ | 1,234")
    good = q.Question("x", "B", "?", ["T"], [2025], 1, "number", [q.evidence(f, "1,234")])
    assert q.check_evidence([good], [f]) == []
    good.evidence[0]["phrase"] = "9,999"
    assert q.check_evidence([good], [f]) == [("x", f["accession"])]
    assert q.chunk_has_evidence("Revenue | $ | 1,234 | more", "Revenue $1,234")
