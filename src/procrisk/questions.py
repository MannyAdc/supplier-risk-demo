"""Draft evaluation questions with answer keys, built from the filings and XBRL.

Question types (from the project plan):
  A  one fact from one filing
  B  a number from the text, with XBRL as the answer key
  C  multi-step or change over time (two filings of one company)
  D  across companies (which companies mention X)

Every question carries evidence: (accession, phrase) pairs where the phrase is an
exact substring of the stored filing text. Retrieval is scored by whether the
retrieved chunks contain the evidence phrase, so scores survive re-chunking.

This is a DRAFT made by pattern rules. Every question has needs_review=True
until a person has read it against the filing. Known limits:
- Type A uses two templates only (employee count, auditor), so it is narrow.
- Type B uses XBRL facts whose period matches the 10-K's fiscal year. The
  evidence phrase is the number as printed in millions, which can also appear
  in other places of the filing.
- Type C made by rules covers numeric changes only. Changes in risk wording are
  covered by the hand-made questions in eval/questions_handmade.jsonl, whose
  "choice" keys are recomputed from the Item 1A text on every build.
- Type D keys say "the filing mentions the term", found by a full text scan of
  every filing. A mention is not the same as "names as a supplier".
"""
import re
from dataclasses import asdict, dataclass, field

from .htmltext import normalize
from .quotecheck import _bounded_find


@dataclass
class Question:
    qid: str
    qtype: str
    question: str
    tickers: list
    fiscal_years: list
    answer: object
    answer_kind: str                  # number, text, set, change
    evidence: list = field(default_factory=list)   # [{"accession", "ticker", "phrase"}]
    key_source: str = ""
    needs_review: bool = True
    note: str = ""
    # Other answers the filing also supports (from config/question_review.json),
    # e.g. a filing that gives both a headcount and a full-time-equivalent count.
    alternatives: list = field(default_factory=list)
    # Evidence for the alternatives. Kept apart from `evidence`, which the
    # retrieval score counts.
    alternative_evidence: list = field(default_factory=list)
    # The allowed answers of a "choice" question (hand-made risk questions), and the
    # pattern whose presence in each year's Item 1A decides the key.
    options: list = field(default_factory=list)
    mention_pattern: str = ""
    # Absolute tolerance for a number answer (ratios rounded by the question's own
    # instruction). None means the default relative tolerance of 0.5 percent.
    tolerance_abs: float | None = None

    def to_dict(self):
        return asdict(self)


_NUM = r"(\d{1,3}(?:,\d{3})+)"
_EMPLOYEES = re.compile(
    r"\b(?:had|employed|have|with|of)\s+(?:approximately|about)?\s*" + _NUM +
    r"\s+(?:full-time equivalent\s+)?(?:employees|people)\b")
_AUDITOR = re.compile(r"/s/\s*(PricewaterhouseCoopers LLP|Ernst & Young LLP|Deloitte & Touche LLP|KPMG LLP)",
                      re.I)


def employees(text: str):
    """(count, exact phrase) from the first employee-count sentence, or None."""
    m = _EMPLOYEES.search(text)
    if not m:
        return None
    return int(m.group(1).replace(",", "")), m.group(0)


def auditor(text: str):
    m = _AUDITOR.search(text)
    if not m:
        return None
    firm = {"pricewaterhousecoopers llp": "PricewaterhouseCoopers LLP",
            "ernst & young llp": "Ernst & Young LLP",
            "deloitte & touche llp": "Deloitte & Touche LLP",
            "kpmg llp": "KPMG LLP"}[m.group(1).lower()]
    return firm, m.group(0)


def millions_phrase(value: float, text: str):
    """The value as printed in a table in millions (or thousands), if the filing has it."""
    for scale in (1e6, 1e3):
        s = f"{round(abs(value) / scale):,}"
        if "," not in s:
            continue   # a number under 1,000 ("267") appears all over a filing: too weak as evidence
        if re.search(r"(?<![\d,.])" + re.escape(s) + r"(?![\d,]|\.\d)", text):
            return s, scale
    return None


def evidence(f: dict, phrase: str) -> dict:
    assert phrase in f["text"], "evidence must be an exact substring of the filing text"
    return {"accession": f["accession"], "ticker": f["ticker"], "phrase": phrase}


def _name(f: dict, names: dict | None) -> str:
    """Plain company name for question text ("Costco", not "COSTCO WHOLESALE CORP /NEW/")."""
    return (names or {}).get(f["ticker"], f["company"])


def by_company(filings: list) -> dict:
    """ticker -> filings sorted newest first."""
    out = {}
    for f in filings:
        out.setdefault(f["ticker"], []).append(f)
    for fs in out.values():
        fs.sort(key=lambda f: f["report_date"], reverse=True)
    return out


def type_a(filings: list, names: dict | None = None) -> list:
    qs = []
    for ticker, fs in by_company(filings).items():
        f = fs[0]
        emp = employees(f["text"])
        if emp:
            qs.append(Question(f"A-emp-{ticker}", "A",
                               f"How many employees did {_name(f, names)} report in its 10-K for fiscal year {f['fiscal_year']}?",
                               [ticker], [f["fiscal_year"]], emp[0], "number",
                               [evidence(f, emp[1])], "filing text (pattern rule)"))
        aud = auditor(f["text"])
        if aud:
            qs.append(Question(f"A-aud-{ticker}", "A",
                               f"Which audit firm signed the auditor's report in {_name(f, names)}'s 10-K for fiscal year {f['fiscal_year']}?",
                               [ticker], [f["fiscal_year"]], aud[0], "text",
                               [evidence(f, aud[1])], "filing text (pattern rule)"))
    return qs


def annual_fact(facts: list, accession: str, report_date: str, concepts: tuple):
    """The full-year value of the first concept found in this 10-K, or None.

    In companyfacts, one 10-K reports several years under the same accession,
    so the period must also end on the filing's report date and last about a year.
    """
    for concept in concepts:
        for r in facts:
            if (r["concept"] == concept and r["accession"] == accession and r["unit"] == "USD"
                    and str(r["period_end"]) == report_date and r["period_start"] is not None
                    and 330 <= (r["period_end"] - r["period_start"]).days <= 380):
                return concept, float(r["value"])
    return None


NET_INCOME = ("NetIncomeLoss",)
REVENUE = ("Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax")
# Left out of the revenue questions, with the reason (review, 25 Nov 2026).
REVENUE_SKIP = {
    "JPM": "bank revenue is defined differently",
    "CVX": "XBRL Revenues is 'total revenues and other income', not the sales line",
    "XOM": "XBRL Revenues is 'total revenues and other income', not the sales line",
}


def type_b(filings: list, facts_by_ticker: dict, names: dict | None = None) -> list:
    qs = []
    for ticker, fs in by_company(filings).items():
        f = fs[0]
        facts = facts_by_ticker.get(ticker, [])
        name = _name(f, names)
        # The XBRL key NetIncomeLoss is the amount attributable to the company,
        # without minority owners' share, so the question says so (review, 25 Nov
        # 2026: the model gave consolidated net income for 8 such questions).
        for label, concepts, what in (("ni", NET_INCOME, f"the net income attributable to {name}"),
                                      ("rev", REVENUE, f"{name}'s total revenue")):
            if label == "rev" and ticker in REVENUE_SKIP:
                continue
            fact = annual_fact(facts, f["accession"], f["report_date"], concepts)
            if not fact:
                continue
            found = millions_phrase(fact[1], f["text"])
            if not found:
                continue
            qs.append(Question(f"B-{label}-{ticker}", "B",
                               f"What was {what} for fiscal year {f['fiscal_year']}, in US dollars?",
                               [ticker], [f["fiscal_year"]], fact[1], "number",
                               [evidence(f, found[0])], f"XBRL {fact[0]}",
                               note=f"printed in the filing as {found[0]} ({'millions' if found[1] == 1e6 else 'thousands'})"))
    return qs


def type_c(filings: list, facts_by_ticker: dict, names: dict | None = None) -> list:
    qs = []
    for ticker, fs in by_company(filings).items():
        if len(fs) < 2:
            continue
        new, old = fs[0], fs[1]
        e_new, e_old = employees(new["text"]), employees(old["text"])
        if e_new and e_old:
            qs.append(Question(f"C-emp-{ticker}", "C",
                               f"By how many did {_name(new, names)}'s reported number of employees change from fiscal "
                               f"{old['fiscal_year']} to fiscal {new['fiscal_year']}? Give a negative number for a decrease.",
                               [ticker], [old["fiscal_year"], new["fiscal_year"]],
                               {"from": e_old[0], "to": e_new[0], "change": e_new[0] - e_old[0]}, "change",
                               [evidence(old, e_old[1]), evidence(new, e_new[1])], "filing text (pattern rule)"))
        facts = facts_by_ticker.get(ticker, [])
        a_new = annual_fact(facts, new["accession"], new["report_date"], NET_INCOME)
        a_old = annual_fact(facts, old["accession"], old["report_date"], NET_INCOME)
        if a_new and a_old:
            p_new, p_old = millions_phrase(a_new[1], new["text"]), millions_phrase(a_old[1], old["text"])
            if p_new and p_old:
                qs.append(Question(f"C-ni-{ticker}", "C",
                                   f"By how much did the net income attributable to {_name(new, names)} change from fiscal "
                                   f"{old['fiscal_year']} to fiscal {new['fiscal_year']}, in US dollars? "
                                   f"Give a negative number for a decrease.",
                                   [ticker], [old["fiscal_year"], new["fiscal_year"]],
                                   {"from": a_old[1], "to": a_new[1], "change": a_new[1] - a_old[1]}, "change",
                                   [evidence(old, p_old[0]), evidence(new, p_new[0])], "XBRL NetIncomeLoss"))
    return qs


def instant_fact(facts: list, accession: str, report_date: str, concept: str):
    """A balance-sheet value (no period start) at the filing's report date, or None.

    Raises if the filing reports different values for the same concept and date,
    so a key is never taken from an arbitrary row.
    """
    values = {float(r["value"]) for r in facts
              if r["concept"] == concept and r["accession"] == accession and r["unit"] == "USD"
              and r["period_start"] is None and str(r["period_end"]) == report_date}
    if len(values) > 1:
        raise ValueError(f"{accession} {concept} {report_date}: conflicting values {sorted(values)}")
    return values.pop() if values else None


# Type P: supplier financial standing. The ratios are two of the standard ratios in
# the UK Government Commercial Function's guidance note "Assessing and monitoring
# the Economic and Financial Standing of Suppliers", Appendix I (read 25 Nov 2026):
#   Acid Ratio = (Current Assets - Inventories) / Current Liabilities
#   Operating Margin = Operating Profit / Revenue
# Keys come from XBRL. Answers are rounded by the question, so they get an absolute
# tolerance of half the last asked digit plus a small margin: 0.006 for a ratio with
# two decimals, 0.06 percentage points for a margin with one decimal.
P_SOURCE = ("GOV.UK, Assessing and monitoring the Economic and Financial Standing of Suppliers, "
            "Appendix I (read 25 Nov 2026)")
P_CONCEPTS = ("AssetsCurrent", "InventoryNet", "LiabilitiesCurrent", "OperatingIncomeLoss")


def type_p(filings: list, facts_by_ticker: dict, names: dict | None = None) -> list:
    qs = []
    for ticker, fs in by_company(filings).items():
        f = fs[0]
        facts = facts_by_ticker.get(ticker, [])
        name = _name(f, names)
        parts = {c: instant_fact(facts, f["accession"], f["report_date"], c) for c in P_CONCEPTS[:3]}
        if all(v is not None for v in parts.values()) and parts["LiabilitiesCurrent"] > 0:
            found = [millions_phrase(v, f["text"]) for v in parts.values()]
            if all(found):
                key = (parts["AssetsCurrent"] - parts["InventoryNet"]) / parts["LiabilitiesCurrent"]
                qs.append(Question(
                    f"P-acid-{ticker}", "P",
                    f"Using the balance sheet in {name}'s 10-K for fiscal year {f['fiscal_year']}, what was its acid "
                    f"ratio (quick ratio) at the end of that fiscal year, defined as current assets minus inventories, "
                    f"divided by current liabilities? Give the ratio as a decimal number with two decimal places.",
                    [ticker], [f["fiscal_year"]], round(key, 4), "number",
                    [evidence(f, x[0]) for x in found],
                    "XBRL AssetsCurrent, InventoryNet, LiabilitiesCurrent; ratio from " + P_SOURCE,
                    note="printed in the filing as " + ", ".join(x[0] for x in found), tolerance_abs=0.006))
        op = annual_fact(facts, f["accession"], f["report_date"], ("OperatingIncomeLoss",))
        rev = None if ticker in REVENUE_SKIP else annual_fact(facts, f["accession"], f["report_date"], REVENUE)
        if op and rev and rev[1] > 0:
            found = [millions_phrase(op[1], f["text"]), millions_phrase(rev[1], f["text"])]
            if all(found):
                key = 100 * op[1] / rev[1]
                qs.append(Question(
                    f"P-margin-{ticker}", "P",
                    f"What was {name}'s operating margin for fiscal year {f['fiscal_year']}, defined as operating "
                    f"income divided by total revenue? Give it as a percentage number, not a fraction, "
                    f"with one decimal place.",
                    [ticker], [f["fiscal_year"]], round(key, 3), "number",
                    [evidence(f, x[0]) for x in found],
                    f"XBRL OperatingIncomeLoss, {rev[0]}; ratio from " + P_SOURCE,
                    note="printed in the filing as " + ", ".join(x[0] for x in found), tolerance_abs=0.06))
    return qs


# (key, label used in the question, pattern, case-insensitive?)
# Labels name the literal term only, so the question asks exactly what the
# pattern finds (review, 25 Nov 2026: "Israel or the Middle East" asked more).
D_TERMS = [
    ("tsmc", "TSMC (Taiwan Semiconductor Manufacturing Company)", r"\bTSMC\b|Taiwan Semiconductor Manufacturing", False),
    ("chips-act", "the CHIPS Act", r"\bCHIPS Act\b|CHIPS and Science Act", False),
    ("ira", "the Inflation Reduction Act", r"Inflation Reduction Act", False),
    ("pillar-two", "the term \"Pillar Two\"", r"Pillar Two", False),
    ("red-sea", "the Red Sea", r"\bRed Sea\b", False),
    ("rare-earth", "rare earths (rare earth minerals, elements or magnets)", r"\brare earths?\b", True),
    ("glp1", "GLP-1", r"\bGLP-1\b", False),
    ("ukraine", "Ukraine", r"\bUkraine\b", False),
    ("israel", "Israel", r"\bIsrael\b", False),
    ("crowdstrike", "CrowdStrike", r"\bCrowdStrike\b", False),
    ("nuclear", "nuclear power or nuclear energy", r"\bnuclear (?:power|energy)\b", True),
    ("quantum", "quantum computing", r"\bquantum computing\b", True),
]


def _line_with(text: str, start: int, end: int) -> str:
    """The match plus up to 80 characters each side, inside its line."""
    a = max(text.rfind("\n", 0, start) + 1, start - 80)
    b = text.find("\n", end)
    b = min(b if b >= 0 else len(text), end + 80)
    return text[a:b]


def type_d(filings: list, min_hits: int = 2, max_hits: int = 12) -> list:
    newest = [fs[0] for fs in by_company(filings).values()]
    years = sorted({f["fiscal_year"] for f in newest})
    qs = []
    for key, label, pattern, nocase in D_TERMS:
        rx = re.compile(pattern, re.I if nocase else 0)
        hits, ev = [], []
        for f in newest:
            m = rx.search(f["text"])
            if m:
                hits.append(f["ticker"])
                e = evidence(f, _line_with(f["text"], m.start(), m.end()))
                # Any chunk of this filing that mentions the term counts as found,
                # not only the chunk with the first mention.
                e["pattern"], e["nocase"] = pattern, nocase
                ev.append(e)
        if min_hits <= len(hits) <= max_hits:
            qs.append(Question(f"D-{key}", "D",
                               f"Which of the companies in this corpus mention {label} in their most recent 10-K?",
                               sorted(hits), years, sorted(hits), "set", ev,
                               "full text scan of the newest 10-K of all 20 companies",
                               note=f"pattern {pattern!r}; a mention, not necessarily a relationship"))
    return qs


def apply_review(questions: list, review: dict, filings: list) -> list:
    """Apply human review decisions (config/question_review.json) to generated questions.

    Each entry: {"qid": {"alternatives": [...], "evidence": [{"accession", "phrase"}], "reason": "..."}}.
    Every alternative needs evidence that is an exact substring of its filing, the
    same rule as the main key. An entry for a question that no longer exists is an error.
    """
    by_id = {x.qid: x for x in questions}
    unknown = sorted(set(review) - set(by_id))
    if unknown:
        raise ValueError(f"review entries for unknown questions: {unknown}")
    texts = {f["accession"]: f for f in filings}
    for qid, entry in review.items():
        x = by_id[qid]
        if not entry.get("reason"):
            raise ValueError(f"{qid}: every review entry needs a reason")
        alt_ev = []
        for e in entry.get("evidence", []):
            f = texts.get(e["accession"])
            if f is None or f["ticker"] not in x.tickers:
                raise ValueError(f"{qid}: evidence must come from a filing of {x.tickers}")
            if e["phrase"] not in f["text"]:
                raise ValueError(f"{qid}: evidence phrase not found in {e['accession']}")
            alt_ev.append(evidence(f, e["phrase"]))
        alts = list(entry.get("alternatives", []))
        if alts and x.answer_kind not in ("number", "change"):
            raise ValueError(f"{qid}: alternatives are only supported for number and change questions")
        if alts and not alt_ev:
            raise ValueError(f"{qid}: alternatives need evidence")
        x.alternatives, x.alternative_evidence = alts, alt_ev
        x.note = (x.note + " " if x.note else "") + "Review: " + entry["reason"]
    return questions


def item_texts(filings: list, chunks: list, item: str = "1A") -> dict:
    """(ticker, fiscal_year) -> the text of one Item, from the chunks' character spans."""
    spans = {}
    for c in chunks:
        if c["item"] == item:
            a, b = spans.get(c["accession"], (10**12, 0))
            spans[c["accession"]] = (min(a, c["char_start"]), max(b, c["char_end"]))
    return {(f["ticker"], f["fiscal_year"]): f["text"][spans[f["accession"]][0]:spans[f["accession"]][1]]
            for f in filings if f["accession"] in spans}


def choice_key(q, texts: dict) -> str:
    """The correct option of a hand-made mention question, recomputed from the filings.

    "Mention" means the question's mention_pattern occurs (case-insensitive) in the
    Item 1A text of that year's 10-K.
    """
    rx = re.compile(q.mention_pattern, re.I)
    old, new = q.fiscal_years
    t = q.tickers[0]
    in_old, in_new = (rx.search(texts[(t, y)]) is not None for y in (old, new))
    return {(True, True): "both", (False, True): f"only fiscal {new}",
            (True, False): f"only fiscal {old}", (False, False): "neither"}[(in_old, in_new)]


def check_choices(questions: list, texts: dict) -> list:
    """Problems found: choice questions whose stored answer differs from the filings."""
    return [(x.qid, x.answer, choice_key(x, texts)) for x in questions
            if x.answer_kind == "choice" and x.answer != choice_key(x, texts)]


def check_evidence(questions: list, filings: list) -> list:
    """Problems found: evidence that is not an exact substring of its filing."""
    texts = {f["accession"]: f["text"] for f in filings}
    bad = []
    for q in questions:
        for e in q.evidence:
            if e["phrase"] not in texts.get(e["accession"], ""):
                bad.append((q.qid, e["accession"]))
    return bad


def chunk_has_evidence(chunk_text: str, phrase: str) -> bool:
    """Retrieval hit test: does this chunk contain the evidence phrase?

    Compared after normalize(), and on word boundaries, so "4,335" does not
    match inside "14,335".
    """
    return _bounded_find(normalize(chunk_text), normalize(phrase)) >= 0


def chunk_matches(chunk_text: str, e: dict) -> bool:
    """Evidence test for one piece of evidence: its pattern if it has one (type D), else its phrase."""
    if e.get("pattern"):
        return re.search(e["pattern"], chunk_text, re.I if e.get("nocase") else 0) is not None
    return chunk_has_evidence(chunk_text, e["phrase"])
