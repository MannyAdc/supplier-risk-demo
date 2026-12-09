"""Turn a 10-K HTML (inline XBRL) document into plain text, one block per line.

Block elements (paragraphs, divs, table rows, list items) become lines. Inline
elements (links, bold, spans) stay inside their line. This matters: a link such as
"see Item 1A" inside a sentence must not become its own line, or the Item parser
would take it for a heading.

Hidden content (display:none, which holds the inline XBRL header) is removed.
Table cells in one row are joined with " | " so a row stays readable.
"""
import re
import unicodedata
import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

_BLOCK = ["p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table",
          "section", "article", "ul", "ol", "center", "blockquote", "pre", "hr"]
_HIDDEN = re.compile(r"display\s*:\s*none", re.I)
_SPACES = re.compile(r"[ \t\r\f\v  -   　]+")
_CELL_SEP = "\u0001"
LAYOUT_CELL_CHARS = 500


def html_to_text(html: bytes | str) -> str:
    # In HTML a line break in the source is just a space. Without this, a file
    # that puts each <td> on its own source line (Microsoft) breaks every table
    # row into one line per cell. Lines come only from block tags below.
    if isinstance(html, bytes):
        html = html.replace(b"\r", b" ").replace(b"\n", b" ")
    else:
        html = html.replace("\r", " ").replace("\n", " ")
    with warnings.catch_warnings():
        # Inline XBRL files are XHTML. The HTML parser handles them and keeps
        # the text, so the "XML parsed as HTML" warning is expected here.
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "head", "title"]):
        tag.decompose()
    for tag in soup.find_all(style=_HIDDEN):
        tag.decompose()
    for tag in soup.find_all(["td", "th"]):
        tag.insert_after(_CELL_SEP)
    for tag in soup.find_all(_BLOCK):
        # Many filings wrap each table cell's text in <p> or <div>. Inside a
        # normal-sized cell those blocks act as inline text, so the row stays on
        # one line. A very long cell is a layout box holding whole paragraphs,
        # so its blocks still become lines.
        cell = tag.find_parent(["td", "th"])
        sep = " " if cell is not None and len(cell.get_text()) < LAYOUT_CELL_CHARS else "\n"
        tag.insert_before(sep)
        tag.insert_after(sep)
    raw = soup.get_text().replace("​", "")
    lines = []
    for line in raw.split("\n"):
        cells = [_SPACES.sub(" ", c).strip() for c in line.split(_CELL_SEP)]
        cells = [c for c in cells if c]
        if cells:
            lines.append(" | ".join(cells))
    return "\n".join(lines)


_QUOTES = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "′": "'",
    "“": '"', "”": '"', "„": '"', "″": '"',
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "―": "-",
    "−": "-", "­": None, "…": "...",
})


def normalize(text: str) -> str:
    """Canonical form used to compare quotes with filing text.

    Unicode NFKC, straight quotes and hyphens, table separators and all runs of
    white space turned into one space. No space after "$" or "(" and none before
    "%" or ")", because tables put "$", the number and "%" in separate cells
    ("$ | 198,083" must match a quote of "$198,083"). Case is kept: a quote must
    match exactly apart from these typographic differences.
    """
    text = unicodedata.normalize("NFKC", text).translate(_QUOTES)
    text = text.replace("|", " ")
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"([$(]) ", r"\1", text)
    text = re.sub(r" ([%)])", r"\1", text)
    return text.strip()
