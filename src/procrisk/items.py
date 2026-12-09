"""Split 10-K plain text (one block per line, see htmltext.py) into Items.

Three layouts are handled. Each section records which method found it.

1. "headings": the normal layout. A table of contents lists the Items, then the
   body repeats each "Item N." heading. Some filings also repeat the Item as a
   running page header. The body starts at the first "Item 1" heading that is
   followed by real text (a table-of-contents entry is followed by almost none).
   From there, Items are accepted in increasing order only, so running headers
   and backward references are ignored.

2. "relocated": the filing keeps the Item 7 or Item 8 heading in place but puts
   only a pointer under it. Chevron, Exxon and JPMorgan print MD&A and the
   financial statements in a separate section after Part III. Ford and Nvidia put
   the financial statements under Item 15. If Item 7 is very short, the parser
   moves it to the first MD&A title later in the document. If Item 8 is very
   short, it moves it to the auditor's report that is followed by the financial
   statements (an auditor's report on internal control alone does not count).

3. "cross_reference_index": the filing has no Item headings in the body. It has a
   "Form 10-K Cross-Reference Index" that maps each Item to page numbers (Intel).
   The parser reads the page number printed at the bottom of each page, then
   gives each page the Item that lists it. When several Items list the same page
   (Intel lists pages 3-24 under Item 1 and 18-29 under Item 7), the Item with the
   fewest pages wins, as it is the more specific one. Pages no Item lists are
   marked "other".
"""
import re
from dataclasses import dataclass

TITLES = {
    "1": "Business", "1A": "Risk Factors", "1B": "Unresolved Staff Comments",
    "1C": "Cybersecurity", "2": "Properties", "3": "Legal Proceedings",
    "4": "Mine Safety Disclosures",
    "5": "Market for Registrant's Common Equity and Related Matters", "6": "[Reserved]",
    "7": "Management's Discussion and Analysis",
    "7A": "Quantitative and Qualitative Disclosures About Market Risk",
    "8": "Financial Statements and Supplementary Data",
    "9": "Changes in and Disagreements with Accountants", "9A": "Controls and Procedures",
    "9B": "Other Information",
    "9C": "Disclosure Regarding Foreign Jurisdictions that Prevent Inspections",
    "10": "Directors, Executive Officers and Corporate Governance",
    "11": "Executive Compensation", "12": "Security Ownership",
    "13": "Certain Relationships and Related Transactions",
    "14": "Principal Accountant Fees and Services",
    "15": "Exhibits and Financial Statement Schedules", "16": "Form 10-K Summary",
    "cover": "Cover page and table of contents", "other": "Not mapped to an Item",
}

_HEADING = re.compile(
    # The title after "Item 7" must start with a capital letter (case-sensitive
    # part), so "Item 7A of this report provides ..." is not a heading.
    r"^(?:part\s+[ivx]+\W{0,3}\s*)?item\s*(\d{1,2})\s*([a-d])?\s*(?:[.:|\-\u2013\u2014]|$|(?-i:\s+[A-Z\[(]))",
    re.I)
_SENTENCE_WORDS = re.compile(r"\b(is|are|was|see|contains|included|incorporated|refer|pursuant)\b")
_MDA_TITLE = re.compile(r"^management.s discussion and analysis", re.I)
_AUDITOR = re.compile(r"^report of independent registered public accounting firm", re.I)
_TOC_ROW = re.compile(r"(\|\s*\d{1,3}|\s\d{1,3})\s*$")   # ends with a page number
_AFTER_STATEMENTS = re.compile(r"^(signatures|exhibit index|index to exhibits|glossary of terms\b.*)$", re.I)
_STATEMENT = re.compile(r"^consolidated (balance sheets?|statements? of)", re.I)
_XREF_INDEX =re.compile(r"^form 10-k cross-reference index$", re.I)
_PAGE_REF = re.compile(r"\bpages?\s+(\d[\d\s,\-–]*)", re.I)
# A page footer is a number alone, or a short section name and the number in one
# table row ("Supplemental Details | 117").
_PAGE_FOOTER = re.compile(r"^(?:[^|]{1,60}\|\s*)?(\d{1,3})$")

BODY_MIN_CHARS = 2000      # text after a real "Item 1" heading, before the next Item
RELOCATE_MAX_CHARS = 1500  # Item 7 or 8 shorter than this is treated as a pointer


@dataclass
class Section:
    item: str
    title: str
    start: int   # first line index
    end: int     # line index after the last line
    method: str


def item_key(line: str) -> str | None:
    """'Item 1A. Risk Factors' -> '1A'. None if the line is not an Item heading."""
    if len(line) > 260 or _SENTENCE_WORDS.search(line):
        return None
    m = _HEADING.match(line)
    if not m:
        return None
    return m.group(1).lstrip("0") + (m.group(2) or "").upper()


def _order(key: str) -> int:
    m = re.fullmatch(r"(\d+)([A-D]?)", key)
    return int(m.group(1)) * 10 + (" ABCD".index(m.group(2) or " "))


def split_items(text: str) -> list[Section]:
    lines = text.split("\n")
    sections = _by_headings(lines)
    if sections is None:
        sections = _by_cross_reference(lines)
    if sections is None:
        return [Section("other", TITLES["other"], 0, len(lines), "none")]
    return sections


def _by_headings(lines: list[str]) -> list[Section] | None:
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line) + 1)
    cands = [(i, k) for i, k in ((i, item_key(l)) for i, l in enumerate(lines)) if k]

    def chars_until_next_item(n: int) -> int:
        i, key = cands[n]
        for j, other in cands[n + 1:]:
            if other != key:
                return offsets[j] - offsets[i]
        return offsets[-1] - offsets[i]

    start_n = next((n for n, (_, k) in enumerate(cands)
                    if k in ("1", "1A") and chars_until_next_item(n) >= BODY_MIN_CHARS), None)
    if start_n is None:
        return None
    accepted, current = [], -1
    for i, key in cands[start_n:]:
        if _order(key) > current:
            accepted.append((i, key))
            current = _order(key)
    sections = []
    if accepted[0][0] > 0:
        sections.append(Section("cover", TITLES["cover"], 0, accepted[0][0], "headings"))
    for n, (i, key) in enumerate(accepted):
        end = accepted[n + 1][0] if n + 1 < len(accepted) else len(lines)
        sections.append(Section(key, TITLES.get(key, lines[i][:80]), i, end, "headings"))
    return _relocate(lines, offsets, sections)


def _carve(sections: list[Section], item: str, start: int, end: int) -> list[Section]:
    """Give lines [start, end) to `item`, cut out of the section that holds `start`."""
    out = []
    for s in sections:
        if s.start <= start < s.end:
            end = min(end, s.end)
            if s.start < start:
                out.append(Section(s.item, s.title, s.start, start, s.method))
            out.append(Section(item, TITLES[item], start, end, "relocated"))
            if end < s.end:
                out.append(Section(s.item, s.title, end, s.end, s.method))
        else:
            out.append(s)
    return out


def _starts_statements(lines: list[str], i: int) -> bool:
    """True if an auditor's report at line i is followed by the financial statements
    before the next Item heading."""
    for line in lines[i + 1:i + 250]:
        if item_key(line):
            return False
        if _STATEMENT.match(line) and len(line) < 120:
            return True
    return False


def _relocate(lines, offsets, sections: list[Section]) -> list[Section]:
    by_item = {s.item: s for s in sections}
    s7, s8 = by_item.get("7"), by_item.get("8")

    def short(s):
        return s is not None and offsets[s.end] - offsets[s.start] < RELOCATE_MAX_CHARS

    def next_start(i):
        return next((s.start for s in sections if s.start > i), len(lines))

    def is_mda(i):   # an MD&A title line, not a table-of-contents row with a page number
        return bool(_MDA_TITLE.match(lines[i])) and len(lines[i]) < 150 and not _TOC_ROW.search(lines[i])

    def statements_end(fs):
        limit = next_start(fs)
        return next((i for i in range(fs + 1, limit)
                     if len(lines[i]) < 60 and _AFTER_STATEMENTS.match(lines[i])), limit)

    search_8_from = s8.end if s8 else len(lines)
    if short(s7):
        mda = next((i for i in range(s7.end, len(lines)) if is_mda(i)), None)
        if mda is not None:
            # MD&A pages often repeat the title as a page header: the auditor's
            # report is searched for after the last of them.
            search_8_from = max(i for i in range(mda, len(lines)) if is_mda(i))
            fs = _find_auditor(lines, search_8_from) if short(s8) else None
            sections = _carve(sections, "7", mda, fs if fs is not None else next_start(mda))
    if short(s8):
        fs = _find_auditor(lines, search_8_from)
        if fs is not None:
            # The moved Item 8 stops at Signatures, the Exhibit Index or a
            # glossary, so those pages keep the Item they were in.
            sections = _carve(sections, "8", fs, statements_end(fs))
    return sections


def _find_auditor(lines: list[str], start: int) -> int | None:
    return next((i for i in range(start, len(lines))
                 if _AUDITOR.match(lines[i]) and _starts_statements(lines, i)), None)


def _parse_pages(spec: str) -> set[int]:
    pages = set()
    for part in re.split(r"\s*,\s*", spec.strip()):
        m = re.fullmatch(r"(\d+)\s*[\-–]\s*(\d+)", part)
        if m:
            pages.update(range(int(m.group(1)), int(m.group(2)) + 1))
        elif part.isdigit():
            pages.add(int(part))
    return pages


def read_cross_reference(lines: list[str]) -> dict[str, set[int]] | None:
    start = next((i for i, l in enumerate(lines) if _XREF_INDEX.match(l)), None)
    if start is None:
        return None
    pages: dict[str, set[int]] = {}
    key = None
    for line in lines[start + 1:]:
        k = item_key(line)
        if k:
            key = k
            pages.setdefault(key, set())
        if key:
            for spec in _PAGE_REF.findall(line):
                pages[key] |= _parse_pages(spec)
    return pages


def page_footers(lines: list[str]) -> list[tuple[int, int]]:
    """Longest chain of page-number lines 1, 2, 3 ... in document order.

    Returns (line index, page number). A gap of one missing number is allowed.
    Table-of-contents page references are not in the chain because they are
    not in increasing order next to the real footers.
    """
    best: dict[int, tuple[int, list]] = {}  # page number -> (chain length, chain)
    top: tuple[int, list] = (0, [])
    for i, line in enumerate(lines):
        m = _PAGE_FOOTER.match(line)
        if not m:
            continue
        n = int(m.group(1))
        prev = max((best.get(n - 1, (0, [])), best.get(n - 2, (0, []))), key=lambda t: t[0])
        cand = (prev[0] + 1, prev[1] + [(i, n)])
        # ">=": of two equal chains, keep the later one. The real footers come
        # after the table of contents, whose page references can start a chain too.
        if cand[0] >= best.get(n, (0, []))[0]:
            best[n] = cand
            if cand[0] >= top[0]:
                top = cand
    return top[1]


def _by_cross_reference(lines: list[str]) -> list[Section] | None:
    index = read_cross_reference(lines)
    footers = page_footers(lines)
    if not index or len(footers) < 10:
        return None
    page_item = {}
    for page in range(1, footers[-1][1] + 2):
        owners = [k for k, ps in index.items() if page in ps]
        if owners:
            page_item[page] = min(owners, key=lambda k: (len(index[k]), _order(k)))
    line_item = []
    f = 0
    for i in range(len(lines)):
        while f < len(footers) and footers[f][0] < i:
            f += 1
        page = footers[f][1] if f < len(footers) else footers[-1][1] + 1
        line_item.append(page_item.get(page, "other"))
    sections = []
    start = 0
    for i in range(1, len(lines) + 1):
        if i == len(lines) or line_item[i] != line_item[start]:
            key = line_item[start]
            sections.append(Section(key, TITLES.get(key, key), start, i, "cross_reference_index"))
            start = i
    return sections
