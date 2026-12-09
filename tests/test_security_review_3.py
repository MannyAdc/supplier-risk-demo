"""Security review 3: the public company pages (30 Nov 2026, docs/security/review-3.md).

A fresh reviewer whose only task was security read the M4 pages, /profiles.json, the open paths,
the Content-Security-Policy and Caddy's compression. No high or medium finding. The owner chose
"Fix all". Finding 1 (the open snapshot can be downloaded in a loop) is a stated limit in
docs/LIMITS.md, not code. These tests pin findings 2 to 5 and the PR #110 review fixes.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from test_api_access import NO_CALLS, QUESTION, make_client, slow_client  # noqa: E402

from procrisk import api  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "src" / "procrisk" / "static"
PAGES = {"/": "index.html", "/companies": "companies.html", "/company": "company.html", "/question": "ask.html"}


# ---- finding 2: a trailing slash gave a redirect to plain http ----

@pytest.mark.parametrize("url", ["/companies/", "/company/?ticker=BA", "/question/", "/profiles.json/"])
def test_a_trailing_slash_is_not_found_not_a_redirect(monkeypatch, url):
    # Uvicorn sees http behind Caddy, so the redirect said http:// and repeated the Host header.
    c = make_client(monkeypatch)
    r = c.get(url, follow_redirects=False, headers={"Host": "evil.example"})
    assert r.status_code == 404 and "location" not in r.headers, (url, r.status_code, r.headers)
    assert c.calls == NO_CALLS


def test_the_pages_without_a_slash_still_work(monkeypatch):
    c = make_client(monkeypatch)
    for path in [*PAGES, "/profiles.json"]:
        assert c.get(path).status_code == 200, path


# ---- finding 3: requests with no code filled the failed-tries window ----

def test_requests_with_no_code_are_not_counted_as_failed_tries(monkeypatch):
    c, clock, slept = slow_client(monkeypatch)
    for _ in range(api.FAILS_BEFORE_DELAY + 5):
        r = c.post("/search", json={"question": QUESTION, "level": 2})      # no X-Access-Code header
        assert r.status_code == 401
    assert slept == []
    # A real guess, with a header, still counts and still waits after the limit.
    for _ in range(api.FAILS_BEFORE_DELAY):
        c.post("/search", json={"question": QUESTION, "level": 2}, headers={"X-Access-Code": "wrong"})
    assert slept == []
    c.post("/search", json={"question": QUESTION, "level": 2}, headers={"X-Access-Code": "wrong"})
    assert slept == [api.FAIL_DELAY_SECONDS]


def test_an_empty_code_header_is_still_a_try(monkeypatch):
    c, clock, slept = slow_client(monkeypatch)
    for _ in range(api.FAILS_BEFORE_DELAY + 1):
        c.post("/search", json={"question": QUESTION, "level": 2}, headers={"X-Access-Code": ""})
    assert slept == [api.FAIL_DELAY_SECONDS]


# ---- finding 4: CSP hardening ----

def csp(name):
    return api.load_page(STATIC / name)[1]["Content-Security-Policy"]


def test_the_story_page_may_fetch_nothing():
    assert "connect-src 'none'" in csp("index.html")
    for name in ("companies.html", "company.html", "ask.html"):
        assert "connect-src 'self'" in csp(name), name


@pytest.mark.parametrize("name", PAGES.values())
def test_every_page_asks_the_browser_to_refuse_html_from_strings(name):
    assert "require-trusted-types-for 'script'" in csp(name)


@pytest.mark.parametrize("name", PAGES.values())
def test_no_other_way_to_turn_text_into_html(name):
    script = (STATIC / name).read_text(encoding="utf-8").split("<script>")[1].split("</script>")[0]
    for unsafe in ("DOMParser", "createContextualFragment", "setHTMLUnsafe", "parseHTMLUnsafe", "srcdoc"):
        assert unsafe not in script, (name, unsafe)


# ---- finding 5: no links or markup in the model-written snapshot text ----

def strings(value, key=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from strings(v, k)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v, key)
    elif isinstance(value, str):
        yield key, value


def bad_strings(snap) -> list:
    """Every snapshot string that holds a link or markup, and every filing link not on sec.gov."""
    bad = []
    for key, value in strings(snap):
        if key == "url":
            if not value.startswith("https://www.sec.gov/"):
                bad.append((key, value))
        elif any(b in value.lower() for b in ("<", ">", "http:", "https:", "www.", "javascript:")):
            bad.append((key, value[:80]))
    return bad


def test_the_snapshot_text_has_no_links_or_markup():
    snap = json.loads((STATIC / "profiles.json").read_text(encoding="utf-8"))
    assert sum(1 for _ in strings(snap)) > 1000
    assert bad_strings(snap) == []


# ---- the record ----

def test_the_review_is_recorded_like_the_first_two():
    text = (ROOT / "docs" / "security" / "review-3.md").read_text(encoding="utf-8")
    for needle in ("# Security review 3", "## Method", "## Result in short", "## Findings",
                   "## Checked and found sound", "## Owner's decision", '"Fix all"', "e54a52f"):
        assert needle in text, needle
    for n in range(1, 6):
        assert f"### {n}. " in text, n


def test_finding_1_is_limited_and_stated():
    # The free pages stop after 5 GB since a start (tests/test_page_downloads.py). The USD 3 cap covers model calls only.
    limits = (ROOT / "docs" / "LIMITS.md").read_text(encoding="utf-8")
    line = next(l for l in limits.splitlines() if "/profiles.json" in l)
    assert "free pages stop after 5 GB" in line and "USD 3" in line and "review-3" in line


def test_the_readme_names_three_reviews():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    start = readme.index("\n## Limits")
    limits = readme[start:readme.index("\n## ", start + 1)]
    assert "docs/security/review-3.md" in limits and "code reviews only" not in limits
    assert "Three security reviews" in limits


def test_the_snapshot_check_would_catch_a_link():
    # PR #110 review, finding 2: the self-test runs the real check, so the check must be able to fail.
    fake = {"companies": [{"themes": [{"summary": "See WWW.example.com for more"},
                                      {"summary": "<b>bold</b>"}],
                           "filings": [{"url": "https://evil.example/"}, {"url": "https://www.sec.gov/x"}]}]}
    assert bad_strings(fake) == [("summary", "See WWW.example.com for more"), ("summary", "<b>bold</b>"),
                                 ("url", "https://evil.example/")]


# ---- PR #110 review fixes ----

def test_review_1_the_size_is_what_caddy_sends():
    caddy = (ROOT / "deploy" / "Caddyfile").read_text(encoding="utf-8")
    assert "102,866 with gzip, 100,464 with zstd" in caddy
    for path in ("docs/LIMITS.md", "docs/security/review-3.md"):
        text = (ROOT / path).read_text(encoding="utf-8")
        assert "97 KB" not in text and "about 103 KB with gzip" in text, path


def test_review_4_the_five_page_routes_are_named():
    text = (ROOT / "docs" / "security" / "review-3.md").read_text(encoding="utf-8")
    assert "All five open routes" not in text
    assert "All five page routes (`/`, `/companies`, `/company`, `/question`, `/profiles.json`)" in text


@pytest.mark.parametrize("name", PAGES.values())
def test_review_5_a_page_that_may_not_connect_has_no_other_way_to_load(name):
    if "connect-src 'none'" not in csp(name):
        return
    script = (STATIC / name).read_text(encoding="utf-8").split("<script>")[1].split("</script>")[0]
    for other in ("fetch", "XMLHttpRequest", "EventSource", "WebSocket", "sendBeacon", "import("):
        assert other not in script, (name, other)


def test_review_6_no_trusted_types_policy_may_be_made():
    for name in PAGES.values():
        assert "trusted-types 'none'" in csp(name), name


def test_the_two_mistakes_are_logged():
    assert (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8").count("PR #110") >= 2
