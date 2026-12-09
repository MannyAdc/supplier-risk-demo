"""The five financial standing ratios (M4 task 2, research R1, D49).

The formulas follow the GOV.UK guidance note, Appendix I (read again 29 Nov 2026), where the
XBRL facts allow. These tests use small fake fact rows in the shape of the xbrl_facts table,
so they need no database. The "real-shaped" tests copy the debt and cash lines of real 10-Ks
(millions, from data/raw/xbrl, PR #90 review), so the net debt rules are checked on the cases
that broke the first version.
"""
import re
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk import standing  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ACC = "0000000000-25-000001"
END = "2025-09-27"


def fact(concept, value, instant=False, accession=ACC, end=END, unit="USD"):
    e = date.fromisoformat(end)
    return {"concept": concept, "value": value, "unit": unit, "accession": accession,
            "period_end": e, "period_start": None if instant else date(e.year - 1, e.month, min(e.day + 1, 28))}


def bs(**values):
    """Balance-sheet facts."""
    return [fact(k, v, instant=True) for k, v in values.items()]


def flows(**values):
    """Full-year facts."""
    return [fact(k, v) for k, v in values.items()]


def typical():
    """A company with every input, round numbers so the expected values are easy to check."""
    return bs(AssetsCurrent=150, InventoryNet=30, LiabilitiesCurrent=100,
              LongTermDebtNoncurrent=100, LongTermDebtCurrent=20, ShortTermBorrowings=5,
              OperatingLeaseLiability=15, FinanceLeaseLiability=5,
              CashAndCashEquivalentsAtCarryingValue=20, ShortTermInvestments=5) + \
        flows(OperatingIncomeLoss=50, Revenues=400, DepreciationDepletionAndAmortization=10, InterestPaid=4,
              NetCashProvidedByUsedInOperatingActivities=60, PaymentsToAcquirePropertyPlantAndEquipment=24)


TYPICAL_NET_DEBT = 100 + 20 + 5 + 15 + 5 - (20 + 5)


def without(facts, *concepts):
    return [f for f in facts if f["concept"] not in concepts]


def by_name(results):
    return {r.ratio: r for r in results}


def compute(facts, bank=False):
    return by_name(standing.compute(facts, ACC, END, bank=bank))


def nd(facts, **checked):
    return standing.net_debt(facts, ACC, END, **checked)


def test_the_five_ratios_and_their_formulas_match_research_and_the_mockup():
    assert standing.RATIOS == ("acid", "operating_margin", "net_debt_to_ebitda", "interest_cover", "fcf_to_net_debt")
    research = (ROOT / "specs" / "003-company-risk-profiles" / "research.md").read_text(encoding="utf-8")
    page = (ROOT / "specs" / "003-company-risk-profiles" / "mockup" / "index.html").read_text(encoding="utf-8")
    assert [standing.FORMULAS[r] for r in standing.RATIOS] == re.findall(r'formula: "([^"]+)"', page)
    for text in standing.FORMULAS.values():
        assert text in research


def test_a_company_with_every_input_gets_five_values():
    r = compute(typical())
    assert all(x.status == "ok" for x in r.values()), {k: (v.status, v.reason) for k, v in r.items()}
    assert all(x.note is None for x in r.values())
    assert r["acid"].value == pytest.approx((150 - 30) / 100)
    assert r["operating_margin"].value == pytest.approx(50 / 400)
    assert r["net_debt_to_ebitda"].value == pytest.approx(TYPICAL_NET_DEBT / (50 + 10))
    assert r["interest_cover"].value == pytest.approx(50 / 4)
    assert r["fcf_to_net_debt"].value == pytest.approx((60 - 24) / TYPICAL_NET_DEBT)


def test_every_result_records_exactly_its_inputs_and_formula():
    r = compute(typical())
    assert r["acid"].formula == standing.FORMULAS["acid"]
    assert {i["concept"] for i in r["acid"].inputs} == {"AssetsCurrent", "InventoryNet", "LiabilitiesCurrent"}
    one = next(i for i in r["acid"].inputs if i["concept"] == "AssetsCurrent")
    assert one["value"] == 150 and one["period_end"] == END and one["accession"] == ACC and one["unit"] == "USD"
    # PR #90 review, finding 7: interest cover records no debt input.
    assert {i["concept"] for i in r["interest_cover"].inputs} == {"OperatingIncomeLoss", "InterestPaid"}


def test_a_bank_gets_not_applicable_and_the_caller_must_say():
    for x in compute(typical(), bank=True).values():
        assert x.status == "not_applicable" and x.value is None and x.reason == "does not apply to banks"
    with pytest.raises(TypeError):
        standing.compute(typical(), ACC, END)     # finding 8: no silent default


def test_facts_from_another_filing_or_period_are_not_used():
    facts = without(typical(), "AssetsCurrent")
    facts.append(fact("AssetsCurrent", 999, instant=True, accession="0000000000-24-000009"))
    facts.append(fact("AssetsCurrent", 999, instant=True, end="2024-09-28"))
    assert compute(facts)["acid"].status == "not_reported"


def test_conflicting_values_for_one_balance_sheet_concept_raise():
    with pytest.raises(ValueError, match="conflicting"):
        compute(typical() + [fact("AssetsCurrent", 151, instant=True)])


# Missing inputs

def test_a_missing_required_input_is_not_reported_never_guessed():
    r = compute(without(typical(), "InterestPaid"))["interest_cover"]
    assert r.status == "not_reported" and r.value is None and "interest paid" in r.reason


def test_missing_operating_profit_stops_the_three_ratios_that_need_it():
    r = compute(without(typical(), "OperatingIncomeLoss"))
    for name in ("operating_margin", "net_debt_to_ebitda", "interest_cover"):
        assert r[name].status == "not_reported" and "operating profit" in r[name].reason
    assert r["acid"].status == "ok" and r["fcf_to_net_debt"].status == "ok"


# Sign rules

def test_current_liabilities_zero_is_not_meaningful():
    assert compute(without(typical(), "LiabilitiesCurrent") + bs(LiabilitiesCurrent=0))["acid"].status == "not_meaningful"


def test_revenue_zero_is_not_meaningful():
    m = compute(without(typical(), "Revenues") + flows(Revenues=0))["operating_margin"]
    assert m.status == "not_meaningful" and m.reason == "revenue zero or negative"


def test_an_operating_loss_shows_a_negative_margin_with_a_note():
    m = compute(without(typical(), "OperatingIncomeLoss") + flows(OperatingIncomeLoss=-8))["operating_margin"]
    assert m.status == "ok" and m.value == pytest.approx(-8 / 400)
    assert "the guidance counts an operating loss as zero" in m.note


def test_interest_cover_with_an_operating_loss_is_zero_as_the_guidance_says():
    c = compute(without(typical(), "OperatingIncomeLoss") + flows(OperatingIncomeLoss=-8))["interest_cover"]
    assert c.status == "ok" and c.value == 0.0 and "operating loss counted as zero" in c.note


def test_interest_cover_with_operating_profit_exactly_zero_says_so():
    c = compute(without(typical(), "OperatingIncomeLoss") + flows(OperatingIncomeLoss=0))["interest_cover"]
    assert c.value == 0.0 and c.note == "operating profit zero"     # finding 9


def test_no_interest_paid_is_not_meaningful():
    c = compute(without(typical(), "InterestPaid") + flows(InterestPaid=0))["interest_cover"]
    assert c.status == "not_meaningful" and c.reason == "no interest paid"


def test_net_cash_is_checked_before_a_negative_ebitda():
    facts = without(typical(), "CashAndCashEquivalentsAtCarryingValue", "OperatingIncomeLoss")
    facts += bs(CashAndCashEquivalentsAtCarryingValue=500) + flows(OperatingIncomeLoss=-100)
    r = compute(facts)
    assert (r["net_debt_to_ebitda"].status, r["net_debt_to_ebitda"].reason) == ("not_meaningful", "net cash")
    assert (r["fcf_to_net_debt"].status, r["fcf_to_net_debt"].reason) == ("not_meaningful", "net cash")


def test_a_negative_ebitda_with_net_debt_is_not_meaningful():
    r = compute(without(typical(), "OperatingIncomeLoss") + flows(OperatingIncomeLoss=-100))["net_debt_to_ebitda"]
    assert r.status == "not_meaningful" and r.reason == "EBITDA zero or negative"


def test_negative_free_cash_flow_is_a_real_value():
    facts = without(typical(), "PaymentsToAcquirePropertyPlantAndEquipment")
    r = compute(facts + flows(PaymentsToAcquirePropertyPlantAndEquipment=90))["fcf_to_net_debt"]
    assert r.status == "ok" and r.value < 0


# Concept choices

def test_interest_paid_including_capitalised_interest_comes_first():
    # Taxonomy labels: InterestPaid includes capitalised interest, InterestPaidNet excludes it
    # (finding 6). XOM reports 1,752 and 218.
    c = compute(without(typical(), "InterestPaid") + flows(InterestPaid=1752, InterestPaidNet=218))["interest_cover"]
    assert c.value == pytest.approx(50 / 1752) and c.note is None


def test_interest_paid_net_is_used_with_a_note():
    c = compute(without(typical(), "InterestPaid") + flows(InterestPaidNet=4))["interest_cover"]
    assert c.value == pytest.approx(50 / 4) and c.note == "interest paid excludes capitalised interest"


def test_productive_assets_stand_in_for_capital_spending_with_a_note():
    facts = without(typical(), "PaymentsToAcquirePropertyPlantAndEquipment") + flows(PaymentsToAcquireProductiveAssets=24)
    r = compute(facts)["fcf_to_net_debt"]
    assert r.status == "ok" and "PaymentsToAcquireProductiveAssets" in {i["concept"] for i in r.inputs}
    assert "software and other intangible assets" in r.note


def test_depreciation_and_amortisation_reported_apart_are_added():
    facts = without(typical(), "DepreciationDepletionAndAmortization") + flows(Depreciation=7, AmortizationOfIntangibleAssets=3)
    r = compute(facts)["net_debt_to_ebitda"]
    assert r.value == pytest.approx(TYPICAL_NET_DEBT / 60) and r.note is None


def test_depreciation_alone_names_the_missing_amortisation():
    r = compute(without(typical(), "DepreciationDepletionAndAmortization") + flows(Depreciation=10))["net_debt_to_ebitda"]
    assert r.status == "ok" and "amortisation not tagged" in r.note      # finding 5, TSLA


# Net debt (PR #90 review, findings 1 to 3 and 5)

def test_net_debt_of_the_typical_company():
    assert nd(typical()).value == pytest.approx(TYPICAL_NET_DEBT) and nd(typical()).notes == []


def test_commercial_paper_is_added_to_the_current_parts():
    # AAPL-shaped: 68,208 + 9,906 + 1,997 + 12,912 + 1,456 - 36,305 - 20,417.
    facts = bs(LongTermDebt=78114, LongTermDebtNoncurrent=68208, LongTermDebtCurrent=9906, CommercialPaper=1997,
               OperatingLeaseLiability=12912, FinanceLeaseLiability=1456,
               CashAndCashEquivalentsAtCarryingValue=36305, MarketableSecuritiesCurrent=20417)
    assert nd(facts).value == pytest.approx(37757)


def test_a_reported_current_debt_total_is_used_instead_of_the_parts():
    # JNJ-shaped: DebtCurrent 8,500 already holds short-term borrowings 8,495 and the current
    # long-term debt 2,000 (finding 2).
    facts = bs(LongTermDebt=41438, LongTermDebtNoncurrent=39438, LongTermDebtCurrent=2000, DebtCurrent=8500,
               ShortTermBorrowings=8495, OperatingLeaseLiability=1400,
               CashAndCashEquivalentsAtCarryingValue=19709, MarketableSecuritiesCurrent=393)
    assert nd(facts).value == pytest.approx(39438 + 8500 + 1400 - 19709 - 393)
    # PR #91, A2: JNJ's 8,500 is rounded. Its balance sheet prints "Loans and notes payable"
    # 8,495, tagged ShortTermBorrowings. The checked list reads that line.
    checked = nd(facts, current_debt_line="ShortTermBorrowings")
    assert checked.value == pytest.approx(39438 + 8495 + 1400 - 19709 - 393)
    assert "current debt" in checked.names
    fcf = by_name(standing.compute(facts + flows(NetCashProvidedByUsedInOperatingActivities=9000,
                                                 PaymentsToAcquirePropertyPlantAndEquipment=1000),
                                   ACC, END, bank=False, current_debt_line="ShortTermBorrowings"))["fcf_to_net_debt"]
    debt = next(i for i in fcf.inputs if i["name"] == "current debt")
    assert debt["concept"] == "ShortTermBorrowings" and debt["value"] == 8495
    # A checked line that is not tagged: not reported, never the generic rule.
    gone = nd(without(facts, "ShortTermBorrowings"), current_debt_line="ShortTermBorrowings")
    assert gone.value is None and gone.reason.startswith("current debt")


def test_short_term_borrowings_equal_to_the_current_long_term_debt_are_counted_once():
    # AMD-shaped: both lines are 874 (finding 2).
    facts = bs(LongTermDebtNoncurrent=2348, LongTermDebtCurrent=874, ShortTermBorrowings=874,
               OperatingLeaseLiability=784, CashAndCashEquivalentsAtCarryingValue=5539, ShortTermInvestments=5013)
    n = nd(facts)
    assert n.value == pytest.approx(2348 + 874 + 784 - 5539 - 5013)
    assert "counted once" in n.notes[0]


def test_chevron_current_debt_is_its_balance_sheet_line_not_the_note_subtotal():
    # CVX FY2025 (PR #91, A1): DebtCurrent 10,918 is a note subtotal before "Reclassified to
    # long-term debt (9,941)". The balance sheet prints "Short-term debt" 977, tagged
    # ShortTermBorrowings, and Chevron's printed "Total debt" is 40,758 = 977 + 39,781. The
    # PR #90 version of this test expected 39,781 + 10,918, which counts 9,941 twice.
    facts = bs(LongTermDebtAndCapitalLeaseObligations=39781, LongTermDebtCurrent=2345, DebtCurrent=10918,
               ShortTermBorrowings=977, CommercialPaper=4642, OperatingLeaseLiability=5985,
               FinanceLeaseLiability=1445, CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents=7285,
               MarketableSecuritiesCurrent=0)
    n = nd(facts, current_debt_line="ShortTermBorrowings")
    assert n.value == pytest.approx(40758 + 5985 - 7285)
    assert "finance lease liabilities" not in n.names and "cash includes restricted cash" in n.notes
    assert standing.CURRENT_DEBT_LINE["CVX"] == "ShortTermBorrowings"


def test_a_missing_current_debt_line_gives_not_reported():
    # CAT-shaped: no DebtCurrent and no current long-term debt line (finding 3).
    facts = bs(LongTermDebtNoncurrent=30696, ShortTermBorrowings=5514, OperatingLeaseLiability=728,
               CashAndCashEquivalentsAtCarryingValue=9980, AvailableForSaleSecuritiesDebtSecurities=3549)
    n = nd(facts)
    assert n.value is None and n.reason.startswith("current debt")


def test_only_a_total_of_securities_gives_not_reported_unless_cash_already_covers_debt():
    # NVDA-shaped: cash alone does not cover debt and leases, and the securities are tagged only
    # as a total that may include non-current ones (finding 1).
    nvda = bs(LongTermDebt=8468, LongTermDebtNoncurrent=7469, LongTermDebtCurrent=999, DebtCurrent=999,
              OperatingLeaseLiability=2944, CashAndCashEquivalentsAtCarryingValue=10605,
              AvailableForSaleSecuritiesDebtSecurities=39520)
    n = nd(nvda)
    assert n.value is None and "short-term investments" in n.reason
    rich = without(nvda, "CashAndCashEquivalentsAtCarryingValue") + bs(CashAndCashEquivalentsAtCarryingValue=20000)
    assert nd(rich).value < 0          # net cash whatever the securities are


def test_no_securities_tagged_at_all_is_named():
    facts = without(typical(), "ShortTermInvestments")
    n = nd(facts)
    assert n.value == pytest.approx(TYPICAL_NET_DEBT + 5) and n.notes == ["no short-term investments tagged"]


def test_the_short_term_investment_concepts_are_tried_in_order():
    facts = typical() + bs(MarketableSecuritiesCurrent=999)
    assert nd(facts).value == pytest.approx(TYPICAL_NET_DEBT)       # ShortTermInvestments wins


def test_a_restricted_cash_total_stands_in_for_cash_with_a_note():
    facts = without(typical(), "CashAndCashEquivalentsAtCarryingValue") + \
        bs(CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents=20)
    n = nd(facts)
    assert n.value == pytest.approx(TYPICAL_NET_DEBT) and n.notes == ["cash includes restricted cash"]


def test_long_term_debt_less_its_current_part_stands_in_for_the_non_current_part():
    facts = without(typical(), "LongTermDebtNoncurrent") + bs(LongTermDebt=120)
    assert nd(facts).value == pytest.approx(TYPICAL_NET_DEBT)


def test_long_term_debt_alone_without_its_current_part_is_not_reported():
    # TSLA-shaped: LongTermDebt and DebtCurrent only. Whether LongTermDebt holds the current part
    # is not known, so no guess.
    facts = bs(LongTermDebt=6584, DebtCurrent=1569, OperatingLeaseLiability=6343,
               CashAndCashEquivalentsAtCarryingValue=16513, ShortTermInvestments=27546)
    assert nd(facts).reason == "non-current debt"


def test_operating_lease_parts_are_added_and_a_missing_lease_is_named():
    facts = without(typical(), "OperatingLeaseLiability") + bs(OperatingLeaseLiabilityCurrent=5, OperatingLeaseLiabilityNoncurrent=10)
    assert nd(facts).value == pytest.approx(TYPICAL_NET_DEBT)
    gone = nd(without(typical(), "OperatingLeaseLiability"))
    assert gone.value == pytest.approx(TYPICAL_NET_DEBT - 15)
    assert gone.notes == ["operating lease liabilities not tagged, left out"]     # finding 5


def test_with_a_current_debt_total_only_the_non_current_finance_lease_is_added():
    facts = without(typical(), "LongTermDebtCurrent", "ShortTermBorrowings", "FinanceLeaseLiability") + \
        bs(DebtCurrent=25, FinanceLeaseLiability=5, FinanceLeaseLiabilityNoncurrent=4)
    n = nd(facts)
    assert n.value == pytest.approx(100 + 25 + 15 + 4 - 25) and n.notes == []
    only_total = nd(without(facts, "FinanceLeaseLiabilityNoncurrent"))
    assert "may also be in current debt" in only_total.notes[0]


# Task 2 part 2: the inventory check (research R1, limits). BA, XOM and GOOGL tag no
# InventoryNet. Their 10-Ks were read on 29 Nov 2026 [tested, data/processed/filings.jsonl]:
# - BA prints one "Inventories" line (FY2025: 84,679), tagged
#   InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings
# - XOM prints no total, only "Crude oil, products and merchandise" (22,979, tagged
#   EnergyRelatedInventory) and "Materials and supplies" (3,323, tagged
#   InventoryPartsAndComponentsNetOfReserves)
# - GOOGL prints no inventory line on its balance sheet

def acid_with(two_lines=False, **inventory):
    facts = without(typical(), "InventoryNet") + bs(**inventory)
    return standing.compute(facts, ACC, END, bank=False, inventory_two_lines=two_lines)[0]


def test_boeing_inventories_line_is_used_with_a_note():
    r = acid_with(InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings=84.679)
    assert r.status == "ok" and r.value == pytest.approx((150 - 84.679) / 100)
    assert r.note == "inventories are net of customer advances and progress billings, as on the balance sheet"
    assert {i["concept"] for i in r.inputs} == {"AssetsCurrent", "LiabilitiesCurrent",
                                                 "InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings"}


def test_exxon_inventories_are_its_two_printed_lines_added():
    r = acid_with(True, EnergyRelatedInventory=22.979, InventoryPartsAndComponentsNetOfReserves=3.323)
    assert r.status == "ok" and r.value == pytest.approx((150 - 22.979 - 3.323) / 100)
    assert r.note == "inventories are the sum of two balance-sheet lines (energy products, materials and supplies)"
    assert {i["concept"] for i in r.inputs} >= {"EnergyRelatedInventory", "InventoryPartsAndComponentsNetOfReserves"}
    # One line alone is not the whole inventory: not reported, never a guess.
    alone = acid_with(True, EnergyRelatedInventory=22.979)
    assert alone.status == "not_reported" and alone.reason.startswith("inventories")
    # PR #91 review, finding 4: only a company whose balance sheet was checked gets the sum.
    unchecked = acid_with(EnergyRelatedInventory=22.979, InventoryPartsAndComponentsNetOfReserves=3.323)
    assert unchecked.status == "not_reported"


def test_inventory_net_comes_first_when_a_company_tags_more_than_one():
    facts = typical() + bs(InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings=99)
    r = standing.compute(facts, ACC, END, bank=False)[0]
    assert r.value == pytest.approx((150 - 30) / 100) and r.note is None


def test_no_inventory_line_counts_as_zero_only_when_the_caller_says_so():
    facts = without(typical(), "InventoryNet")
    unchecked = standing.compute(facts, ACC, END, bank=False)[0]
    assert unchecked.status == "not_reported" and unchecked.reason.startswith("inventories")
    checked = standing.compute(facts, ACC, END, bank=False, no_inventory_line=True)[0]
    assert checked.status == "ok" and checked.value == pytest.approx(150 / 100)
    assert checked.note == "no inventory line on the balance sheet (checked in the filing), counted as zero"
    # PR #91 review, finding 5: the zero is an input too, with no concept.
    zero = next(i for i in checked.inputs if i["name"] == "inventories")
    assert zero["value"] == 0.0 and zero["concept"] is None and zero["accession"] == ACC
    # A tagged inventory still wins over the flag.
    tagged = standing.compute(typical(), ACC, END, bank=False, no_inventory_line=True)[0]
    assert tagged.value == pytest.approx((150 - 30) / 100) and tagged.note is None


def test_the_company_lists_are_the_checked_ones():
    assert standing.BANKS == ("JPM",)
    assert standing.NO_INVENTORY_LINE == ("GOOGL",)
    assert standing.INVENTORY_TWO_LINES == ("XOM",)
    assert standing.CURRENT_DEBT_LINE == {"CVX": "ShortTermBorrowings", "JNJ": "ShortTermBorrowings"}


def filing(ticker="TST", fiscal_year=2025, report_date=date.fromisoformat(END)):
    return {"ticker": ticker, "fiscal_year": fiscal_year, "accession": ACC, "report_date": report_date}


def test_for_filing_uses_the_lists_and_accepts_a_date_from_the_database():
    assert [r.status for r in standing.for_filing(filing("JPM"), typical())] == ["not_applicable"] * 5
    googl = standing.for_filing(filing("GOOGL"), without(typical(), "InventoryNet"))
    assert googl[0].status == "ok" and "counted as zero" in googl[0].note
    other = standing.for_filing(filing("TST"), without(typical(), "InventoryNet"))
    assert other[0].status == "not_reported"
    parts = without(typical(), "InventoryNet") + bs(EnergyRelatedInventory=20, InventoryPartsAndComponentsNetOfReserves=10)
    assert standing.for_filing(filing("XOM"), parts)[0].value == pytest.approx((150 - 30) / 100)
    assert standing.for_filing(filing("TST"), parts)[0].status == "not_reported"
    cvx = without(typical(), "LongTermDebtCurrent", "ShortTermBorrowings") + bs(DebtCurrent=999, ShortTermBorrowings=7)
    n = by_name(standing.for_filing(filing("CVX"), cvx))["fcf_to_net_debt"]
    assert next(i for i in n.inputs if i["name"] == "current debt")["concept"] == "ShortTermBorrowings"
    assert [r.ratio for r in standing.for_filing(filing(), typical())] == list(standing.RATIOS)
    assert standing.for_filing(filing(), typical())[0].inputs[0]["period_end"] == END


def test_rows_are_ready_for_the_standing_ratios_table():
    rows = standing.rows(filing(), standing.for_filing(filing(), typical()))
    assert len(rows) == 5
    assert set(rows[0]) == set(standing.TABLE_COLS)
    assert rows[0]["ticker"] == "TST" and rows[0]["fiscal_year"] == 2025 and rows[0]["accession"] == ACC
    assert rows[0]["report_date"] == END and rows[0]["status"] == "ok" and isinstance(rows[0]["inputs"], list)


def test_build_script_reads_the_database_and_calls_no_model():
    script = (ROOT / "scripts" / "build_ratios.py").read_text(encoding="utf-8")
    assert "standing.for_filing" in script and "standing.save_all" in script
    assert "taxonomy = 'us-gaap'" in script and "form = '10-K'" in script
    # PR #91 review, finding 6: a fixed order, so annual_fact's first match repeats.
    assert "ORDER BY ticker, concept, period_end, period_start, filed, value" in script
    for word in ("bedrock", "boto3", "invoke_model", "converse"):
        assert word not in script.lower()
