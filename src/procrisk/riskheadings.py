"""Item 1A risk headings and the year-over-year compare (M4 task 3, research R2).

Headings come from a filing's raw HTML, because htmltext.py drops bold and italic (and it is a
Level 3 frozen file). Only blocks inside the stored Item 1A range of the plain text count, so
the Item finder already used for the chunks also decides where Item 1A is (it handles INTC's
cross-reference index).

A heading is a block of 25 to 600 characters that is one of:
- A: all bold or italic
- B: starts with a bold or italic run, as a run-in heading (CVX, F, MSFT). The run is the heading
- C: in a larger font than the body text of Item 1A (INTC)
Runs keep the HTML's own spacing. Bullet points, the Item 1A page header, group titles and intro
paragraphs are skipped. A heading split over two blocks (only page furniture between them) is
joined. 25 characters is the quote check's minimum. A heading joined across a page break is not
one passage in the plain text, so its quote check fails (one such heading in the 40 filings,
PR #92 review, finding 2).

Two years are compared by word overlap, one to one, after exact twins. The settings were set on
a hand-checked sample (AAPL, BA, JPM) and the run on all 20 companies, research R2. No model is
used.
"""
import re
import warnings
from collections import Counter
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

MIN_CHARS, MAX_CHARS = 25, 600
THRESHOLD = 0.2          # word overlap needed to call two headings the same risk
PART = 0.5               # with this overlap to any changed heading of the other year, a heading is part of a split or a merge, not new
MIN_UNCHANGED = 1 / 3    # below this share of unchanged headings, the year is not compared (JPM)
MIN_HEADINGS = 10        # fewer headings in a year: not compared

BLOCK = {"p", "div", "td", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}
BULLETS = ("▪", "•", "●", "◦")
STOP = set("the a an and or of to in on for by with our we us is are be could may can will its it that this "
           "from as at any not have has which other including their such been if".split())

# The columns of the three tables, in order (db/schema.sql, data-model.md).
TABLES = {
    "risk_headings": ("ticker", "accession", "fiscal_year", "position", "text"),
    "risk_changes": ("ticker", "kind", "heading_text", "fiscal_year", "accession", "similarity", "check_passed"),
    "risk_compare_status": ("ticker", "status", "reason", "unchanged", "total"),
}


@dataclass
class Heading:
    text: str
    position: int             # where it starts in the filing's plain text


@dataclass
class Change:
    text: str
    similarity: float         # the best word overlap with any heading of the other year


@dataclass
class Compare:
    status: str               # compared or not_compared
    reason: str | None
    unchanged: int
    total: int
    added: list = field(default_factory=list)
    removed: list = field(default_factory=list)


# ---- finding headings ----

def _style(el):
    return (el.get("style") or "").lower().replace(" ", "")


def _emphasis(el):
    if el.name in ("b", "strong", "i", "em"):
        return True
    st = _style(el)
    return bool(re.search(r"font-weight:(bold|bolder|[6-9]00)", st) or "font-style:italic" in st)


def _size(el):
    m = re.search(r"font-size:([\d.]+)pt", _style(el))
    return float(m.group(1)) if m else None


def _runs(block):
    """(raw text, bold or italic, font size) for each piece of text in a block. The raw text
    keeps the HTML's own spacing, so "results" + "." stays "results." (PR #92 review, finding 2)."""
    out = []
    for s in block.find_all(string=True):
        emph, size, p = False, None, s.parent
        while p is not None and p is not block.parent:
            emph = emph or _emphasis(p)
            if size is None:
                size = _size(p)
            p = p.parent
        out.append((str(s), emph, size))
    return out


def _join(raws):
    """Runs joined as the HTML has them, with white space collapsed to one space."""
    return " ".join("".join(raws).split())


def _blocks(html):
    """The innermost block elements, in document order, as lists of runs."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(html, "lxml")
    out = []
    for el in soup.find_all(BLOCK):
        if el.find(BLOCK):
            continue
        runs = _runs(el)
        if any(t.strip() for t, _, _ in runs):
            out.append(runs)
    return out


def _locate(text, block_text, cursor, window=20000):
    """Where the block's words start in the plain text, from `cursor`, or None. Table cell bars
    and line breaks between words are allowed. Whole words only (PR #92 review, finding 9)."""
    words = re.findall(r"\S+", block_text)
    if not words:
        return None
    pattern = r"\s*(?:\|\s*)?".join(re.escape(w) for w in words)
    if words[0][0].isalnum():
        pattern = r"(?<!\w)" + pattern
    if words[-1][-1].isalnum():
        pattern += r"(?!\w)"
    m = re.compile(pattern).search(text, cursor, min(len(text), cursor + window))
    return m.start() if m else None


# Not risks (PR #92 review, finding 4): the "Item 1A" page header (F), anything that names
# "risk factors" (CVX's upper-case group titles, INTC's "Risk Factors and Other Key Information",
# the NVDA and JPM intro paragraphs), group titles that start with "Risks related to" (NVDA, LMT,
# PFE, JNJ), and short group titles that end in "Risks" (AMD, AAPL, AMZN, PFE). Real headings can
# also end in "risks" without a stop (CVX) or be written in Title Case (AMZN, "We Face
# Significant Inventory Risk"), so that last rule needs 6 words or fewer, no "We" or "Our", and
# no closing colon (JNJ's run-in label "Inflation and currency devaluation risks:" is a risk).
_NOT_A_RISK = re.compile(r"(?i)^item\s*1a\b|\brisk factors\b|^risks? (related|relating) to\b|^information about (our|the) executive officers\b")
_GROUP_TITLE = re.compile(r"(?i)\brisks$")


def _not_a_risk(h):
    words = h.split()
    return bool(_NOT_A_RISK.search(h) or (_GROUP_TITLE.search(h) and len(words) <= 6
                                          and words[0].lower() not in ("we", "our")))
# Page furniture between the two halves of a split heading (BA FY2024).
_FURNITURE = re.compile(r"(?i)^(page\s*)?\d+$|^table of contents$")


def _heading_text(runs, body_size):
    text = _join(t for t, _, _ in runs)
    chars = sum(len(t.strip()) for t, _, _ in runs)
    emph = sum(len(t.strip()) for t, e, _ in runs if e)
    sizes = Counter()
    for t, _, size in runs:
        sizes[size] += len(t.strip())
    size = sizes.most_common(1)[0][0]
    lead = []
    for t, e, _ in runs:
        if t.strip() and not e:
            break
        lead.append(t)
    lead = _join(lead)
    if MIN_CHARS <= len(text) <= MAX_CHARS and emph / chars >= 0.9:
        return text                                                  # A
    if MIN_CHARS <= len(text) <= MAX_CHARS and body_size and size and size > body_size:
        return text                                                  # C
    if MIN_CHARS <= len(lead) <= MAX_CHARS and len(lead) < len(text):
        return lead                                                  # B
    return None


def find_headings(html, text: str, start: int, end: int) -> list:
    """The risk headings of one filing. `text` is its stored plain text and [start, end) its
    Item 1A range (from the chunks)."""
    cursor, inside = 0, []
    for runs in _blocks(html):
        pos = _locate(text, _join(t for t, _, _ in runs), cursor)
        if pos is None:
            continue
        cursor = pos + 1
        if start <= pos < end:
            inside.append((pos, runs))
    sizes = Counter()
    for _, runs in inside:
        for t, _, size in runs:
            sizes[size] += len(t.strip())
    body = sizes.most_common(1)[0][0] if sizes else None
    cands, last = [], -1        # last: the block index of the last candidate
    for i, (pos, runs) in enumerate(inside):
        h = _heading_text(runs, body)
        if h is None or h.startswith(BULLETS):
            continue
        # A heading split over two blocks: the second part starts in lower case, the first has
        # no closing stop, and only page furniture lies between them (PR #92 review, finding 1).
        between = [_join(t for t, _, _ in r) for _, r in inside[last + 1:i]] if cands else []
        joined = cands[-1].text + " " + h if cands else ""
        if (cands and h[:1].islower() and not cands[-1].text.endswith((".", "?", "!"))
                and all(_FURNITURE.match(b) for b in between) and len(joined) <= MAX_CHARS):
            cands[-1] = Heading(joined, cands[-1].position)
        else:
            cands.append(Heading(h, pos))
        last = i
    # Titles are dropped after the joins, so the second half of a dropped title goes with it.
    return [h for h in cands if not _not_a_risk(h.text)]


# ---- the compare ----

def _stem(w):
    """A small suffix stripper. "es" goes only after s, x, z, ch or sh, then a final e or y
    goes, so change and changes, price and prices, company and companies match (PR #92 review,
    finding 6)."""
    if w.endswith("ss"):
        return w
    for suffix in ("ations", "ation", "ings", "ing", "ies", "ed", "es", "s", "ly"):
        if suffix == "es" and not re.search(r"(s|x|z|ch|sh)es$", w):
            continue
        if w.endswith(suffix) and len(w) - len(suffix) >= 4:
            w = w[: -len(suffix)]
            break
    if w[-1:] in ("e", "y") and len(w) > 4 and not w.endswith("ss"):
        w = w[:-1]
    return w


def _words(s):
    ws = re.findall(r"[a-z0-9]+", s.lower().replace("’", "'"))
    return {_stem(w) for w in ws if w not in STOP and len(w) > 1}


def similarity(a: str, b: str) -> float:
    """Word overlap (Jaccard) of the stemmed words, without small common words."""
    wa, wb = _words(a), _words(b)
    return len(wa & wb) / len(wa | wb) if wa | wb else 0.0


def compare(old: list, new: list) -> Compare:
    """Headings of the earlier and the later year, as text. A heading printed more than once
    counts once (PR #92 review, finding 3)."""
    old, new = list(dict.fromkeys(old)), list(dict.fromkeys(new))
    unchanged = len(set(old) & set(new))
    total = max(len(old), len(new))
    if min(len(old), len(new)) < MIN_HEADINGS:
        return Compare("not_compared", f"fewer than {MIN_HEADINGS} headings found in one year", unchanged, total)
    if unchanged < MIN_UNCHANGED * total:
        return Compare("not_compared", f"most headings were reworded ({unchanged} of {total} unchanged), "
                                       "so a word compare is not reliable", unchanged, total)
    old_left, new_left = list(old), list(new)
    for h in list(new_left):                       # exact twins first
        if h in old_left:
            old_left.remove(h)
            new_left.remove(h)
    pairs = sorted(((similarity(o, n), i, j) for i, o in enumerate(old_left) for j, n in enumerate(new_left)),
                   key=lambda p: (-p[0], p[1], p[2]))
    used_old, used_new = set(), set()
    for s, i, j in pairs:
        if s < THRESHOLD:
            break
        if i in used_old or j in used_new:
            continue
        used_old.add(i)
        used_new.add(j)

    def best(h, others):
        return max((similarity(h, o) for o in others), default=0.0)

    # Only headings that changed can be part of a split. A new risk worded like an unchanged one stays new.
    added = [Change(n, best(n, old)) for j, n in enumerate(new_left) if j not in used_new and best(n, old_left) < PART]
    removed = [Change(o, best(o, new)) for i, o in enumerate(old_left) if i not in used_old and best(o, new_left) < PART]
    return Compare("compared", None, unchanged, total, added, removed)


# ---- storage ----

def save_all(conn, headings: list, changes: list, statuses: list) -> None:
    """Replace the three tables with one run, in one transaction. A failure rolls it all back."""
    rows = {"risk_headings": headings, "risk_changes": changes, "risk_compare_status": statuses}
    try:
        for table in TABLES:
            conn.execute(f"DELETE FROM {table}")
        with conn.cursor() as cur:
            for table, cols in TABLES.items():
                if rows[table]:
                    cur.executemany(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})",
                                    [tuple(r[c] for c in cols) for r in rows[table]])
        conn.commit()
    except Exception:
        conn.rollback()
        raise
