"""The answer of the many-companies two-year path, built by code (M6, research R4, decision 7, D78).

For each company that holds both years, code reads the judge's verdict on its two filings and the
relation: both, older_only, newer_only or either. A verdict that is "unclear" or "not_searched" is
never read as "no" (as in Level 3). Instead, every possible reading of it is tried:
- the company fits when every reading fits the relation
- it does not fit when no reading fits
- otherwise it is "not decided", and the answer says so

Companies that hold only one of the two years, or neither, are listed apart as not compared, so a
missing company is never read as "no" (decision 7). Each "yes" quote is checked again against the
filing text, as in Level 3. No model call.

`checked_no` builds the checked "no" of the Level 2 path (M6 task T7, D81).
"""
from procrisk.agent import nodes
from procrisk.agent.assemble import _recheck
from procrisk.quotecheck import check_quote

# A "no" means the passages found do not show it, not that the filing never says it (D23).
EMPTY_CAUTION = "A search can miss a passage, so 'do not fit' is not proof."
ONE_YEAR_CAUTION = ("A company listed here was found in one year only. 'Not in the other year' means the "
                    "passages found there did not show it, which is not proof.")
COST_NOTE = "question cost limit reached"    # set by graph4 when the question's cost limit stops judging (D78)

RULES = {
    "both": lambda old, new: old and new,
    "older_only": lambda old, new: old and not new,
    "newer_only": lambda old, new: new and not old,
    "either": lambda old, new: old or new,
}


def _readings(verdict: str) -> list:
    return [True] if verdict == "yes" else [False] if verdict == "no" else [True, False]


def fit(relation: str, old: str, new: str) -> str:
    """ "yes", "no" or "not decided" for one company, from its two verdicts."""
    results = {RULES[relation](o, n) for o in _readings(old) for n in _readings(new)}
    return "yes" if results == {True} else "no" if results == {False} else "not decided"


def _lead(relation: str, years: tuple) -> str:
    """The start of the list sentence, before the colon."""
    if years:
        old, new = (f"fiscal {y}" for y in years)
        where = {"both": f"in both {old} and {new}", "older_only": f"in {old} but not in {new}",
                 "newer_only": f"in {new} but not in {old}", "either": f"in {old} or {new}"}[relation]
        return f"Companies whose filing mentions it {where}"
    return {"both": "Companies whose two newest filings both mention it",
            "older_only": "Companies whose older filing of the two newest mentions it but whose newer one does not",
            "newer_only": "Companies whose newer filing of the two newest mentions it but whose older one does not",
            "either": "Companies where at least one of the two newest filings mentions it"}[relation]


def _years_line(pairs, by_acc) -> str:
    """With no years named, each company's own two years (PR #148 review)."""
    each = [f"{t} fiscal {by_acc[old].fiscal_year} and {by_acc[new].fiscal_year}" for t, old, new in pairs]
    return f"Years compared: {', '.join(each)}."


def _apart_lines(not_compared) -> list[str]:
    lines, by_holds = [], {}
    for ticker, holds in not_compared:
        by_holds.setdefault(tuple(holds), []).append(ticker)
    for holds, tickers in sorted(by_holds.items(), key=lambda kv: (len(kv[0]), kv[0])):
        if holds:
            lines.append(f"Not compared, holding only {', '.join(f'fiscal {y}' for y in holds)}: {', '.join(tickers)}.")
        else:
            lines.append(f"Not compared, holding neither year: {', '.join(tickers)}.")
    return lines


def many_two_years(relation: str, years: tuple, pairs, not_compared, findings: list,
                   filing_texts: dict, check=check_quote) -> tuple[dict, list[dict]]:
    """The reply and the checked quotes. `years` is empty when each company's two newest filings were used.
    `check` is the M7 quote check when the judge is "m7" (graph4.quote_rules)."""
    if relation not in RULES:
        raise ValueError(f"unknown relation {relation!r}")
    by_acc = {f.accession: f for f in findings}
    missing = [t for t, old, new in pairs if old not in by_acc or new not in by_acc]
    if missing:
        raise ValueError(f"the two-year answer needs both filings of each company, missing for {missing}")
    findings, checked = _recheck(findings, filing_texts, check)
    by_acc = {f.accession: f for f in findings}
    groups = {"yes": [], "no": [], "not decided": []}
    for t, old, new in pairs:
        groups[fit(relation, by_acc[old].verdict, by_acc[new].verdict)].append(t)
    apart = _apart_lines(not_compared)
    compared = [by_acc[a] for _, old, new in pairs for a in (old, new)]
    quotes = [{"chunk_id": q["chunk_id"], "quote": q["quote"]} for q in checked]
    not_compared_out = [{"ticker": t, "holds": list(h)} for t, h in not_compared]
    if not any(f.verdict in ("yes", "no") for f in compared):
        reply = nodes.refuse(compared)       # nothing clear was found: refuse, naming every filing
        reply = {**reply, "answer": " ".join([reply["answer"]] + apart), "not_decided": groups["not decided"],
                 "not_compared": not_compared_out}
        return reply, []
    parts = []
    if groups["yes"]:
        parts.append(f"{_lead(relation, years)}: {', '.join(groups['yes'])}.")
    if groups["no"]:
        parts.append(f"Do not fit: {', '.join(groups['no'])}.")
    if groups["not decided"]:
        parts.append(f"Not decided, because a filing was unclear or not searched: {', '.join(groups['not decided'])}.")
    if not years:
        parts.append(_years_line(pairs, by_acc))
    parts += apart
    if not groups["yes"]:
        parts.append(EMPTY_CAUTION)
    elif relation in ("older_only", "newer_only"):
        parts.append(ONE_YEAR_CAUTION)        # each listed company rests on one "no" (PR #148 review)
    return {"answer": " ".join(parts), "value": None, "companies": groups["yes"],
            "not_decided": groups["not decided"], "not_compared": not_compared_out, "quotes": quotes,
            "refused": False, "format_error": False}, checked


def checked_no_used(steps) -> bool:
    """True when a checked "no" replaced the Level 2 refusal. The API and the run log then drop the
    refusing model's quotes, which they would otherwise take from the answer step (PR #151 review).
    It lives here, not in graph4, so the API can import it at start without the graph."""
    return any(s.get("kind") == "checked_no" and s.get("outputs", {}).get("used") for s in steps)


def checked_no(ticker: str, year: int, terms: list) -> dict:
    """The checked "no" on the Level 2 path (M6 task T7, the owner's choice B, D81).

    graph4 uses it only after the model refused on the Level 2 path, when the question text and the
    router name the same one filing and none of the router's words appear anywhere in its text (see
    `graph4.checked_no`). The first sentence is true for any kind of question, so it never claims an
    answer it does not have (PR #151 review, finding 3). The answer names the words, so a reader can
    judge them, and says what the count cannot see. It has no quote: no passage shows that a word is
    missing. `checked_no` lets the scorer read it on purpose.
    """
    words = ", ".join(f'"{t}"' for t in terms)
    return {"answer": f"None of these words appear anywhere in the text this tool holds of {ticker}'s fiscal "
                      f"{year} 10-K: {words}. The count also takes endings such as a plural, but a mention "
                      f"in other words would not be found.",
            "value": None, "companies": [], "quotes": [], "refused": False, "format_error": False,
            "checked_no": True}
