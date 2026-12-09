"""Item 1A risk headings and the year-over-year compare (M4 task 3, research R2).

The headings come from the raw HTML (htmltext.py drops bold and italic and is a Level 3 frozen
file). Only blocks inside the stored Item 1A range of the plain text count. The fixtures below
copy the three heading styles found in the 40 filings on 29 Nov 2026 [tested]: a whole bold
block (most companies), a bold run at the start of a paragraph (CVX, F, MSFT) and a larger
font (INTC).
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import riskheadings as rh  # noqa: E402

BODY = "font-size:10pt"
LONG = "This is the body text of the risk factor, which explains it at length. " * 3


def div(inner, style=BODY):
    return f'<div style="{style}">{inner}</div>'


def span(text, style=""):
    full = style if "font-size" in style else f"{BODY};{style}"
    return f'<span style="{full}">{text}</span>'


def doc(*blocks):
    return "<html><body>" + "".join(blocks) + "</body></html>"


def plain(html):
    """The plain text a filing would store: one line per block, as htmltext.py gives it."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "lxml")
    return "\n".join(" ".join(d.get_text(" ").split()) for d in soup.find_all("div"))


def found(*blocks, before=(), after=()):
    html = doc(*before, *blocks, *after)
    text = plain(html)
    start = text.index(plain(doc(blocks[0]))) if blocks else 0
    end = text.rindex(plain(doc(blocks[-1]))) + len(plain(doc(blocks[-1])))     # the last copy
    return [h.text for h in rh.find_headings(html, text, start, end)]


BOLD = "font-weight:700"
ITALIC = "font-style:italic"


def test_a_whole_bold_or_italic_block_is_a_heading():
    hs = found(div(span("Our suppliers may fail to deliver parts on time.", BOLD)), div(span(LONG)),
               div(span("We face intense competition in all our markets.", ITALIC)), div(span(LONG)),
               div("<b>Changes in trade policy could raise our costs.</b>"), div(span(LONG)))
    assert hs == ["Our suppliers may fail to deliver parts on time.",
                  "We face intense competition in all our markets.",
                  "Changes in trade policy could raise our costs."]


def test_a_bold_run_at_the_start_of_a_paragraph_is_a_heading():
    # CVX-shaped: "Chevron is exposed to the effects of changing commodity prices Chevron is ..."
    hs = found(div(span("Chevron is exposed to the effects of changing commodity prices", BOLD) + span(" " + LONG)))
    assert hs == ["Chevron is exposed to the effects of changing commodity prices"]


def test_a_block_in_a_larger_font_than_the_body_is_a_heading():
    # INTC-shaped: 12pt blue headings, weight 400, over 9pt body text.
    hs = found(div(span("We are in a highly competitive and rapidly changing industry.", "font-size:12pt;color:#0068b5")),
               div(span(LONG)), div(span(LONG)))
    assert hs == ["We are in a highly competitive and rapidly changing industry."]


def test_short_long_bullet_and_body_blocks_are_not_headings():
    hs = found(div(span("Access limitations.", BOLD) + span(" " + LONG)),        # XOM run-in: under 25 characters
               div(span("Supply and Demand", BOLD)),                             # under 25 characters
               div(span("A" * 601, BOLD)),                                       # over 600
               div(span("▪ Dependence on Third-Party Foundries", BOLD) + span(" " + LONG)),   # a bullet point
               div(span(LONG)))
    assert hs == []


def test_a_heading_split_over_two_blocks_is_joined():
    # BA FY2024: the second block starts in lower case and the first has no closing stop.
    hs = found(div(span("Our Commercial Airplanes business depends on our ability to maintain a healthy production system,", BOLD)),
               div(span("achieve planned production rate targets and deliver aircraft.", BOLD)),
               div(span(LONG)))
    assert hs == ["Our Commercial Airplanes business depends on our ability to maintain a healthy production "
                  "system, achieve planned production rate targets and deliver aircraft."]


def test_only_blocks_inside_the_item_1a_range_count():
    outside = div(span("Item 7 discusses our results of operations in detail.", BOLD))
    hs = found(div(span("Our suppliers may fail to deliver parts on time.", BOLD)), div(span(LONG)),
               before=(outside,), after=(outside.replace("Item 7", "Item 8"),))
    assert hs == ["Our suppliers may fail to deliver parts on time."]


def test_headings_record_their_position_in_the_plain_text():
    html = doc(div(span(LONG)), div(span("Our suppliers may fail to deliver parts on time.", BOLD)))
    text = plain(html)
    h = rh.find_headings(html, text, 0, len(text))[0]
    assert text[h.position:h.position + len(h.text)] == h.text


# The compare. Thresholds from the hand-checked sample (AAPL, BA, JPM), research R2.

COMMON = [f"Shared risk heading number {i} stays the same each year." for i in range(10)]
OLD = ["Our suppliers may fail to deliver parts on time.",
       "We face intense competition in all of our markets.",
       "Our pending acquisition of Spirit subjects us to various risks.",
       "Cyberattacks could disrupt our operations and harm our reputation."] + COMMON


def test_exact_and_reworded_headings_match_and_the_rest_are_added_or_removed():
    new = ["Our suppliers may fail to deliver parts on time.",
           "We face intense and increasing competition in all of our markets.",
           "Cyberattacks could disrupt our operations and harm our reputation.",
           "Issues related to artificial intelligence may result in reputational harm."] + COMMON
    c = rh.compare(OLD, new)
    assert c.status == "compared" and c.reason is None
    assert [x.text for x in c.added] == ["Issues related to artificial intelligence may result in reputational harm."]
    assert [x.text for x in c.removed] == ["Our pending acquisition of Spirit subjects us to various risks."]
    assert 0 <= c.added[0].similarity < rh.THRESHOLD


def test_matching_is_one_to_one_and_exact_twins_go_first():
    old = ["Cyberattacks could disrupt our operations.", "Cyberattacks could disrupt our operations and systems."]
    new = ["Cyberattacks could disrupt our operations."]
    c = rh.compare(old + COMMON, new + COMMON)
    assert [x.text for x in c.removed] == ["Cyberattacks could disrupt our operations and systems."]
    assert c.added == []
    # PR #92 review, finding 8: the first old heading scores 1.0 against the new one too (only
    # small words differ). Without the twin step the greedy match would take it.
    old = ["Cyberattacks may disrupt our operations.", "Cyberattacks could disrupt our operations."]
    c = rh.compare(old + COMMON, new + COMMON)
    assert [x.text for x in c.removed] == ["Cyberattacks may disrupt our operations."]


def test_a_heading_split_in_two_is_not_a_new_risk():
    """Microsoft split "We may experience supply or quality problems." in two, and the page showed one half as new."""
    old, new = ["We may experience supply or quality problems."], ["We may experience supply problems.", "We may experience other quality problems."]
    assert rh.compare(old + COMMON, new + COMMON).added == []
    assert rh.compare(new + COMMON, old + COMMON).removed == []                  # and the other way round
    assert [x.text for x in rh.compare(old + COMMON, new + ["Tariffs could raise our costs."] + COMMON).added] == ["Tariffs could raise our costs."]


def test_a_new_risk_that_is_worded_like_an_unchanged_one_is_still_new():
    """AMD has one heading on Intel's dominance and one on Nvidia's, with much the same words."""
    intel, nvidia = "Intel's dominance of the market may limit our ability to compete.", "Nvidia's dominance of the market may limit our ability to compete."
    assert [x.text for x in rh.compare([intel] + COMMON, [intel, nvidia] + COMMON).added] == [nvidia]
    assert [x.text for x in rh.compare([intel, nvidia] + COMMON, [intel] + COMMON).removed] == [nvidia]


def test_the_list_of_managers_is_not_a_risk():
    assert rh._not_a_risk("Information About Our Executive Officers") and not rh._not_a_risk("We depend on our executive officers and other key people.")


def test_similarity_uses_word_stems_and_ignores_small_words():
    assert rh.similarity("Our businesses are highly regulated.", "The business is highly regulated.") == 1.0
    assert rh.similarity("Climate change", "Interest rates") == 0.0
    assert rh.similarity("Our businesses grow.", "Our business grows.") == 1.0     # "ss" keeps its s
    # PR #92 review, finding 6: words ending in "e" or "y" match their plurals.
    assert rh.similarity("Price changes", "Price change") == 1.0
    assert rh.similarity("Our services and issues", "Our service and issue") == 1.0
    assert rh.similarity("Other companies", "Another company") == pytest.approx(1 / 2)   # other / another differ


def test_a_mostly_rewritten_year_is_not_compared():
    # JPM FY2025 (research R2): 7 of 44 headings unchanged, and word overlap paired the wrong risks.
    old = [f"Risk number {i} could adversely affect our business." for i in range(12)]
    new = old[:3] + [f"Rewritten heading {i} about something else entirely." for i in range(9)]
    c = rh.compare(old, new)
    assert c.status == "not_compared"
    assert c.reason == "most headings were reworded (3 of 12 unchanged), so a word compare is not reliable"
    assert c.added == [] and c.removed == []


def test_too_few_headings_is_not_compared():
    c = rh.compare(OLD[:9], OLD)
    assert c.status == "not_compared" and c.reason == f"fewer than {rh.MIN_HEADINGS} headings found in one year"


def test_the_settings_are_the_ones_set_on_the_sample():
    assert rh.THRESHOLD == 0.2 and rh.MIN_UNCHANGED == pytest.approx(1 / 3) and rh.MIN_HEADINGS == 10


# PR #92 review fixes

def test_a_lower_case_heading_after_body_text_is_not_joined():
    # Finding 1: the join needs the two blocks to be next to each other.
    hs = found(div(span("Our suppliers may fail to deliver parts on time", BOLD)), div(span(LONG)),
               div(span("iPhone sales are a large share of our net sales", BOLD) + span(" " + LONG)))
    assert hs == ["Our suppliers may fail to deliver parts on time", "iPhone sales are a large share of our net sales"]


def test_a_split_heading_is_joined_across_a_page_break_but_not_past_600_characters():
    hs = found(div(span("Our Commercial Airplanes business depends on our ability to maintain a healthy production system,", BOLD)),
               div(span("6")), div(span("Table of Contents")),
               div(span("achieve planned production rate targets and deliver aircraft.", BOLD)), div(span(LONG)))
    assert hs == ["Our Commercial Airplanes business depends on our ability to maintain a healthy production "
                  "system, achieve planned production rate targets and deliver aircraft."]
    long_first = "We may fail " + "to meet our many goals " * 25 + "and"      # 590 characters, joined 640
    hs = found(div(span(long_first, BOLD)), div(span("then we may also lose customers in many markets.", BOLD)),
               div(span(LONG)))
    assert len(hs) == 2


def test_runs_keep_the_html_spacing_so_headings_are_real_quotes():
    # Finding 2: "results ." (CAT, INTC, JPM) and "Change s" (INTC) came from joining runs with a space.
    from procrisk.quotecheck import check_quote
    html = doc(div(span("Changes in government policies may negatively impact our results", BOLD) + span(".", BOLD)),
               div(span(LONG)),
               div(span("Change", BOLD) + span("s in our effective tax rate may impact our net income.", BOLD)),
               div(span(LONG)))
    text = plain(html).replace("results .", "results.").replace("Change s", "Changes")   # as htmltext.py stores it
    hs = [h.text for h in rh.find_headings(html, text, 0, len(text))]
    assert hs == ["Changes in government policies may negatively impact our results.",
                  "Changes in our effective tax rate may impact our net income."]
    assert all(check_quote(h, text).status == "exact" for h in hs)


def test_titles_headers_and_intro_paragraphs_are_not_risk_headings():
    # Finding 4: F's page header, AMD and NVDA group titles, CVX's upper-case group title,
    # INTC's section title, and the NVDA and JPM intro paragraphs.
    hs = found(div(span("Item 1A. Risk Factors (Continued)", BOLD)),
               div(span("Merger, Acquisition, Divestiture, and Integration Risks", BOLD)),
               div(span("Risks Related to Our Industry and Markets", BOLD)),
               div(span("BUSINESS AND OPERATIONAL RISK FACTORS", BOLD)),
               div(span("Risk Factors and Other Key Information", BOLD)),
               div(span("The following risk factors should be considered in addition to the other information.", ITALIC)),
               div(span("Commercial arrangements expose us to counterparty risks.", BOLD)), div(span(LONG)))
    assert hs == ["Commercial arrangements expose us to counterparty risks."]


def test_repeated_headings_count_once():
    # Finding 3: F printed its page header 14 times per year. Counts use distinct headings.
    old = COMMON + ["A repeated page header line here."] * 14 + ["Our supplier contract may end."]
    new = COMMON + ["A repeated page header line here."] * 14 + ["Artificial intelligence creates liabilities."]
    c = rh.compare(old, new)
    assert (c.unchanged, c.total) == (11, 12)
    assert [x.text for x in c.removed] == ["Our supplier contract may end."]


def test_locate_matches_whole_words_only():
    # Finding 9.
    assert rh._locate("restart the art show", "art show", 0) == 12
    assert rh._locate("the parts list", "art", 0) is None


def test_build_script_reads_raw_html_and_calls_no_model():
    script = (ROOT / "scripts" / "build_risk_changes.py").read_text(encoding="utf-8")
    assert "rh.find_headings" in script and "rh.compare" in script and "rh.save_all" in script
    assert "check_quote" in script and "item = '1A'" in script
    for word in ("bedrock", "boto3", "invoke_model", "converse", "requests"):
        assert word not in script.lower()
