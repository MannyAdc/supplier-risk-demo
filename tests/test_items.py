import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk.htmltext import html_to_text, normalize  # noqa: E402
from procrisk.items import item_key, page_footers, read_cross_reference, split_items  # noqa: E402

FILL = "Body text sentence that is long enough. " * 80   # about 3,200 characters


def as_map(text):
    """item -> (method, text). An Item split over several sections is joined."""
    lines = text.split("\n")
    out = {}
    for s in split_items(text):
        part = "\n".join(lines[s.start:s.end])
        out[s.item] = (s.method, out[s.item][1] + "\n" + part if s.item in out else part)
    return out


# ---------- htmltext ----------

def test_inline_link_stays_inside_its_sentence():
    html = "<p>See <a href='#x'>Item 1A. Risk Factors</a> for details.</p><div>Next</div>"
    assert html_to_text(html).split("\n") == ["See Item 1A. Risk Factors for details.", "Next"]


def test_hidden_xbrl_header_and_scripts_removed():
    html = ("<div style='display: none'><ix:header>secret facts</ix:header></div>"
            "<script>x=1</script><p>Visible</p>")
    assert html_to_text(html) == "Visible"


def test_table_row_cells_joined_on_one_line():
    html = "<table><tr><td>Revenue</td><td>$</td><td>1,234</td></tr><tr><td>Cost</td></tr></table>"
    assert html_to_text(html).split("\n") == ["Revenue | $ | 1,234", "Cost"]


def test_normalize_quotes_dashes_spaces_and_table_bars():
    assert normalize("Apple’s  “net” sales — up | 5%") == "Apple's \"net\" sales - up 5%"


def test_normalize_joins_currency_and_percent_cells():
    assert normalize("Revenue | $ | 198,083 | 11 | %") == normalize("Revenue $198,083 11%")
    assert normalize("( | 1,234 | )") == "(1,234)"


def test_cell_with_paragraph_children_stays_on_one_row():
    html = ("<table><tr><td><p><span>Total revenue</span></p></td><td><p>331,839</p></td>"
            "<td><div>281,724</div></td></tr></table>")
    assert html_to_text(html) == "Total revenue | 331,839 | 281,724"


def test_source_line_breaks_are_spaces():
    html = "<table>\n <tr>\n  <td><p>Total\nrevenue</p></td>\n  <td><p>331,839</p></td>\n </tr>\n</table>"
    assert html_to_text(html) == "Total revenue | 331,839"


def test_long_layout_cell_keeps_its_paragraphs_as_lines():
    para = "A long paragraph of body text. " * 20
    html = f"<table><tr><td><p>Item 1. Business</p><p>{para}</p></td></tr></table>"
    lines = html_to_text(html).split("\n")
    assert lines[0] == "Item 1. Business"


def test_zero_width_space_removed_not_spaced():
    assert html_to_text("<p>net​sales</p>") == "netsales"


# ---------- item headings ----------

def test_item_key_accepts_heading_forms():
    assert item_key("Item 1A. Risk Factors") == "1A"
    assert item_key("ITEM 7. MANAGEMENT'S DISCUSSION") == "7"
    assert item_key("Item 4A | Information about our Executive Officers") == "4A"
    assert item_key("Item 7—Management's Discussion") == "7"
    assert item_key("PART II Item 8.") == "8"
    assert item_key("Item 1") == "1"


def test_item_key_rejects_sentences_and_non_items():
    assert item_key("Item 8 of this report contains the financial statements.") is None
    assert item_key("Items 1 and 2 are incorporated by reference.") is None
    assert item_key("Itemized deductions") is None
    assert item_key("Item 7A of this report provides a discussion of market risk") is None
    assert item_key("Item 1 and Item 7 of this Form 10-K describe the business") is None


def test_toc_is_skipped_and_running_headers_ignored():
    toc = "\n".join(["Table of Contents", "Item 1. Business 3", "Item 1A. Risk Factors 9",
                     "Item 7. MD&A 30", "Item 8. Financial Statements 50"])
    body = "\n".join(["Item 1. Business", FILL, "Item 1A. Risk Factors", FILL,
                      "Item 1A", "more risk text", "Item 7. MD&A", FILL,
                      "Item 1A. Risk Factors", "(backward reference line)",
                      "Item 8. Financial Statements", FILL])
    m = as_map(toc + "\n" + body)
    assert m["cover"][1].startswith("Table of Contents")
    assert "more risk text" in m["1A"][1]
    assert "(backward reference line)" in m["7"][1]
    assert m["8"][1].startswith("Item 8.")
    assert {v[0] for v in m.values()} == {"headings"}


def test_relocated_mda_and_statements():
    text = "\n".join([
        "Item 1. Business", FILL,
        "Item 7. Management's Discussion and Analysis",
        "The index to MD&A is presented in the Financial Table of Contents.",
        "Item 8. Financial Statements and Supplementary Data",
        "The index is presented in the Financial Table of Contents.",
        "Item 9A. Controls", "Short.",
        "Management's Discussion and Analysis of Financial Condition", FILL,
        "Management's Discussion and Analysis of Financial Condition", "page header repeat",
        "Report of Independent Registered Public Accounting Firm", "Opinion text.",
        "Consolidated Statement of Income", FILL,
        "Item 15. Exhibits", "Exhibit list"])
    m = as_map(text)
    assert m["7"][0] == "relocated" and "page header repeat" in m["7"][1]
    # The short pointer under the original heading stays Item 8 as well.
    assert m["8"][0] == "relocated" and "\nReport of Independent" in m["8"][1]
    assert "Consolidated Statement of Income" in m["8"][1]
    assert m["9A"][1] == "Item 9A. Controls\nShort."
    assert m["15"][1].startswith("Item 15.")


def test_auditor_report_without_statements_is_not_taken_for_item_8():
    text = "\n".join([
        "Item 1. Business", FILL, "Item 7. MD&A", FILL,
        "Item 8. Financial Statements", "See Item 15.",
        "Item 9A. Controls and Procedures",
        "Report of Independent Registered Public Accounting Firm", "ICFR opinion only.",
        "Item 15. Exhibits", "Report of Independent Registered Public Accounting Firm",
        "Consolidated Balance Sheets", FILL])
    m = as_map(text)
    assert "ICFR opinion only." in m["9A"][1]
    assert m["8"][0] == "relocated" and "Consolidated Balance Sheets" in m["8"][1]


def test_moved_item_8_stops_at_signatures_and_mda_skips_toc_rows():
    text = "\n".join([
        "Item 1. Business", FILL,
        "Item 7. MD&A", "See the financial section.",
        "Item 8. Financial Statements", "See the financial section.",
        "Item 15. Exhibits", "Exhibit list",
        "Management's discussion and analysis: | 172",
        "Five-year stock performance table",
        "Management's discussion and analysis", FILL,
        "Report of Independent Registered Public Accounting Firm",
        "Consolidated Balance Sheets", FILL,
        "Signatures", "Signed by the officers"])
    m = as_map(text)
    assert "Five-year stock performance table" not in m["7"][1]
    assert "Signed by the officers" not in m["8"][1]
    assert "Signed by the officers" in m["15"][1]


# ---------- cross-reference index (Intel layout) ----------

def test_page_footers_prefer_real_footers_over_toc_numbers():
    lines = ["Contents", "1", "2", "3", "cover"] + sum(([f"text {n}", str(n)] for n in range(1, 13)), [])
    chain = page_footers(lines)
    assert [n for _, n in chain] == list(range(1, 13))
    assert chain[0][0] > 4


def test_footers_and_index_rows_on_one_line():
    lines = ["Overview | 1", "Strategy | 2"] + sum(([f"text {n}", f"Supplemental Details | {n}"]
                                                     for n in range(1, 13)), [])
    chain = page_footers(lines)
    assert [n for _, n in chain] == list(range(1, 13)) and chain[0][0] > 1
    idx = read_cross_reference(["Form 10-K Cross-Reference Index",
                                "Item 1A. | Risk Factors | Pages 37-51",
                                "Item 7. | MD&A:", "Results of operations | Pages 18-20, 25"])
    assert idx["1A"] == set(range(37, 52)) and idx["7"] == {18, 19, 20, 25}


def test_cross_reference_index_parsed():
    lines = ["Form 10-K Cross-Reference Index", "Item 1. | Business:", "Pages 1-3, 7",
             "Item 1A. | Risk Factors", "Pages 4-5", "Item 1B. | Unresolved", "None"]
    idx = read_cross_reference(lines)
    assert idx["1"] == {1, 2, 3, 7} and idx["1A"] == {4, 5} and idx["1B"] == set()


def test_cross_reference_layout_assigns_pages_most_specific_item():
    pages = []
    for n in range(1, 13):
        pages += [f"content of page {n}", str(n)]
    index = ["Form 10-K Cross-Reference Index", "Item 1. | Business", "Pages 1-6",
             "Item 1A. | Risk Factors", "Pages 4-5", "Item 7. | MD&A", "Pages 7-9"]
    m = as_map("\n".join(pages + index))
    assert "content of page 4" in m["1A"][1] and "content of page 5" in m["1A"][1]
    assert "content of page 2" in m["1"][1] and "content of page 6" in m["1"][1]
    assert "content of page 8" in m["7"][1]
    assert "content of page 11" in m["other"][1]
    assert {v[0] for v in m.values()} == {"cross_reference_index"}
