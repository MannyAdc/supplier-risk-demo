"""Financial standing ratios for a company profile (M4 task 2, docs/DECISIONS.md D49).

Five of the standard ratios in the GOV.UK guidance note "Assessing and monitoring the Economic
and Financial Standing of Suppliers", Appendix I (updated 5 Nov 2026, read again 29 Nov 2026).
The formulas follow it where the XBRL facts allow. specs/003-company-risk-profiles/research.md
(R1) gives the concept lists, the sign rules and the limits.

Every value comes from one 10-K's own XBRL facts, at its report date. No model is used. A missing
required input gives "not reported", never a guess. Net debt prefers reported totals over sums of
parts, because the parts overlap differently from company to company (PR #90 review). The pages
show these values with no score, band or rating (FR-012).

Balance-sheet values come from `instant_fact`, which raises when a filing reports two different
values for one concept and date. Full-year values come from `annual_fact`, which takes the first
matching row (PR #90 review, finding 10).
"""
from dataclasses import dataclass, field

from .questions import annual_fact, instant_fact

RATIOS = ("acid", "operating_margin", "net_debt_to_ebitda", "interest_cover", "fcf_to_net_debt")

FORMULAS = {
    "acid": "(current assets - inventories) / current liabilities",
    "operating_margin": "operating profit / revenue",
    "net_debt_to_ebitda": "(debt + lease liabilities - cash and short-term investments) / "
                          "(operating profit + depreciation and amortisation)",
    "interest_cover": "operating profit / interest paid",
    "fcf_to_net_debt": "(operating cash flow - capital spending) / "
                       "(debt + lease liabilities - cash and short-term investments)",
}

REVENUE = ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet")
DA = ("DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
      "DepreciationAmortizationAndAccretionNet")
SHORT_TERM_INVESTMENTS = ("ShortTermInvestments", "MarketableSecuritiesCurrent",
                          "AvailableForSaleSecuritiesDebtSecuritiesCurrent")
# Taxonomy labels [read: SEC companyfacts]: InterestPaid is "Including Capitalized Interest",
# InterestPaidNet is "Excluding Capitalized Interest". The guidance asks for interest paid.
INTEREST_PAID = ("InterestPaid", "InterestPaidNet")
CAPEX = ("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets")

# Inventories, checked against the printed balance sheets on 29 Nov 2026 (task 2 part 2):
# BA prints one "Inventories" line with this concept. XOM prints no total, only the two lines
# below. The note says how the value differs from a plain InventoryNet.
INVENTORY_OTHER = "InventoryNetOfAllowancesCustomerAdvancesAndProgressBillings"
INVENTORY_PARTS = ("EnergyRelatedInventory", "InventoryPartsAndComponentsNetOfReserves")

# The companies these rules know about, by ticker, each checked against the printed balance
# sheets of both 10-Ks on 29 Nov 2026 (research R1). A bank gets "not applicable".
# - GOOGL prints no inventory line, so its inventories count as zero. Any other company without
#   an inventory concept gets "not reported".
# - XOM prints no inventory total, only the two INVENTORY_PARTS lines (PR #91 review, finding 4).
# - CVX tags DebtCurrent on a note subtotal before part of it is moved to long-term debt, and
#   JNJ's DebtCurrent is a rounded figure. Both print their current debt on one balance-sheet
#   line, tagged ShortTermBorrowings (PR #91, A1 and A2).
BANKS = ("JPM",)
NO_INVENTORY_LINE = ("GOOGL",)
INVENTORY_TWO_LINES = ("XOM",)
CURRENT_DEBT_LINE = {"CVX": "ShortTermBorrowings", "JNJ": "ShortTermBorrowings"}

# The columns of the standing_ratios table, in order (db/schema.sql, data-model.md).
TABLE_COLS = ("ticker", "fiscal_year", "ratio", "accession", "report_date", "status", "value",
              "reason", "note", "inputs", "formula")


@dataclass
class Ratio:
    ratio: str
    status: str                       # ok, not_reported, not_meaningful, not_applicable
    value: float | None = None
    reason: str | None = None         # required unless status is ok
    note: str | None = None           # shown next to an ok value
    inputs: list = field(default_factory=list)
    formula: str = ""


@dataclass
class NetDebt:
    value: float | None               # None when it cannot be worked out
    reason: str | None                # why not, when value is None
    names: list                       # input names used
    notes: list                       # what the reader should know about an ok value


class _Inputs:
    """Reads one filing's facts and records every value it uses."""

    def __init__(self, facts, accession, report_date):
        self.facts, self.accession, self.report_date = facts, accession, report_date
        self.used = {}

    def _record(self, name, concept, value):
        self.used[name] = {"name": name, "concept": concept, "value": value, "unit": "USD",
                           "period_end": self.report_date, "accession": self.accession}
        return value

    def peek(self, concept):
        return instant_fact(self.facts, self.accession, self.report_date, concept)

    def instant(self, name, concepts):
        for concept in concepts:
            value = self.peek(concept)
            if value is not None:
                return concept, self._record(name, concept, value)
        return None

    def duration(self, name, concepts):
        hit = annual_fact(self.facts, self.accession, self.report_date, concepts)
        if hit:
            self._record(name, hit[0], hit[1])
        return hit

    def take(self, names):
        return [self.used[n] for n in names if n in self.used]


def _missing(ratio, what, inputs=()):
    return Ratio(ratio, "not_reported", reason=f"{what} not reported in the filing's XBRL facts",
                 inputs=list(inputs), formula=FORMULAS[ratio])


def _net_debt(inp, current_debt_line=None) -> NetDebt:
    """Debt + lease liabilities - cash and short-term investments (research R1).
    `current_debt_line` is the concept of a checked balance-sheet line (CURRENT_DEBT_LINE)."""
    names, notes = [], []

    def use(name, concepts):
        hit = inp.instant(name, concepts)
        if hit:
            names.append(name)
        return hit[1] if hit else None

    # Non-current borrowings.
    leases_in_debt = False
    noncurrent = use("non-current debt", ("LongTermDebtNoncurrent",))
    if noncurrent is None:
        noncurrent = use("non-current debt and finance leases", ("LongTermDebtAndCapitalLeaseObligations",))
        leases_in_debt = noncurrent is not None
    if noncurrent is None:
        total, current_part = inp.peek("LongTermDebt"), inp.peek("LongTermDebtCurrent")
        if total is not None and current_part is not None:
            noncurrent = use("long-term debt", ("LongTermDebt",)) - current_part
    if noncurrent is None:
        return NetDebt(None, "non-current debt", names, notes)

    # Current borrowings. A checked balance-sheet line first (CVX, JNJ). Then the reported total:
    # DebtCurrent is "short-term debt and current maturity of long-term debt and capital lease
    # obligations" [read: taxonomy label].
    if current_debt_line:
        current = use("current debt", (current_debt_line,))
        if current is None:
            return NetDebt(None, "current debt (the checked balance-sheet line is not tagged)", names, notes)
    else:
        current = use("current debt", ("DebtCurrent",))
    current_leases_in_debt = current is not None
    if current is None:
        cur_ltd = use("current long-term debt", ("LongTermDebtCurrent", "LongTermDebtAndCapitalLeaseObligationsCurrent"))
        if cur_ltd is None:
            return NetDebt(None, "current debt (no total and no current long-term debt line)", names, notes)
        current = cur_ltd
        stb = inp.peek("ShortTermBorrowings")
        if stb is not None and stb == cur_ltd:
            notes.append("short-term borrowings equal the current long-term debt line, counted once")
        elif use("short-term borrowings", ("ShortTermBorrowings",)) is not None:
            current += inp.used["short-term borrowings"]["value"]
        if use("commercial paper", ("CommercialPaper",)) is not None:
            current += inp.used["commercial paper"]["value"]

    # Lease liabilities.
    leases = 0.0
    op = use("operating lease liabilities", ("OperatingLeaseLiability",))
    if op is None:
        parts = [inp.peek("OperatingLeaseLiabilityCurrent"), inp.peek("OperatingLeaseLiabilityNoncurrent")]
        if all(p is not None for p in parts):
            op = use("operating lease liabilities, current", ("OperatingLeaseLiabilityCurrent",)) + \
                use("operating lease liabilities, non-current", ("OperatingLeaseLiabilityNoncurrent",))
    if op is None:
        notes.append("operating lease liabilities not tagged, left out")
    else:
        leases += op
    if not leases_in_debt:
        fin = None
        if current_leases_in_debt:      # the current part is already in DebtCurrent
            fin = use("finance lease liabilities, non-current", ("FinanceLeaseLiabilityNoncurrent",))
        if fin is None:
            fin = use("finance lease liabilities", ("FinanceLeaseLiability",))
            if fin is not None and current_leases_in_debt:
                notes.append("the current part of finance leases may also be in current debt")
        if fin is not None:
            leases += fin

    # Cash and short-term investments.
    cash = use("cash", ("CashAndCashEquivalentsAtCarryingValue",))
    if cash is None:
        cash = use("cash, including restricted cash", ("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",))
        if cash is not None:
            notes.append("cash includes restricted cash")
    if cash is None:
        return NetDebt(None, "cash", names, notes)
    gross = noncurrent + current + leases
    investments = use("short-term investments", SHORT_TERM_INVESTMENTS)
    if investments is None:
        if gross - cash <= 0:
            return NetDebt(gross - cash, None, names, notes)      # net cash even without them
        if inp.peek("AvailableForSaleSecuritiesDebtSecurities") is not None:
            # Only a total that may include non-current securities (NVDA, PR #90 review).
            return NetDebt(None, "short-term investments (only a total that may include non-current "
                                 "securities is tagged)", names, notes)
        notes.append("no short-term investments tagged")
        investments = 0.0
    return NetDebt(gross - cash - investments, None, names, notes)


def net_debt(facts: list, accession: str, report_date: str, *, current_debt_line: str | None = None) -> NetDebt:
    """Net debt on its own, for tests and the owner's hand check."""
    return _net_debt(_Inputs(facts, accession, report_date), current_debt_line)


def _join(notes):
    return "; ".join(notes) if notes else None


def _inventories(inp, no_inventory_line, inventory_two_lines):
    """(value, input names, note), or None when not reported. InventoryNet first."""
    hit = inp.instant("inventories", ("InventoryNet",))
    if hit:
        return hit[1], ["inventories"], None
    hit = inp.instant("inventories", (INVENTORY_OTHER,))
    if hit:
        return hit[1], ["inventories"], "inventories are net of customer advances and progress billings, as on the balance sheet"
    if inventory_two_lines and all(inp.peek(c) is not None for c in INVENTORY_PARTS):
        names = ["inventories, energy products", "inventories, materials and supplies"]
        value = sum(inp.instant(n, (c,))[1] for n, c in zip(names, INVENTORY_PARTS))
        return value, names, "inventories are the sum of two balance-sheet lines (energy products, materials and supplies)"
    if no_inventory_line:
        inp._record("inventories", None, 0.0)     # the zero is shown as an input with no concept
        return 0.0, ["inventories"], "no inventory line on the balance sheet (checked in the filing), counted as zero"
    return None


def compute(facts: list, accession: str, report_date: str, *, bank: bool, no_inventory_line: bool = False,
            inventory_two_lines: bool = False, current_debt_line: str | None = None) -> list:
    """The five ratios for one 10-K. `facts` are xbrl_facts rows for the company. The caller
    must say whether the company is a bank (PR #90 review, finding 8). The other keywords are
    set only for a company whose printed balance sheet was checked: NO_INVENTORY_LINE,
    INVENTORY_TWO_LINES and CURRENT_DEBT_LINE. `for_filing` sets them from those lists."""
    if bank:
        return [Ratio(r, "not_applicable", reason="does not apply to banks", formula=FORMULAS[r]) for r in RATIOS]
    inp = _Inputs(facts, accession, report_date)
    out = []

    # Acid ratio
    ca = inp.instant("current assets", ("AssetsCurrent",))
    inv = _inventories(inp, no_inventory_line, inventory_two_lines)
    cl = inp.instant("current liabilities", ("LiabilitiesCurrent",))
    names = ["current assets"] + (inv[1] if inv else []) + ["current liabilities"]
    if not ca:
        out.append(_missing("acid", "current assets"))
    elif not inv:
        out.append(_missing("acid", "inventories"))
    elif not cl:
        out.append(_missing("acid", "current liabilities"))
    elif cl[1] <= 0:
        out.append(Ratio("acid", "not_meaningful", reason="current liabilities zero or negative",
                         inputs=inp.take(names), formula=FORMULAS["acid"]))
    else:
        out.append(Ratio("acid", "ok", (ca[1] - inv[0]) / cl[1], note=inv[2], inputs=inp.take(names),
                         formula=FORMULAS["acid"]))

    # Operating margin
    op = inp.duration("operating profit", ("OperatingIncomeLoss",))
    rev = inp.duration("revenue", REVENUE)
    names = ["operating profit", "revenue"]
    if not op:
        out.append(_missing("operating_margin", "operating profit"))
    elif not rev:
        out.append(_missing("operating_margin", "revenue"))
    elif rev[1] <= 0:
        out.append(Ratio("operating_margin", "not_meaningful", reason="revenue zero or negative",
                         inputs=inp.take(names), formula=FORMULAS["operating_margin"]))
    else:
        note = ("operating loss shown as it is; the guidance counts an operating loss as zero"
                if op[1] < 0 else None)
        out.append(Ratio("operating_margin", "ok", op[1] / rev[1], note=note, inputs=inp.take(names),
                         formula=FORMULAS["operating_margin"]))

    nd = _net_debt(inp, current_debt_line)

    # Net debt to EBITDA
    da = inp.duration("depreciation and amortisation", DA)
    da_names, da_notes = ["depreciation and amortisation"], []
    if not da:
        dep = inp.duration("depreciation", ("Depreciation",))
        amo = inp.duration("amortisation", ("AmortizationOfIntangibleAssets",))
        da = ("Depreciation", dep[1] + (amo[1] if amo else 0.0)) if dep else None
        da_names = ["depreciation", "amortisation"]
        if dep and not amo:
            da_notes.append("amortisation not tagged, left out")
    if not op:
        out.append(_missing("net_debt_to_ebitda", "operating profit"))
    elif nd.value is None:
        out.append(_missing("net_debt_to_ebitda", nd.reason, inp.take(nd.names)))
    elif not da:
        out.append(_missing("net_debt_to_ebitda", "depreciation and amortisation"))
    else:
        names = nd.names + ["operating profit"] + da_names
        ebitda = op[1] + da[1]
        if nd.value <= 0:          # net cash is checked first, as the guidance says
            out.append(Ratio("net_debt_to_ebitda", "not_meaningful", reason="net cash",
                             inputs=inp.take(names), formula=FORMULAS["net_debt_to_ebitda"]))
        elif ebitda <= 0:
            out.append(Ratio("net_debt_to_ebitda", "not_meaningful", reason="EBITDA zero or negative",
                             inputs=inp.take(names), formula=FORMULAS["net_debt_to_ebitda"]))
        else:
            out.append(Ratio("net_debt_to_ebitda", "ok", nd.value / ebitda, note=_join(nd.notes + da_notes),
                             inputs=inp.take(names), formula=FORMULAS["net_debt_to_ebitda"]))

    # Interest cover
    paid = inp.duration("interest paid", INTEREST_PAID)
    names = ["operating profit", "interest paid"]
    paid_note = ["interest paid excludes capitalised interest"] if paid and paid[0] == "InterestPaidNet" else []
    if not op:
        out.append(_missing("interest_cover", "operating profit"))
    elif not paid:
        out.append(_missing("interest_cover", "interest paid"))
    elif paid[1] <= 0:
        out.append(Ratio("interest_cover", "not_meaningful", reason="no interest paid",
                         inputs=inp.take(names), formula=FORMULAS["interest_cover"]))
    elif op[1] <= 0:
        why = "operating loss counted as zero, as the guidance says" if op[1] < 0 else "operating profit zero"
        out.append(Ratio("interest_cover", "ok", 0.0, note=_join([why] + paid_note),
                         inputs=inp.take(names), formula=FORMULAS["interest_cover"]))
    else:
        out.append(Ratio("interest_cover", "ok", op[1] / paid[1], note=_join(paid_note), inputs=inp.take(names),
                         formula=FORMULAS["interest_cover"]))

    # Free cash flow to net debt
    cfo = inp.duration("operating cash flow", ("NetCashProvidedByUsedInOperatingActivities",))
    capex = inp.duration("capital spending", CAPEX)
    capex_note = (["capital spending includes software and other intangible assets"]
                  if capex and capex[0] == "PaymentsToAcquireProductiveAssets" else [])
    if not cfo:
        out.append(_missing("fcf_to_net_debt", "operating cash flow"))
    elif not capex:
        out.append(_missing("fcf_to_net_debt", "capital spending"))
    elif nd.value is None:
        out.append(_missing("fcf_to_net_debt", nd.reason, inp.take(nd.names)))
    else:
        names = ["operating cash flow", "capital spending"] + nd.names
        if nd.value <= 0:
            out.append(Ratio("fcf_to_net_debt", "not_meaningful", reason="net cash",
                             inputs=inp.take(names), formula=FORMULAS["fcf_to_net_debt"]))
        else:
            out.append(Ratio("fcf_to_net_debt", "ok", (cfo[1] - capex[1]) / nd.value,
                             note=_join(nd.notes + capex_note), inputs=inp.take(names),
                             formula=FORMULAS["fcf_to_net_debt"]))
    return out


def for_filing(filing: dict, facts: list) -> list:
    """The five ratios for one row of the filings table (ticker, accession, report_date)."""
    t = filing["ticker"]
    return compute(facts, filing["accession"], str(filing["report_date"]), bank=t in BANKS,
                   no_inventory_line=t in NO_INVENTORY_LINE, inventory_two_lines=t in INVENTORY_TWO_LINES,
                   current_debt_line=CURRENT_DEBT_LINE.get(t))


def rows(filing: dict, ratios: list) -> list:
    """One dict per ratio, with the columns of the standing_ratios table."""
    return [{"ticker": filing["ticker"], "fiscal_year": filing["fiscal_year"], "ratio": r.ratio,
             "accession": filing["accession"], "report_date": str(filing["report_date"]), "status": r.status,
             "value": r.value, "reason": r.reason, "note": r.note, "inputs": r.inputs, "formula": r.formula}
            for r in ratios]


def save_all(conn, results: list) -> int:
    """Replace the whole table with one run: `results` is a list of (filing, ratios).

    One transaction (PR #91 review, finding 3): every old row is deleted and every new row is
    inserted, then one commit. A failure rolls everything back, so the table never mixes two
    runs, and rows of a filing no longer read are gone. Two filings for one company and fiscal
    year are refused before any write, because the key would let one replace the other
    (finding 2)."""
    from psycopg.types.json import Jsonb

    seen = {}
    for filing, _ in results:
        key = (filing["ticker"], filing["fiscal_year"])
        if key in seen:
            raise ValueError(f"two filings for {key[0]} {key[1]}: {seen[key]} and {filing['accession']}")
        seen[key] = filing["accession"]
    data = [r for filing, ratios in results for r in rows(filing, ratios)]
    sql = (f"INSERT INTO standing_ratios ({', '.join(TABLE_COLS)}) "
           f"VALUES ({', '.join(['%s'] * len(TABLE_COLS))})")
    try:
        conn.execute("DELETE FROM standing_ratios")
        with conn.cursor() as cur:
            cur.executemany(sql, [tuple(Jsonb(r[c]) if c == "inputs" else r[c] for c in TABLE_COLS) for r in data])
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return len(data)
