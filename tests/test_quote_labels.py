"""Every quote result the server can send has a plain-words label on the question page
(specs/010-quote-label-page-header, FR-001 and FR-002).

Since D128, Level 4's default quote check can return "across_page_header". The page fell back to the raw code, with the
"missing" class, for any result its CHECKS table did not know. These tests tie the table to the results in the code, so a
new result cannot reach the page unlabeled.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUOTECHECK = (ROOT / "src" / "procrisk" / "quotecheck.py").read_text(encoding="utf-8")
API = (ROOT / "src" / "procrisk" / "api.py").read_text(encoding="utf-8")
PAGE = (ROOT / "src" / "procrisk" / "static" / "ask.html").read_text(encoding="utf-8")

# The six labels that the page had before this change. They must not change (spec, Edge Cases).
OLD_LABELS = {
    "exact": ("found exactly in the filing", "found"),
    "normalized": ("found in the filing after spacing, quote marks and hyphens are made uniform", "found"),
    "fragments": ("found in parts (the quote uses ...), a weaker match", "found"),
    "not_found": ("not found in the filing", "missing"),
    "too_short": ("too short to check", "missing"),
    "not_checked": ("not checked (only the first 10 quotes are checked)", "missing"),
}


def server_results() -> set[str]:
    """Every quote result in the code: the quote check's results, and the API's result for an unchecked quote. The
    health reply's "ok" and "starting" are not quote results (research R1)."""
    found = set(re.findall(r'QuoteResult\("([a-z_]+)"', QUOTECHECK))
    found |= {s for s in re.findall(r'"status": "([a-z_]+)"', API) if s not in ("ok", "starting")}
    return found


def page_labels() -> dict[str, tuple[str, str]]:
    """The CHECKS table of ask.html: result -> (label, style)."""
    table = re.search(r"const CHECKS = \{(.*?)\n\};", PAGE, re.S)
    assert table, "ask.html has no CHECKS table"
    return {key: (label, style) for key, label, style in
            re.findall(r'^\s*([a-z_]+): \["([^"]*)", "([a-z]+)"\],?\s*$', table.group(1), re.M)}


def test_the_code_sends_the_seven_known_results():
    assert server_results() == set(OLD_LABELS) | {"across_page_header"}


def test_every_result_the_server_can_send_has_a_label_on_the_page():
    missing = sorted(server_results() - set(page_labels()))
    assert not missing, f"no label on the question page for: {missing}"


def test_a_quote_found_across_a_page_header_reads_as_found_and_weaker():
    label, style = page_labels()["across_page_header"]
    assert style == "found"
    assert "weaker match" in label and "page header" in label
    assert "_" not in label and "across_page_header" not in label


def test_the_six_old_labels_are_unchanged():
    labels = page_labels()
    for key, value in OLD_LABELS.items():
        assert labels.get(key) == value, key
