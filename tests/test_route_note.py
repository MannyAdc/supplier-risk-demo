"""M5 task S5: the route note says who chose the path (specs/004-ai-router contracts/route-note.md)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import api  # noqa: E402

PAGE = (ROOT / "src" / "procrisk" / "static" / "ask.html").read_text(encoding="utf-8")


def render_filings():
    start = PAGE.index("function renderFilings(")
    return PAGE[start:PAGE.index("\n}\n", start)]


def test_the_api_route_has_the_four_new_fields():
    r = {"path": "two_years", "reason": "r", "router": "ai", "fallback": "", "tickers": ["BA"],
         "fiscal_years": [2024, 2025]}
    s = api.route_summary(r)
    assert s["router"] == "ai" and s["tickers"] == ["BA"] and s["fiscal_years"] == [2024, 2025] and s["fallback"] == ""
    assert api.RouteOut(**s).model_dump() == s


def test_a_result_without_the_fields_is_the_keyword_router_with_empty_lists():
    s = api.route_summary({"path": "many", "reason": "r"})
    assert (s["router"], s["tickers"], s["fiscal_years"], s["fallback"]) == ("keyword", [], [], "")


def test_the_page_says_who_chose_the_path():
    js = render_filings()
    for text in ('"Path chosen by: an AI model"', '"Path chosen by: fixed rules"', '"Companies: "',
                 '"Fiscal years: "', "\"The AI model's choice was not used (\"",
                 '"), so the question took the Level 2 path."'):
        assert text in js, text


def test_the_page_names_each_path_in_plain_words():
    words = dict(re.findall(r'^\s+(\w+): "([^"]+)",?$', PAGE[PAGE.index("const PATH_WORDS"):], re.M)[:4])
    assert set(words) == {"many", "two_years", "level2", "outside"}
    assert all(len(w.split()) >= 3 for w in words.values())


def test_the_page_counts_the_router_call():
    assert "router_call_cap" in render_filings()


def test_the_route_box_uses_text_only():
    # The page rules from M4 and security review 3: server values are text, never HTML.
    assert "innerHTML" not in PAGE and "insertAdjacentHTML" not in PAGE


# --- the route box as a visitor sees it (PR #121 review, finding 4) ----------------------
# tests/js/render_route.js runs the page's renderFilings with a fake DOM.

import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

import pytest  # noqa: E402

NODE = shutil.which("node")


def lines(route, step_count=3):
    if not NODE:
        pytest.skip("node is not installed")
    out = subprocess.run([NODE, str(ROOT / "tests" / "js" / "render_route.js"), str(ROOT / "src/procrisk/static/ask.html"),
                          json.dumps({"route": route, "step_count": step_count, "filings_searched": []})],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


AI = {"reason": "r", "router": "ai", "router_call_cap": 1, "fallback": ""}


def test_the_ai_router_used():
    got = lines({**AI, "path": "two_years", "call_cap": 4, "tickers": ["BA"], "fiscal_years": [2024, 2025]})
    assert got == ["Route (Level 3)", "Path chosen by: an AI model", "Path: two years of one company",
                   "Companies: BA", "Fiscal years: 2024, 2025", "Reason: r",
                   "Steps used: 3 (call cap 4, plus 1 call to choose the path)"]


def test_a_fallback_says_the_choice_was_not_used_once():
    # Findings 1 and 5: not "chosen by an AI model", and the cause is given once.
    got = lines({**AI, "path": "level2", "call_cap": 1, "tickers": [], "fiscal_years": [],
                 "fallback": "reply was not valid", "reason": "the AI router's reply was not used (reply was not valid)"})
    assert got[1] == "Path chosen by: an AI model, but its choice was not used"
    assert "The AI model's choice was not used (reply was not valid), so the question took the Level 2 path." in got
    assert sum("reply was not valid" in g for g in got) == 1


def test_many_with_no_company_named_says_all_companies():
    # Finding 2.
    got = lines({**AI, "path": "many", "call_cap": 30, "tickers": [], "fiscal_years": []})
    assert "Companies: none named, so all companies" in got and "Path: many companies, one filing each" in got


def test_the_keyword_router():
    got = lines({"path": "level2", "reason": "no multi-filing wording", "call_cap": 1, "router": "keyword",
                 "router_call_cap": 0, "tickers": ["AAPL"], "fiscal_years": [2025], "fallback": ""})
    assert got[1] == "Path chosen by: fixed rules" and "Companies: AAPL" in got
    assert got[-1] == "Steps used: 3 (call cap 1)"


def test_an_older_reply_shows_no_company_or_year_line():
    # Finding 6: no "none named" when the server sent no such fields.
    got = lines({"path": "level2", "reason": "r", "call_cap": 1})
    assert got[1] == "Path chosen by: fixed rules"
    assert not any(g.startswith(("Companies:", "Fiscal years:")) for g in got)


def test_the_level3_menu_label_matches_the_default_router(monkeypatch):
    # Finding 3: the label says "fixed rules" while the keyword router is the default. The pull
    # request that makes the AI router the default (task S11) must change the label too.
    monkeypatch.delenv("LEVEL3_ROUTER", raising=False)
    label = re.search(r'<option value="3"[^>]*>([^<]+)</option>', PAGE).group(1)
    if api.level3_router() == "keyword":
        assert "fixed rules" in label
    else:
        assert "fixed rules" not in label and "AI" in label
