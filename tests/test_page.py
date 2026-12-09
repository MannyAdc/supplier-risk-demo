"""The question page, at GET /question since M4 task 6 (M3 task T007, FR-003, contracts/api.md).

The page is one static HTML file with one inline style block and one inline script block.
It loads nothing from outside, and the server sends a Content-Security-Policy that allows
only those two blocks (by their SHA-256 hashes) and requests to this server. Until M4 task 6
it was served at /. The story page now takes / (tests/test_pages.py).
"""
import base64
import hashlib
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from test_api_access import CODE, make_client  # noqa: E402

from procrisk import api  # noqa: E402

PAGE_FILE = Path(__file__).resolve().parent.parent / "src" / "procrisk" / "static" / "ask.html"


def page_text() -> str:
    return PAGE_FILE.read_text(encoding="utf-8")


def block(tag: str) -> str:
    found = re.findall(rf"<{tag}>(.*?)</{tag}>", page_text(), flags=re.S)
    assert len(found) == 1, f"exactly one <{tag}> block"
    return found[0]


def sha256_source(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode() + "'"


def test_the_page_is_served_without_a_code(monkeypatch):
    r = make_client(monkeypatch).get("/question")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert r.text == page_text()


def test_the_page_works_while_the_database_is_down(monkeypatch):
    c = make_client(monkeypatch, db={"up": False, "chunks": 1, "table": True})
    assert c.get("/question").status_code == 200 and c.calls["connect"] == 0


def test_the_page_is_an_open_path():
    assert "/question" in api.OPEN_PATHS


def test_the_fields_are_code_question_and_level():
    html = page_text()
    assert re.search(r'<input[^>]*id="code"[^>]*type="password"', html)
    assert re.search(r'<textarea[^>]*id="question"[^>]*minlength="3"[^>]*maxlength="500"', html)
    levels = re.findall(r'<option value="(\d)"( selected)?>', html)
    assert [v for v, _ in levels] == ["0", "1", "2", "3", "4"]      # 4: M6 T6b (D80)
    assert [v for v, s in levels if s] == ["2"]


def test_nothing_is_loaded_from_outside():
    # M4 task 6: the page gets the shared navigation, so links to this server's own pages
    # (href="/...") are allowed. Nothing else: no src, no action, no other host.
    html = page_text()
    assert not re.search(r"\b(src|action)\s*=", html, flags=re.I)
    assert all(h.startswith("/") and not h.startswith("//") for h in re.findall(r'\bhref\s*=\s*"([^"]*)"', html))
    assert not re.search(r"https?:|//[a-z0-9.-]+\.[a-z]", html, flags=re.I)
    assert "@import" not in html and "url(" not in html


def test_the_script_never_writes_html_from_data():
    # Model and filing text are shown with textContent only, never parsed as HTML (FR-003, T008).
    script = block("script")
    for unsafe in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "Function("):
        assert unsafe not in script
    assert "textContent" in script


def test_the_code_is_kept_only_in_the_field():
    script = block("script")
    for store in ("localStorage", "sessionStorage", "document.cookie", "indexedDB"):
        assert store not in script


def test_the_page_asks_this_server_with_the_code_header():
    script = block("script")
    assert 'fetch("/ask"' in script and '"X-Access-Code"' in script


@pytest.mark.parametrize("status", ["401", "413", "422", "429", "502", "503"])
def test_the_page_has_plain_words_for_each_error(status):
    assert f"{status}:" in block("script")


def test_the_page_reads_every_part_of_an_answer():
    # Matched as "data.field" or "q.field" or "f.field", so a function name cannot pass it (PR #49 review).
    script = block("script")
    for field in ("data.notice", "data.answer", "data.refused", "data.reason", "data.quotes", "q.status",
                  "q.in_cited_chunk", "q.chunk_id", "data.route", "data.filings_searched", "f.verdict",
                  "data.step_count", "data.cost_usd", "data.tokens"):
        assert field in script, field


def test_the_page_shows_both_cost_and_tokens_at_every_level():
    # The owner (26 Nov 2026): both money and tokens in the record. No "Levels 0 to 2" special text.
    script = block("script")
    assert "Levels 0 to 2 report tokens" not in script
    assert re.search(r'"Cost: USD "', script) and re.search(r'"Model tokens: "', script)


def test_no_form_field_has_a_name():
    # With no name, a form that is sent without the script still carries no code (PR #49 review).
    assert not re.search(r"<(input|textarea|select)[^>]*\bname=", page_text())


def test_line_breaks_in_answers_and_quotes_are_kept():
    style = block("style")
    for selector in ("blockquote", "td", ".answer"):
        rule = re.search(rf"(^|\n)\s*[^{{\n]*{re.escape(selector)}[^{{]*\{{([^}}]*)\}}", style)
        assert rule and "white-space: pre-wrap" in rule.group(2), selector


def test_a_render_error_and_a_hung_request_get_plain_words():
    script = block("script")
    assert re.search(r"try\s*\{\s*renderAnswer\(data\)", script)
    assert "AbortSignal.timeout(" in script and '"TimeoutError"' in script


def test_the_route_parts_are_separate_lines():
    script = block("script")
    for label in ('"Path: "', '"Reason: "', '"Steps used: "'):
        assert label in script


def test_the_csp_is_the_same_for_a_windows_line_ending_copy(monkeypatch, tmp_path):
    lf_html, lf_headers = api.load_page()
    crlf = tmp_path / "ask.html"
    crlf.write_bytes(PAGE_FILE.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
    monkeypatch.setattr(api, "PAGE_FILE", crlf)
    html, headers = api.load_page()
    assert headers["Content-Security-Policy"] == lf_headers["Content-Security-Policy"] and html == lf_html


def test_a_page_with_two_script_blocks_is_refused(monkeypatch, tmp_path):
    bad = tmp_path / "ask.html"
    bad.write_text(page_text().replace("</body>", "<script>1</script></body>"), encoding="utf-8")
    monkeypatch.setattr(api, "PAGE_FILE", bad)
    with pytest.raises(ValueError, match="script"):
        api.load_page()


def test_the_server_sends_a_strict_content_security_policy(monkeypatch):
    r = make_client(monkeypatch).get("/question")
    csp = r.headers["content-security-policy"]
    assert "default-src 'none'" in csp
    assert f"script-src {sha256_source(block('script'))}" in csp
    assert f"style-src {sha256_source(block('style'))}" in csp
    assert "connect-src 'self'" in csp and "frame-ancestors 'none'" in csp
    assert "base-uri 'none'" in csp and "form-action 'none'" in csp
    assert "unsafe-inline" not in csp and "unsafe-eval" not in csp
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["referrer-policy"] == "no-referrer"


def test_the_question_page_is_served_at_its_own_path(monkeypatch):
    # M4 task 11 (contracts/pages.md): the question page has its own path, /question, and the
    # story page took / in task 6. A ticker in the query string is not part of the path.
    c = make_client(monkeypatch)
    for url in ("/question", "/question?ticker=BA"):
        r = c.get(url)
        assert r.status_code == 200 and r.text == page_text(), url
        assert r.headers["content-security-policy"] == api.load_page()[1]["Content-Security-Policy"]
    assert c.get("/").text != page_text()
    # PR #88 review, finding 4: a trailing slash must not serve a second copy. It was a redirect.
    # Security review 3, finding 2: that redirect said http://, so it is now "not found".
    r = c.get("/question/", follow_redirects=False)
    assert r.status_code == 404 and "location" not in r.headers
    assert c.calls["connect"] == 0


def test_load_page_serves_any_page_file_with_its_own_hashes(tmp_path):
    # M4 task 11 (PR #84 review, finding 2): each page gets a Content-Security-Policy pinned to
    # its own script and style.
    other = tmp_path / "other.html"
    other.write_text("<html><head><style>p{color:red}</style></head><body><p>x</p>"
                     "<script>let a = 1;</script></body></html>", encoding="utf-8")
    html, headers = api.load_page(other)
    csp = headers["Content-Security-Policy"]
    assert f"script-src {sha256_source('let a = 1;')}" in csp
    assert f"style-src {sha256_source('p{color:red}')}" in csp
    assert csp != api.load_page()[1]["Content-Security-Policy"]
    assert html.startswith("<html>")


def test_a_page_with_a_style_attribute_is_refused(tmp_path):
    # A hash-only style-src blocks style= attributes, so a page with one would look broken.
    # contracts/pages.md: "No style= attribute anywhere in a page".
    # PR #88 review, finding 2: attribute names are case-insensitive, and "/" can separate them.
    for attr in ('<p style="color:red">x</p>', '<p STYLE="color:red">x</p>', '<p/style="color:red">x</p>',
                 '<p class="a" style = "color:red">x</p>'):
        bad = tmp_path / "bad.html"
        bad.write_text(page_text().replace("<body>", "<body>" + attr, 1), encoding="utf-8")
        with pytest.raises(ValueError, match="style="):
            api.load_page(bad)


def test_the_word_style_in_script_or_text_is_not_an_attribute(tmp_path):
    # Finding 2: only tags are checked, so a script variable or plain text is fine.
    ok = tmp_path / "ok.html"
    ok.write_text("<html><head><style>p{color:red}</style></head><body><p>a style = b, lifestyle=1</p>"
                  "<script>let style = 1; el.style='x';</script></body></html>", encoding="utf-8")
    html, headers = api.load_page(ok)
    assert "script-src 'sha256-" in headers["Content-Security-Policy"]


def test_the_page_does_not_need_the_code_but_questions_do(monkeypatch):
    c = make_client(monkeypatch)
    assert c.get("/question").status_code == 200
    assert c.post("/ask", json={"question": "What supplier risk does Apple describe?"}).status_code == 401
    assert c.post("/ask", json={"question": "What supplier risk does Apple describe?"},
                  headers={"X-Access-Code": CODE}).status_code == 200
