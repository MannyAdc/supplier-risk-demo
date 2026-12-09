"""Answers built by code from the findings, with no model call (specs/001 research R5).

two_years (task T012, User Story 1):
- Both filings "yes" or "no": the answer is "both", "only fiscal <year>" or "neither", with
  the years parsed from the question text, never the question's stored options (FR-011).
- A filing that is "not_searched" or "unclear": the answer is a refusal that names it. It
  is never counted as "no" (owner's approval, PR #19 review). A "yes" quote that was found
  is still shown.

many (task T014, User Story 2):
- The companies are exactly the "yes" filings whose quote passes (FR-003). There is no limit
  on how many.
- Every filing is named in its group: "No mention found in", "Unclear", "Not searched".
  Unclear and not-searched filings are never listed, and never called "no mention". The list
  covers only the filings that were searched (spec, edge cases).
- Clear "no" for every searched filing gives an empty list that names them, plus a plain
  caution line, not a refusal (owner's decision, option c, D23). No clear "yes" or "no" at
  all gives a refusal.

Each "yes" quote passed the quote check in the judge step, inside the chunk it cites. It is
checked again here against the filing text. A "yes" whose quote fails this second check
becomes "unclear" (FR-003): a refusal on the two-year path, not listed on the many path.
"""
from dataclasses import replace

from procrisk.agent import nodes
from procrisk.quotecheck import check_quote

# A "no" means the passages found do not show it, not that the filing never says it (D23).
EMPTY_LIST_CAUTION = "A search can miss a passage, so 'no mention found' is not proof."


def _recheck(findings: list, filing_texts: dict, check=check_quote) -> tuple[list, list[dict]]:
    """Findings with failed "yes" quotes turned into "unclear", and the checked quotes. `check` is
    Level 4's M7 quote check when given. The default keeps the old rule, which Level 3 uses."""
    out, checked = [], []
    for f in findings:
        if f.verdict == "yes":
            result = check(f.quote, filing_texts[f.accession])
            status = result.status
            if not result.found:
                f = replace(f, verdict="unclear", note="the quote failed the second quote check")
            else:
                # in_cited_chunk is true by construction: the judge step gives "yes" only when
                # the quote is inside the cited chunk. The scoring script reads this key.
                checked.append({"chunk_id": f.chunk_id, "quote": f.quote, "status": status,
                                "in_cited_chunk": True})
        out.append(f)
    return out, checked


def two_years(years: tuple, findings: list, filing_texts: dict, check=check_quote) -> tuple[dict, list[dict]]:
    """The reply and the checked quotes for a two-year mention question."""
    old, new = sorted(years)
    found_years = sorted(f.fiscal_year for f in findings)
    if found_years != [old, new]:
        raise ValueError(f"two-year answer needs one finding for each of {old} and {new}, got {found_years}")
    findings, checked = _recheck(findings, filing_texts, check)
    by_year = {f.fiscal_year: f for f in findings}
    reply_quotes = [{"chunk_id": q["chunk_id"], "quote": q["quote"]} for q in checked]
    verdicts = (by_year[old].verdict, by_year[new].verdict)
    if any(v not in ("yes", "no") for v in verdicts):
        reply = nodes.refuse([by_year[old], by_year[new]])
        return {**reply, "quotes": reply_quotes}, checked
    answer = {("yes", "yes"): "both", ("no", "yes"): f"only fiscal {new}",
              ("yes", "no"): f"only fiscal {old}", ("no", "no"): "neither"}[verdicts]
    return {"answer": answer, "value": None, "companies": [], "quotes": reply_quotes, "refused": False,
            "format_error": False}, checked


def outside(route, filings: list) -> dict:
    """A refusal for a fiscal year outside the 40 filings, naming the years held (spec edge case, T016)."""
    who = sorted(route.tickers) or sorted({f["ticker"] for f in filings})
    held = "; ".join(f"{t}: " + ", ".join(f"fiscal {y}" for y in sorted({f["fiscal_year"] for f in filings
                                                                         if f["ticker"] == t}))
                     for t in who)
    missing = sorted(y for y in route.years if y not in {f["fiscal_year"] for f in filings
                                                         if not route.tickers or f["ticker"] in route.tickers})
    text = (f"The question names fiscal {', '.join(str(y) for y in missing)}, which is outside the 40 filings "
            f"in this demo. Filings held: {held}.")
    return {"answer": text, "value": None, "companies": [], "quotes": [], "refused": True, "format_error": False}


def no_filing(route, filings: list) -> str:
    """The companies that a question for one year leaves out, because they have no filing for it. Empty if there are none."""
    if route.path != "many" or not route.years:
        return ""
    searched = {f["ticker"] for f in filings if f["accession"] in route.accessions}
    left = sorted({f["ticker"] for f in filings if not route.tickers or f["ticker"] in route.tickers} - searched)
    return f"No filing for fiscal {', '.join(map(str, route.years))} in this demo: {', '.join(left)}." if left else ""


def _names(findings) -> str:
    return ", ".join(f"{f.ticker} fiscal {f.fiscal_year}" for f in findings)


def many(findings: list, filing_texts: dict, check=check_quote) -> tuple[dict, list[dict]]:
    """The reply and the checked quotes for a many-companies question."""
    tickers = [f.ticker for f in findings]
    if len(tickers) != len(set(tickers)):
        raise ValueError(f"many-companies answer needs one finding per company, got {sorted(tickers)}")
    findings, checked = _recheck(findings, filing_texts, check)
    if not any(f.verdict in ("yes", "no") for f in findings):
        return nodes.refuse(findings), []   # nothing clear was found: refuse, naming every filing
    listed = [f for f in findings if f.verdict == "yes"]
    parts = [f"Companies whose filing mentions it: {', '.join(f.ticker for f in listed)}."] if listed else []
    for label, verdict in (("No mention found in", "no"), ("Unclear", "unclear"), ("Not searched", "not_searched")):
        group = [f for f in findings if f.verdict == verdict]
        if group:
            parts.append(f"{label}: {_names(group)}.")
    if not listed:
        parts.append(EMPTY_LIST_CAUTION)
    text = " ".join(parts)
    return {"answer": text, "value": None, "companies": [f.ticker for f in listed],
            "quotes": [{"chunk_id": q["chunk_id"], "quote": q["quote"]} for q in checked],
            "refused": False, "format_error": False}, checked
