"""The profile pages (M4 task 6, contracts/pages.md, spec FR-001 to FR-013).

Three static pages, each with one inline style and one inline script, served by load_page with a
Content-Security-Policy pinned to their hashes: the story page at /, the overview at /companies
and the company page at /company?ticker=XXX. The overview and the company page read
/profiles.json in the browser. No page opens a database connection or calls a model. These tests
read the files and the routes. The pages were also opened in a browser (see the pull request).
"""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from test_api_access import CODE, NO_CALLS, make_client  # noqa: E402

from procrisk import api, snapshot  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "src" / "procrisk" / "static"
PAGES = {"/": "index.html", "/companies": "companies.html", "/company": "company.html"}
ALL_PAGES = {**PAGES, "/question": "ask.html"}


def text(name: str) -> str:
    return (STATIC / name).read_text(encoding="utf-8")


def block(name: str, tag: str) -> str:
    found = re.findall(rf"<{tag}>(.*?)</{tag}>", text(name), flags=re.S)
    assert len(found) == 1, (name, tag)
    return found[0]


def visible(name: str) -> str:
    """The page without its script and style blocks and without tags: the words a visitor reads,
    plus the script's own strings, which are checked separately."""
    html = re.sub(r"<(script|style)>.*?</\1>", " ", text(name), flags=re.S)
    return re.sub(r"<[^>]+>", " ", html)


# ---- routes ----

@pytest.mark.parametrize("path, name", PAGES.items())
def test_each_page_is_served_without_a_code_with_its_own_csp(monkeypatch, path, name):
    c = make_client(monkeypatch)
    r = c.get(path)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert r.text == text(name)
    assert r.headers["content-security-policy"] == api.load_page(STATIC / name)[1]["Content-Security-Policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert c.calls == NO_CALLS


def test_the_story_page_now_takes_the_root_and_the_question_page_keeps_its_path(monkeypatch):
    c = make_client(monkeypatch)
    assert c.get("/").text == text("index.html")
    assert c.get("/question").text == text("ask.html")
    assert c.get("/company?ticker=BA").text == text("company.html")


def test_each_page_has_its_own_csp(monkeypatch):
    c = make_client(monkeypatch)
    csps = {c.get(p).headers["content-security-policy"] for p in ALL_PAGES}
    assert len(csps) == len(ALL_PAGES)


def test_the_snapshot_is_served_as_json_from_the_committed_file(monkeypatch):
    c = make_client(monkeypatch)
    r = c.get("/profiles.json")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/json")
    assert r.content == (STATIC / "profiles.json").read_bytes()
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "max-age=" in r.headers["cache-control"]
    assert c.calls == NO_CALLS


def test_the_pages_and_the_snapshot_work_while_the_database_is_down(monkeypatch):
    c = make_client(monkeypatch, db={"up": False, "chunks": 1, "table": True})
    for path in [*ALL_PAGES, "/profiles.json"]:
        assert c.get(path).status_code == 200, path
    assert c.calls["connect"] == 0


@pytest.mark.parametrize("path", ["/", "/companies", "/company", "/question", "/profiles.json"])
def test_the_page_routes_use_no_worker_thread(monkeypatch, path):
    import inspect

    from fastapi.routing import APIRoute
    app = make_client(monkeypatch).app
    route = next(r for r in app.routes if isinstance(r, APIRoute) and r.path == path)
    assert inspect.iscoroutinefunction(route.endpoint) and route.methods == {"GET"}


def test_opening_the_pages_still_leaves_questions_guarded(monkeypatch):
    c = make_client(monkeypatch)
    for path in ALL_PAGES:
        c.get(path)
    assert c.post("/ask", json={"question": "What supplier risk does Apple describe?"}).status_code == 401
    assert c.post("/ask", json={"question": "What supplier risk does Apple describe?"},
                  headers={"X-Access-Code": CODE}).status_code == 200


# ---- page rules (contracts/pages.md) ----

@pytest.mark.parametrize("name", PAGES.values())
def test_each_page_passes_load_page(name):
    # Exactly one script and one style block, and no style= attribute.
    html, headers = api.load_page(STATIC / name)
    assert "unsafe-inline" not in headers["Content-Security-Policy"]


@pytest.mark.parametrize("name", ALL_PAGES.values())
def test_nothing_is_loaded_from_another_host(name):
    html = text(name)
    assert not re.search(r"<(script|img|iframe|link|source|audio|video)\b[^>]*\b(src|href)\s*=", html, flags=re.I)
    assert "@import" not in html and "url(" not in html.replace("url(#", "")
    for call in re.findall(r"fetch\(([^,)]*)", block(name, "script")):
        assert call.strip() in ('"/profiles.json"', '"/ask"'), (name, call)


@pytest.mark.parametrize("name", PAGES.values())
def test_links_in_the_markup_stay_on_this_server(name):
    # Links to the SEC filings and to the guidance are made by the script from data, with
    # rel="noopener noreferrer". The markup itself links only to this server's pages.
    for href in re.findall(r'\bhref="([^"]*)"', re.sub(r"<script>.*?</script>", "", text(name), flags=re.S)):
        assert href.startswith("/") and not href.startswith("//"), (name, href)


@pytest.mark.parametrize("name", PAGES.values())
def test_the_script_never_writes_html_from_data(name):
    # Model and filing text is shown with textContent only, never parsed as HTML.
    script = block(name, "script")
    for unsafe in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "Function(",
                   "setAttribute(\"on", ".onclick", "javascript:"):
        assert unsafe not in script, (name, unsafe)


@pytest.mark.parametrize("name", PAGES.values())
def test_no_page_stores_anything_in_the_browser(name):
    for store in ("localStorage", "sessionStorage", "document.cookie", "indexedDB"):
        assert store not in block(name, "script"), (name, store)


@pytest.mark.parametrize("name", ALL_PAGES.values())
def test_no_banned_judging_phrase_in_a_page(name):
    # FR-012, contracts/pages.md: the same whole-phrase match as the snapshot export.
    assert snapshot.judging_phrases(text(name)) == [], name


@pytest.mark.parametrize("name", PAGES.values())
def test_no_colour_or_label_judges_a_company(name):
    # FR-012: values and trends only. No good/bad colour names in the style, and no ranking words.
    style = block(name, "style").lower()
    for word in ("--good", "--bad", "--risk", "--danger", "red-flag", "amber", "traffic"):
        assert word not in style, (name, word)
    words = visible(name).lower() + block(name, "script").lower()
    for word in ("rank", "best supplier", "worst", "red flag", "top pick"):
        assert word not in words, (name, word)


NEUTRAL = {"--bg", "--surface", "--fg", "--muted", "--line", "--accent", "--year-a", "--year-b",
           "--font-body", "--font-num"}


def css_rules(style: str):
    """(selector, body) for each innermost rule. A rule inside @media gets its own selector.
    Comments are removed first, so a comment above a rule is not read as part of its selector."""
    style = re.sub(r"/\*.*?\*/", "", style, flags=re.S)
    return [(sel.strip(), body) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", style)]


def phone_block(style: str) -> str:
    m = re.search(r"@media \(max-width: 760px\) \{(.*?)\n\}", style, flags=re.S)
    assert m, "no phone block"
    return m.group(1)


@pytest.mark.parametrize("name", ALL_PAGES.values())
def test_text_sizes_scale_from_one_root_size(name):
    # Owner, 30 Nov 2026: the letters were too small on a phone. The root size is 16 px on a
    # laptop and 18 px on a phone, and every other text size is in rem (a share of the root),
    # so the whole page grows together. The diagram's SVG text is in drawing units, not rem.
    style = block(name, "style")
    assert re.search(r"(^|\n)html \{ font-size: 16px; \}", style), name
    assert re.search(r"html \{ font-size: 18px; \}", phone_block(style)), name
    for sel, body in css_rules(style):
        if sel == "html" or sel.startswith(".diagram") or sel.startswith("@"):
            continue
        for decl in re.findall(r"font(?:-size)?\s*:\s*([^;]+)", body):
            if decl.strip() == "inherit":
                continue
            assert "px" not in decl, (name, sel, decl)


@pytest.mark.parametrize("name", ALL_PAGES.values())
def test_no_text_is_smaller_than_14px_on_a_phone(name):
    # 0.8rem of the phone's 18 px root is 14.4 px (owner: nothing under 14 on a phone).
    style = block(name, "style")
    for sel, body in css_rules(style):
        for rem in re.findall(r"font(?:-size)?\s*:[^;]*?([0-9.]+)rem", body):
            assert float(rem) >= 0.8, (name, sel, rem)
    body_rule = next(b for s, b in css_rules(style) if s == "body")
    assert "font-size: 1rem" in body_rule, name


@pytest.mark.parametrize("name", ALL_PAGES.values())
def test_the_menu_is_three_equal_tabs_under_the_name_on_a_phone(name):
    # Owner, 30 Nov 2026: on a phone "The problem" sat next to the site name and the other two
    # links wrapped below, so it did not look like one of three. On a phone the name gets its own
    # line and the three links are three equal columns.
    phone = phone_block(block(name, "style"))
    # PR #99 review, finding 3: columns that may shrink (a large phone text setting must not push
    # the menu wider than the screen), and tabs of equal height.
    assert re.search(r"nav \{[^}]*grid-template-columns: repeat\(3, minmax\(0, 1fr\)\);[^}]*align-items: stretch", phone), name
    assert re.search(r"nav \.brand \{[^}]*grid-column: 1 / -1", phone), name
    assert re.search(r"nav a \{[^}]*overflow-wrap: anywhere", phone), name


@pytest.mark.parametrize("name", ALL_PAGES.values())
def test_the_current_tab_is_highlighted_on_every_page(name):
    # PR #99 review, finding 6: the company page marks its tab "true", which the CSS did not match.
    style = block(name, "style")
    current = re.search(r'aria-current="(page|true)"', re.search(r"<nav[^>]*>(.*?)</nav>", text(name), flags=re.S).group(1)).group(1)
    assert re.search(rf'nav a\[aria-current="{current}"\][^{{]*\{{[^}}]*background: var\(--surface\)', style), name


def test_the_question_page_answer_fits_a_phone():
    # PR #99 review, finding 1: a Level 3 answer was 397 px wide on a 375 px phone [tested in the
    # browser with the page's own renderAnswer and made-up data]. The table scrolls inside its box,
    # and long ids break.
    ask = block("ask.html", "style")
    assert re.search(r"table \{[^}]*display: block;[^}]*overflow-x: auto", ask)
    assert re.search(r"section \{[^}]*grid-template-columns: minmax\(0, 1fr\)", ask)
    for sel in ("blockquote", ".answer", ".meta"):
        rule = next(b for s, b in css_rules(ask) if sel in [x.strip() for x in s.split(",")])
        assert "overflow-wrap: anywhere" in rule, sel


def test_the_question_page_shows_found_and_not_found_alike():
    # PR #99 review, finding 2: the same plain outline for both results, as on the company page.
    rule = next(b for s, b in css_rules(block("ask.html", "style")) if s.replace(" ", "") == ".found,.missing")
    assert "box-shadow: inset 0 0 0 1px var(--line)" in rule and "color: var(--fg)" in rule
    assert not any(s.strip() == ".missing" for s, _ in css_rules(block("ask.html", "style")))


def test_every_class_the_question_page_script_uses_has_a_style():
    # PR #99 review, finding 7: the script builds the answer with these classes.
    script, style = block("ask.html", "script"), block("ask.html", "style")
    selectors = " ".join(s for s, _ in css_rules(style))
    for cls in ("quote", "meta", "found", "missing", "notice", "answer", "error"):
        assert f'"{cls}' in script or f' {cls}"' in script or f'"{cls}"' in script, cls
        assert re.search(rf"\.{cls}\b", selectors), cls


def test_the_story_diagram_has_a_tall_version_for_phones():
    # The wide diagram shrank to about 9 px letters on a phone. A tall version replaces it there.
    html = text("index.html")
    assert 'class="wide" viewBox="0 0 900 190"' in html
    tall = re.search(r'<svg class="tall" viewBox="0 0 360 (\d+)"', html)
    assert tall
    # PR #99 review, finding 4: the wide diagram's small text is about 10 px below 900 px wide, so
    # the tall one is used up to 900 px, at most 420 px wide so its text does not grow huge.
    style = block("index.html", "style")
    swap = re.search(r"@media \(max-width: 900px\) \{(.*?)\n\}", style, flags=re.S).group(1)
    assert ".diagram .wide { display: none; }" in swap and ".diagram .tall { display: block; }" in swap
    assert ".diagram .tall { display: none; }" in style
    assert re.search(r"\.diagram \.tall \{[^}]*max-width: 420px", style)
    # Finding 5: one outline around the three steps, so the arrows join the group, not one step.
    assert '<rect class="group"' in html[tall.start():]
    words = re.sub(r"<[^>]+>", " ", html[tall.start():html.index("</svg>", tall.start())])
    for part in ("Two 10-K filings", "Figures", "Risks", "Checks", "One page per company", "DeepSeek V3.2", "Claude"):
        assert part in words, part


def test_the_question_page_uses_the_same_look_as_the_other_pages():
    # Owner, 30 Nov 2026: align the question page with the other pages.
    ask, story = block("ask.html", "style"), block("index.html", "style")
    root = lambda s: re.search(r":root \{(.*?)\}", s, flags=re.S).group(1)
    for var in ("--bg", "--surface", "--fg", "--muted", "--line", "--accent", "--font-body"):
        assert re.search(rf"{var}: ([^;]+);", root(ask)).group(1) == re.search(rf"{var}: ([^;]+);", root(story)).group(1), var
    assert "prefers-color-scheme: dark" in ask
    assert '<div class="wrap">' in text("ask.html")
    # A long Level choice made the page 407 px wide on a 375 px phone [tested in the browser]. The
    # grid columns may shrink, and no field is wider than its box.
    assert "main { display: grid; grid-template-columns: minmax(0, 1fr);" in ask
    assert re.search(r"input, textarea, select \{[^}]*max-width: 100%", ask)


@pytest.mark.parametrize("name", ALL_PAGES.values())
def test_only_the_neutral_palette_is_defined(name):
    # PR #97 review, finding 5 (owner: "fix all", neutral colours): no green, red or amber
    # marks, also not for the quote check. Results are words in a plain outline. Every colour
    # value sits in a custom property of the neutral palette.
    style = block(name, "style")
    assert set(re.findall(r"(--[a-z-]+)\s*:", style)) <= NEUTRAL, name
    for prop, val in re.findall(r"([a-z-]+)\s*:\s*([^;{}]+)", style):
        if re.search(r"#[0-9a-fA-F]{3,6}\b|rgb\(|hsl\(", val):
            assert prop.startswith("--"), (name, prop, val)


@pytest.mark.parametrize("name", PAGES.values())
def test_each_page_has_the_same_navigation(name):
    nav = re.search(r"<nav[^>]*>(.*?)</nav>", text(name), flags=re.S).group(1)
    assert re.findall(r'href="([^"]*)"', nav) == ["/", "/companies", "/question"]
    # PR #97 review, finding 10: the company page is not the overview, so its link is marked
    # "true" (part of this section), not "page".
    if name == "company.html":
        assert nav.count('aria-current="page"') == 0 and nav.count('aria-current="true"') == 1
    else:
        assert nav.count('aria-current="page"') == 1


@pytest.mark.parametrize("name", PAGES.values())
def test_each_page_works_on_a_phone(name):
    html = text(name)
    assert '<meta name="viewport" content="width=device-width, initial-scale=1' in html
    assert '<html lang="en">' in html


# ---- the story page (FR-001, FR-002, user story 1) ----

def test_the_story_page_explains_the_problem_before_any_data():
    words = visible("index.html")
    for part in ("supplier", "procurement", "10-K", "Item 1A", "UK government", "financial standing"):
        assert part in words, part
    assert "<svg" in text("index.html") and 'role="img"' in text("index.html")
    assert "fetch(" not in block("index.html", "script")   # no data on the first page


def test_the_story_page_states_every_limit():
    words = " ".join(visible("index.html").split())
    for limit in ("This is a demo.", "not a credit rating", "not advice", "never a trade recommendation",
                  "It has had no outside professional review",
                  "The quote check proves a quote is in the filing, not that it supports the theme"):
        assert limit in words, limit


def test_the_story_page_figures_match_the_spec():
    # The spec's [tested] figures (spec.md, "Why this milestone exists").
    spec = (ROOT / "specs" / "003-company-risk-profiles" / "spec.md").read_text(encoding="utf-8")
    words = visible("index.html")
    for figure in ("409,348", "32,301", "135,703"):
        assert figure in spec and figure in words, figure


def test_the_story_page_says_who_made_and_checked_what():
    # D50: the record must make clear the Bedrock model is not Claude.
    words = " ".join(visible("index.html").split())
    assert "DeepSeek V3.2" in words and "Claude" in words
    assert "a different AI model" in words


def test_the_story_page_links_to_the_overview():
    assert re.search(r'<a class="btn" href="/companies">', text("index.html"))


# ---- the overview (FR-003 to FR-005, user story 2) ----

def test_the_overview_reads_the_snapshot_and_sorts_and_filters():
    script = block("companies.html", "script")
    assert 'fetch("/profiles.json"' in script
    for part in ("aria-sort", "sector", "not reported", "not meaningful", "not applicable", "localeCompare"):
        assert part in script or part in text("companies.html"), part


def test_the_overview_shows_the_five_ratios_of_the_snapshot():
    snap = json.loads((STATIC / "profiles.json").read_text(encoding="utf-8"))
    ratios = {r["ratio"] for c in snap["companies"] for r in c["ratios"]}
    script = block("companies.html", "script")
    assert ratios == {"acid", "operating_margin", "net_debt_to_ebitda", "interest_cover", "fcf_to_net_debt"}
    for key in ratios:
        assert f'"{key}"' in script, key


def snap():
    return json.loads((STATIC / "profiles.json").read_text(encoding="utf-8"))


def ratio_pairs():
    for c in snap()["companies"]:
        for key in ("acid", "operating_margin", "net_debt_to_ebitda", "interest_cover", "fcf_to_net_debt"):
            yield c, key, [next((r for r in c["ratios"] if r["ratio"] == key and r["fiscal_year"] == f["fiscal_year"]), None)
                           for f in c["filings"]]


def test_the_overview_shows_both_years_as_text_even_when_one_is_missing():
    # PR #97 review, finding 1: NVDA interest cover is 331.1x in FY2025 and not reported in
    # FY2026. The older value must show as text, not only as a bar.
    older_only = [(c["ticker"], key) for c, key, rs in ratio_pairs()
                  if rs[0] and rs[0]["status"] == "ok" and not (rs[1] and rs[1]["status"] == "ok")]
    assert older_only == [("NVDA", "interest_cover")]
    script = block("companies.html", "script")
    assert any(f'shown(p[0].r, rat) + " {arrow} " + shown(last.r, rat)' in script for arrow in ("\\u2192", "→"))


def test_one_large_value_does_not_squash_a_column():
    # Finding 1: the scale stops at the second-largest value when the largest is more than
    # twice it, and a bar beyond the scale gets a notch at its end. NVDA's 331.1x is three times
    # the next interest cover (COST 113.4x), so the clip applies there.
    script = block("companies.html", "script")
    assert "function limit(" in script and '"clip"' in script
    words = " ".join(visible("companies.html").split())
    assert "notch" in words
    ic = sorted(r["value"] for c, key, rs in ratio_pairs() if key == "interest_cover" for r in rs if r and r["status"] == "ok")
    assert ic[-1] > 2 * ic[-2]


def test_the_overview_puts_companies_without_a_value_last_whatever_the_direction():
    # Acceptance scenario 2.1: missing values go last, also when the sort is reversed.
    script = block("companies.html", "script")
    assert re.search(r"if \(va === null\) return 1;\s*if \(vb === null\) return -1;", script)


def test_the_overview_links_each_company_to_its_page():
    assert '"/company?ticker=" + encodeURIComponent(' in block("companies.html", "script")


def test_the_overview_draws_its_charts_in_the_page():
    script = block("companies.html", "script")
    assert 'createElementNS(SVG, "svg")' in script or "createElementNS(SVG" in script


# ---- the company page (FR-005 to FR-008, user stories 3 and 4) ----

def test_the_company_page_reads_the_ticker_and_the_snapshot():
    script = block("company.html", "script")
    assert 'fetch("/profiles.json"' in script and 'get("ticker")' in script
    assert 'is not" : "This address does not name") + " one of the 20 companies.' in script


def test_the_company_page_echoes_only_a_ticker_shaped_value():
    # PR #97 review, finding 6: any other text in the address is not shown on the page.
    assert "/^[A-Z.]{1,6}$/.test(asked)" in block("company.html", "script")


@pytest.mark.parametrize("name", ["companies.html", "company.html"])
def test_the_scripts_check_the_snapshot_version_and_sort_the_years(name):
    # Findings 7 and 9: an old cached snapshot of another shape shows the error message, and the
    # years are sorted, not assumed.
    script = block(name, "script")
    assert "data.schema !== 1" in script
    assert ".sort((a, b) => a.fiscal_year - b.fiscal_year)" in script


def test_the_company_page_shows_every_part_of_the_snapshot():
    # Matched as a read on the variable that holds it, so a different field with the same name
    # cannot pass it (PR #97 review, finding 8).
    script = block("company.html", "script")
    for field in ("data.checked_by.themes", "data.checked_by.party_roles", "t.check.reason", "t.check.verdict",
                  "r.figure_notes", "c.parties_left_out", "c.risk_changes", "ch.added", "ch.removed", "ch.unchanged",
                  "ch.reason", "r.formula", "r.inputs", "i.concept", "i.period_end", "q.checked", "q.item", "p.item",
                  "t.summary", "t.quotes", "r.note", "p.note", "r.reason", "f.url", "c.legal_name", "c.bank"):
        assert field in script, field


def test_the_company_page_marks_failed_quotes_as_not_checked():
    script = block("company.html", "script")
    assert "Found in the filing" in script and "No exact match in the filing" in script
    assert "apart from capital letters, the last mark or a page break" in script and "q.same_words" in script
    assert "!q.checked && !q.same_words" in script                              # the count in the theme's title


def test_the_source_label_says_item_1a_only_when_the_quote_is_inside_it():
    # PR #97 review, finding 3: a quote passes when found anywhere in the filing.
    script = block("company.html", "script")
    assert 'item === "1A"' in script
    assert "Elsewhere in the FY" in script and "Written by the model" not in script


def test_the_company_page_gives_the_right_reason_when_no_party_is_shown():
    # Acceptance scenario 3.2, FR-007 and PR #97 review, finding 2: "rarely name" only when the
    # model named nobody. Seven companies show none but had parties left out.
    script = " ".join(block("company.html", "script").split())
    assert "if (!c.parties.length && c.parties_left_out === 0)" in script
    assert "rarely name their suppliers" in script and "None of the named parties passed both checks." in script
    none_shown = [c["ticker"] for c in snap()["companies"] if not c["parties"] and c["parties_left_out"]]
    assert none_shown == ["AAPL", "BA", "CVX", "GOOGL", "MSFT", "PG", "XOM"]


def test_the_company_page_links_to_the_question_page_with_the_ticker():
    assert '"/question?ticker=" + encodeURIComponent(' in block("company.html", "script")


def test_links_to_the_sec_open_in_a_new_tab_without_a_referrer():
    script = block("company.html", "script")
    assert '"noopener noreferrer"' in script and "https://www.sec.gov/" in script


def test_the_company_page_follows_only_sec_links_from_the_snapshot():
    # A filing link from the data is used only when it is an https link to www.sec.gov.
    script = block("company.html", "script")
    assert re.search(r'startsWith\("https://www\.sec\.gov/"\)', script)


def test_every_snapshot_filing_link_is_an_sec_link():
    snap = json.loads((STATIC / "profiles.json").read_text(encoding="utf-8"))
    for c in snap["companies"]:
        for f in c["filings"]:
            assert f["url"].startswith("https://www.sec.gov/"), (c["ticker"], f["url"])


# ---- the question page reads ?ticker= (user story 4) ----

def test_the_question_page_fills_in_the_company_from_the_ticker():
    script = block("ask.html", "script")
    assert 'get("ticker")' in script and "URLSearchParams(location.search)" in script


def test_the_question_page_says_some_answers_check_only_their_first_10_quotes():
    # The final audit of main, 7 Dec 2026: the page said each quote is checked, but at Levels 0 to 2 and on
    # the Level 2 path of Levels 3 and 4 a quote past the 10th is shown as "not checked"
    # (api.MAX_QUOTES_CHECKED). The per-filing paths of Levels 3 and 4 check every quote (PR #231 review).
    page = " ".join((STATIC / "ask.html").read_text(encoding="utf-8").split())
    # A quote under quotecheck.MIN_CHARS is shown as "too short to check" (PR #231, fourth review).
    assert ("checks that each quote is really in the filing. A quote that is too short is marked \"too short to "
            "check\", and some answers check only their first 10 quotes and mark the rest \"not checked\".") in page
    assert "up to 10 quotes of an answer" not in page


def test_the_question_page_says_the_company_filter_holds_at_levels_2_to_4_only():
    # PR #97 review, finding 4: Level 0 has no search and Level 1 has no filter.
    # The bug hunt of 7 Dec 2026: Level 4 (M6) also keeps to the company's filings.
    script = " ".join(block("ask.html", "script").split())
    assert "At Levels 2 to 4, the search then keeps to its filings." in script
    assert "so the search keeps to its filings" not in script


def test_the_question_page_names_match_the_first_alias_of_each_company():
    # Level 2 finds every company by its name, but not every one by its ticker (src/procrisk/retrieve.py,
    # extract_filters), so the page starts the question with the company's first alias.
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    names = json.loads(re.search(r"const COMPANIES = (\{.*?\});", block("ask.html", "script"), flags=re.S).group(1))
    assert names == {t: a[0] for t, a in aliases.items()}


# ---- the disclaimer (owner's request, 30 Nov 2026) ----
# FR-002 asks for the limits on the first page and in the README. The owner asked for more: the
# same disclaimer on every page (PR #98 review, finding 7).

# Owner, 30 Nov 2026: it must say the demo shows AI tool development, not investment analysis.
DISCLAIMER = [
    "A demonstration of AI tool development only.",
    "This demo shows how an AI tool that reads company filings is built.",
    "It is not an investment analysis and not a real service.",
    "Its content was written by AI models and can be wrong.",
    "It has had no outside professional review.",            # owner, 4 Dec 2026
    "It is not investment advice, not a credit rating and not a recommendation to buy, sell or hold any security.",
    "Do not use it for an investment, credit or procurement decision.",
    "Read the companies' own filings, and ask a qualified adviser.",
]


def squash(s: str) -> str:
    return " ".join(s.split())


@pytest.mark.parametrize("name", ALL_PAGES.values())
def test_every_page_shows_the_disclaimer_before_its_content(name):
    # The owner asked for a clear disclaimer on every page, so that nobody uses the demo for a
    # real investment decision. It sits in the markup, above the page's heading, so it shows
    # even when the page's script or the snapshot fails.
    html = text(name)
    box = re.search(r'<aside class="disclaimer" role="note"[^>]*>(.*?)</aside>', html, flags=re.S)
    assert box, name
    words = squash(re.sub(r"<[^>]+>", " ", box.group(1)))
    for sentence in DISCLAIMER:
        assert sentence in words, (name, sentence)
    first = min(i for i in (html.find("<h1"), html.find('id="app"')) if i >= 0)
    assert box.start() < first, name


def box_text(name: str) -> str:
    box = re.search(r'<aside class="disclaimer" role="note"[^>]*>(.*?)</aside>', text(name), flags=re.S)
    return squash(re.sub(r"<[^>]+>", " ", box.group(1)).replace(" .", "."))


def readme_disclaimer() -> str:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    start = readme.index("## Disclaimer")
    assert start < readme.index("## For visitors")
    return readme[start:readme.index("\n## ", start + 1)]


def readme_warning_box() -> str:
    """The disclaimer's warning box, right under the README's title since 5 Dec 2026 (the owner)."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    start = readme.index("> [!WARNING]")
    assert start < readme.index("\n## ")
    return readme[start:readme.index("\n\n", start)]


def test_the_box_is_word_for_word_the_same_on_every_page_and_in_the_readme():
    # PR #98 review, finding 5: no page may drift.
    boxes = {name: box_text(name) for name in ALL_PAGES.values()}
    assert len(set(boxes.values())) == 1, boxes
    assert squash(" ".join(DISCLAIMER)) == next(iter(boxes.values()))
    # The README shows the disclaimer in a GitHub warning box (M4 task 9): drop the box markers.
    box = readme_warning_box()
    lead = squash(" ".join(l.lstrip("> ") for l in box.splitlines() if not l.startswith("> [!")).replace("**", ""))
    assert lead == squash(" ".join(DISCLAIMER))


def test_the_readme_has_the_same_disclaimer_near_the_top():
    section = squash(readme_warning_box())
    for sentence in DISCLAIMER:
        assert sentence in section, sentence


def test_the_readme_disclaimer_states_who_wrote_and_checked_what():
    # PR #98 review, findings 1, 3 and 4 (AGENTS.md rule 8). The live server shows the box only
    # after the owner's release, so the README speaks of the demo, not "the live demo".
    section = squash(readme_disclaimer())
    for part in ("DeepSeek V3.2", "Claude", "the author read every flagged theme",
                 "Answers on the question page are written by an AI model (DeepSeek V3.2) when you ask.",
                 "Only the quote check runs on them.",
                 "The quote check proves a quote is in the filing.",
                 "Every page of the demo shows the same disclaimer at the top."):
        assert part in section, part
    assert "live demo shows the same disclaimer" not in section


def test_the_story_page_says_it_is_a_demo_before_naming_its_users():
    # PR #98 review, finding 6: "For procurement analysts" next to "do not use it for a
    # procurement decision" read as a contradiction.
    eyebrow = re.search(r'<span class="eyebrow">([^<]*)</span>\s*<h1>', text("index.html")).group(1)
    assert eyebrow.startswith("An AI tool demo"), eyebrow


def test_the_disclaimer_holds_no_banned_judging_phrase():
    assert snapshot.judging_phrases(" ".join(DISCLAIMER)) == []


# ---- data freshness (owner's request, 30 Nov 2026) ----

# Final audit, finding 8: the theme check and the owner's review were on 29 Nov, the role check on 30 Nov.
FRESHNESS = ("Data as of: filings and figures pulled from the SEC on 24 and 25 Nov 2026, sector codes on "
             "30 Nov 2026, profiles made on 29 Nov 2026 and checked on 29 and 30 Nov 2026. "
             "It does not update by itself.")


@pytest.mark.parametrize("name", ALL_PAGES.values())
def test_every_page_says_how_old_the_data_is(name):
    # The 40 filings were saved at 20:21 on 24 Nov 2026 and the XBRL figures at 01:34 on 25 Nov,
    # local time (+11:00) [tested: file times in data/raw]. The sector codes were read on 30 Nov
    # (config/sectors.json). The profile run was 29 Nov (D51), the role check 30 Nov (D52).
    assert FRESHNESS in squash(visible(name)), name


def test_the_question_page_links_back_to_the_profiles():
    nav = re.search(r"<nav[^>]*>(.*?)</nav>", text("ask.html"), flags=re.S).group(1)
    assert re.findall(r'href="([^"]*)"', nav) == ["/", "/companies", "/question"]


def test_the_question_page_says_that_level_0_answers_from_memory():
    """Level 0 gets no text from the reports, so its answer has no quote (specs/007-search-tuning/level0.md)."""
    page = (ROOT / "src" / "procrisk" / "static" / "ask.html").read_text(encoding="utf-8")
    assert "Answers at Levels 1 to 4 usually quote the filing" in page and "Every answer quotes the filing" not in page
    script = block("ask.html", "script")
    assert "data.level === 0 && hasContent)" in script                        # no note about an answer that is not there
    assert "data.answer || hasValue || hasCompanies" in script                # a number or a list without text is an answer too
    assert "level === 0 ? [] : q.sources" in script and "if (level !== 0 && q.in_cited_chunk === false)" in script   # Level 0 gets no excerpt to cite
    assert "renderQuotes(data.quotes || [], box, data.level)" in script
    assert "the AI model declined to answer." in page                         # Level 0 has no excerpts to decline from
    assert "from the AI model's memory, not from a filing. It can be wrong" in page and "data.level === 0" in block("ask.html", "script")
