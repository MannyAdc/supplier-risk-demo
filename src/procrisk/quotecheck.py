"""Check that a quoted passage really appears in the filing text.

What this proves: the quote exists in the filing. What it does NOT prove: that
the quote supports the answer. That needs a separate judgment (human or model).

Matching rules, strictest first:
- "exact": the quote is a substring of the filing text as stored.
- "normalized": it matches after normalize() (straight quotes and hyphens, one
  space for any white space, table cell bars removed). Case must still match.
- "fragments": the quote uses "..." (or "[...]") and every fragment matches in
  order, each fragment long enough on its own and at most MAX_GAP characters
  after the previous one. Reported separately, as it is weaker.
- "not_found".

A match must start and end on a word boundary: a quote that cuts a number or a
word in half ("$391,03" for "$391,035") does not count.

A quote shorter than MIN_CHARS (after normalizing) is refused as "too_short",
since a few common words appear in every filing. So is a quote with fewer than
MIN_WORD_CHARS letters and digits, such as a signature line of underscores or a
dot leader, which every filing also holds (whole-project check, 6 Dec 2026).
"""
import re
from dataclasses import dataclass

from .htmltext import normalize

MIN_CHARS = 25
MIN_WORD_CHARS = MIN_CHARS // 2   # letters and digits a quote needs
MAX_GAP = 300
_ELLIPSIS = re.compile(r"\s*\[?\s*\.{3,}\s*\]?\s*")
_OUTER_QUOTES = "\"'"


@dataclass
class QuoteResult:
    status: str               # exact, normalized, fragments, across_page_header (check_quote_m7 only), not_found, too_short
    char_start: int | None    # position in the stored text (exact matches only)

    @property
    def found(self) -> bool:
        # "across_page_header" comes only from check_quote_m7 (M7, Level 4 only).
        return self.status in ("exact", "normalized", "fragments", "across_page_header")


def _inside_number(text: str, at: int) -> bool:
    """Is this position inside a number such as 391,035, 19.8 or .75, also next to its comma or point?"""
    return bool(re.match(r"[\s$(]\.\d", text[max(0, at - 2):at + 1])) or any(re.match(r"\d[.,]\d", text[max(0, i):i + 3]) for i in (at - 2, at - 1))


def _bounded_find(text: str, q: str, start: int = 0, end: int | None = None) -> int:
    """First position >= start where q occurs and does not cut a word or number."""
    limit = len(text) if end is None else end
    pos = text.find(q, start, limit + len(q) if end is not None else len(text))
    while pos >= 0:
        before = text[pos - 1] if pos > 0 else " "
        after = text[pos + len(q)] if pos + len(q) < len(text) else " "
        ok_start = not (q[0].isalnum() and before.isalnum())
        ok_end = not (q[-1].isalnum() and after.isalnum())
        if ok_start and ok_end and not (_inside_number(text, pos) or _inside_number(text, pos + len(q))):
            return pos
        pos = text.find(q, pos + 1, limit + len(q) if end is not None else len(text))
    return -1


def too_short_reason(quote: str) -> str | None:
    """Why a quote is "too_short", in plain words, or None when it is long enough. check_quote and the
    Level 3 and 4 log both use this, so they measure the same text."""
    nq = normalize((quote or "").strip()).strip(_OUTER_QUOTES).strip()
    if len(nq) < MIN_CHARS:
        return f"quote too short (under {MIN_CHARS} characters)"
    if len(re.sub(r"[\W_]", "", nq)) < MIN_WORD_CHARS:
        return f"quote has under {MIN_WORD_CHARS} letters and digits"
    return None


def check_quote(quote: str, filing_text: str, normalized_text: str | None = None) -> QuoteResult:
    raw = (quote or "").strip()
    nq = normalize(raw).strip(_OUTER_QUOTES).strip()
    if too_short_reason(raw):
        return QuoteResult("too_short", None)
    q = raw.strip("\"'“”‘’").strip()
    at = _bounded_find(filing_text, q) if q else -1
    if at >= 0:
        return QuoteResult("exact", at)
    nt = normalized_text if normalized_text is not None else normalize(filing_text)
    if _bounded_find(nt, nq) >= 0:
        return QuoteResult("normalized", None)
    parts = [p.strip() for p in _ELLIPSIS.split(nq)]
    parts = [p for p in parts if re.search(r"[A-Za-z0-9]", p)]
    if len(parts) > 1 and all(len(p) >= MIN_CHARS for p in parts):
        pos = _bounded_find(nt, parts[0])
        while pos >= 0:
            if _fragments_follow(nt, parts[1:], pos + len(parts[0])):
                return QuoteResult("fragments", None)
            pos = _bounded_find(nt, parts[0], pos + 1)
    return QuoteResult("not_found", None)


def _fragments_follow(nt: str, parts: list[str], pos: int) -> bool:
    for p in parts:
        nxt = _bounded_find(nt, p, pos, pos + MAX_GAP)
        if nxt < 0:
            return False
        pos = nxt + len(p)
    return True


# --- M7, Level 4 only (specs/006-judge-fix/plan.md, section 3 item 2) -------------------------------
# check_quote above does not change, so Levels 0 to 3, the API and the profiles keep the old rules.

_TOC = "table of contents"
_PAGE_NUMBER = re.compile(r"^\s*\d{1,3}\s*$")


# Words that cannot end a sentence, so the sentence goes on after them, also before a name or a number.
_OPEN = frozenset("a an and as at by for from if in into its of on or our than that the their to upon with".split())


def _goes_on(before: str, after: str) -> bool:
    """Does a sentence go on from the line before a page header to the line after it? Never in a table, and
    never after a sentence or a list intro ends. Otherwise when the next line starts with a small letter, or
    when the line before ends with a word that cannot end a sentence, such as "to" (D100)."""
    b, a = before.rstrip(), after.lstrip()
    if not (b and a) or "|" in b or "|" in a or b[-1] in ".!?:;":
        return False
    return a[0].islower() or b.split()[-1].lower() in _OPEN


def strip_page_headers(text: str) -> str:
    """The text without the page headers that cut a sentence in two: a line that is only "Table of
    Contents", and a line of 1 to 3 digits directly before or after it. A header between two separate
    statements stays, so they never become one quote. Other digit-only lines (table values) stay."""
    lines = text.split("\n")
    drop = set()
    for i, line in enumerate(lines):
        if line.strip().lower() != _TOC:
            continue
        block = {i} | {j for j in (i - 1, i + 1) if 0 <= j < len(lines) and _PAGE_NUMBER.match(lines[j])}
        lo, hi = min(block) - 1, max(block) + 1
        while lo >= 0 and not lines[lo].strip():
            lo -= 1
        while hi < len(lines) and not lines[hi].strip():
            hi += 1
        if lo >= 0 and hi < len(lines) and _goes_on(lines[lo], lines[hi]):
            drop |= block
    return text if not drop else "\n".join(ln for i, ln in enumerate(lines) if i not in drop)


def check_quote_m7(quote: str, filing_text: str, normalized_text: str | None = None) -> QuoteResult:
    """check_quote, and when it finds nothing, the same check on the text without page headers. A match
    there is "across_page_header", reported apart from the stricter results. A "..." quote that matches
    only across a header keeps its weaker label, "fragments"."""
    first = check_quote(quote, filing_text, normalized_text)
    if first.found or first.status == "too_short":
        return first
    stripped = strip_page_headers(filing_text)
    if stripped != filing_text:
        second = check_quote(quote, stripped)
        if second.status == "fragments":
            return second
        if second.found:
            return QuoteResult("across_page_header", None)
    return first
