"""The quote check must not let one question tie up the server (security review 1, finding 1).

Measured on the 40 real filings (26 Nov 2026, local database): 20 quotes at Level 0 took
59.8 s of CPU, because every quote normalized every filing again. Now each filing is
normalized once per server process, and at most MAX_QUOTES_CHECKED quotes are checked. Extra
quotes are still returned, marked "not_checked".
"""
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fastapi.testclient import TestClient  # noqa: E402
from test_api_access import CHUNK, CODE, FakeBudget, FakeConn  # noqa: E402

from procrisk import api  # noqa: E402

FILING = "Intro.\nWe rely on a limited number of suppliers for key components.\nEnd."
GOOD = "We rely on a limited number of suppliers for key components."


def client(monkeypatch, quotes, level=0):
    calls = {"connect": 0, "embed": 0, "model": 0, "level3": 0, "reserve": 0}
    # The cache of cleaned filing text is shared per process since the bug hunt (api.NORMALIZED,
    # specs/011-api-guards-every-level), so each test starts from an empty one.
    monkeypatch.setattr(api, "NORMALIZED", {})

    @contextmanager
    def connect():
        calls["connect"] += 1
        yield FakeConn()

    def model(prompt):
        return {"text": json.dumps({"answer": "x", "value": None, "companies": [], "refused": False,
                                    "quotes": quotes}), "input_tokens": 5, "output_tokens": 5}

    monkeypatch.setattr(api.retrieve, "level2", lambda *a, **k: ([CHUNK], api.retrieve.Filters(["AAPL"], [])))
    deps = api.Deps(connect=connect, embed=lambda q, d: ("[0]", 7), call_model=model, aliases={"AAPL": ["Apple"]},
                    budget=lambda level, kind: FakeBudget(calls), models={"answer": "a", "embed": "e"})
    return TestClient(api.create_app(deps, access=api.AccessGuard(code=CODE)))


def ask(c, level=0):
    return c.post("/ask", json={"question": "What supplier risk does Apple describe?", "level": level},
                  headers={"X-Access-Code": CODE}).json()


def test_each_filing_is_normalized_once_across_quotes_and_questions(monkeypatch):
    seen = []
    real = api.normalize
    monkeypatch.setattr(api, "normalize", lambda text: seen.append(len(text)) or real(text))
    quotes = [{"chunk_id": "x", "quote": f"Sentence {i} that is not in the filing at all, not one word."}
              for i in range(5)]
    c = client(monkeypatch, quotes)
    ask(c)
    ask(c)
    assert seen.count(len(FILING)) == 1


def test_levels_0_to_2_keep_the_cleaned_text_in_the_cache_levels_3_and_4_share(monkeypatch):
    # FR-002 of specs/011-api-guards-every-level: one cache, not three (PR #228, third review).
    quotes = [{"chunk_id": "x", "quote": "Sentence that is not in the filing at all, not one word."}]
    c = client(monkeypatch, quotes)
    assert api.NORMALIZED == {}
    ask(c, level=2)
    assert [text for text, _ in api.NORMALIZED.values()] == [FILING]


def test_the_filing_checks_get_the_normalized_text(monkeypatch):
    got = []
    real = api.check_quote

    def spy(quote, text, normalized_text=None):
        if text == FILING:
            got.append(normalized_text)
        return real(quote, text, normalized_text)
    monkeypatch.setattr(api, "check_quote", spy)
    ask(client(monkeypatch, [{"chunk_id": "x", "quote": GOOD}]))
    assert got and all(n is not None for n in got)


def test_at_most_ten_quotes_are_checked_and_the_rest_are_marked(monkeypatch):
    assert api.MAX_QUOTES_CHECKED == 10
    checked = []
    real = api.check_quote
    monkeypatch.setattr(api, "check_quote",
                        lambda q, t, n=None: checked.append(q) or real(q, t, n))
    quotes = [{"chunk_id": "x", "quote": GOOD if i == 12 else f"Sentence {i} not in the filing, not one word."}
              for i in range(15)]
    body = ask(client(monkeypatch, quotes))
    assert len(body["quotes"]) == 15
    assert [q["status"] for q in body["quotes"][10:]] == ["not_checked"] * 5
    assert all(q["status"] != "not_checked" for q in body["quotes"][:10])
    # Not checked means unknown, not "not in the excerpt" (PR #52 review).
    assert body["quotes"][12]["quote"] == GOOD and body["quotes"][12]["in_cited_chunk"] is None
    assert set(checked) == {q["quote"] for q in quotes[:10]}


# The bounded check gives the same results as the plain frozen check (PR #52 review)

FILING_A = ("Intro. Revenue grew strongly in the year because demand for our main products rose in every "
            'region we serve. We describe the "core" business segment and its long-term plans here. End.')
FILING_B = "Another filing. We rely on a limited number of suppliers for key components. End."
CHUNK_B = {"chunk_id": "b:00001", "accession": "b", "text": FILING_B}
VARIED = [
    {"chunk_id": "x", "quote": "Revenue grew strongly in the year because demand for our main products rose"},  # exact
    {"chunk_id": "x", "quote": "the “core”   business segment and its long-term plans"},           # normalized
    {"chunk_id": "x", "quote": "Revenue grew strongly in the year ... demand for our main products rose in every region"},
    {"chunk_id": "x", "quote": "Short quote."},                                                                   # too_short
    {"chunk_id": "x", "quote": "This sentence is in neither of the two filings used in this test."},              # not_found
    {"chunk_id": "b:00001", "quote": GOOD},                                                                       # cited chunk
]


@pytest.mark.parametrize("chunks", [[], [CHUNK_B]])
def test_the_bounded_check_matches_the_plain_check(chunks):
    texts = {"a": FILING_A, "b": FILING_B}
    reply = {"quotes": VARIED}
    plain = api.answer.check_quotes(reply, {c["chunk_id"]: c for c in chunks}, texts, api.check_quote)
    cache = {}
    first = api.check_quotes_bounded(reply, chunks, texts, cache)
    second = api.check_quotes_bounded(reply, chunks, texts, cache)   # from the cache
    assert first == plain and second == plain
    if not chunks:
        assert [q["status"] for q in plain] == ["exact", "normalized", "fragments", "too_short", "not_found",
                                                "exact"]


def test_items_that_are_not_quotes_do_not_use_up_the_limit():
    texts = {"a": FILING_A}
    reply = {"quotes": ["junk"] * 10 + [VARIED[0]]}
    out = api.check_quotes_bounded(reply, [], texts, {})
    assert [q["status"] for q in out] == ["exact"]


@pytest.mark.parametrize("value", ["a string", 7, None, {"quote": "x"}])
def test_a_quotes_value_that_is_not_a_list_gives_no_quotes(value):
    assert api.check_quotes_bounded({"quotes": value}, [], {"a": FILING_A}, {}) == []


def test_a_filing_loaded_again_is_normalized_again(monkeypatch):
    seen = []
    real = api.normalize
    monkeypatch.setattr(api, "normalize", lambda text: seen.append(text) or real(text))
    cache = {}
    reply = {"quotes": [{"chunk_id": "x", "quote": "the “core”   business segment and its long-term plans"}]}
    api.check_quotes_bounded(reply, [], {"a": FILING_A}, cache)
    out = api.check_quotes_bounded(reply, [], {"a": FILING_B}, cache)   # the filing text changed
    assert FILING_B in seen and out[0]["status"] == "not_found"


def test_each_text_is_checked_against_its_own_cleaned_copy_when_another_request_stores_between(monkeypatch):
    # Continued review of main, 8 Dec 2026: the check read the shared cache a second time, so another
    # request's store in between paired one text with another text's cleaned copy (specs/011, FR-008).
    # The fakes are not dicts: they offer only .get and storing an item, one read and one store, the calls the
    # check needs. Any other read or store (`[]`, `in`, .copy(), .items(), .update(), .setdefault() ...) raises,
    # so the test fails for it too (PR #236, first to fifth reviews: each fake that copied dict missed some calls).
    class Racy:
        # Store path: the cache is empty. Whatever the check stores, the cache then holds FILING_B's entry, as if
        # another request stored it right after.
        def __init__(self):
            self.data = {}

        def get(self, key, default=None):
            return self.data.get(key, default)

        def __setitem__(self, key, value):
            self.data[key] = (FILING_B, api.normalize(FILING_B))
    reply = {"quotes": [{"chunk_id": "x", "quote": GOOD}]}      # found only in FILING_B
    out = api.check_quotes_bounded(reply, [], {"a": FILING_A}, Racy())
    assert out[0]["status"] == "not_found"

    class RacyHit(Racy):
        # Hit path: the cache already holds this text's entry, so the check stores nothing. Another request
        # stores FILING_B right after each read, so a second read sees it.
        def get(self, key, default=None):
            found = self.data.get(key, default)
            self.data[key] = (FILING_B, api.normalize(FILING_B))
            return found
    hit = RacyHit()
    hit.data["a"] = (FILING_A, api.normalize(FILING_A))
    out = api.check_quotes_bounded(reply, [], {"a": FILING_A}, hit)
    assert out[0]["status"] == "not_found"


def test_a_normal_answer_is_unchanged(monkeypatch):
    body = ask(client(monkeypatch, [{"chunk_id": CHUNK["chunk_id"], "quote": GOOD}], level=2), level=2)
    assert [(q["status"], q["in_cited_chunk"]) for q in body["quotes"]] == [("exact", True)]


def test_the_page_explains_not_checked():
    page = (Path(__file__).resolve().parent.parent / "src" / "procrisk" / "static" / "ask.html").read_text(
        encoding="utf-8")
    assert "not_checked:" in page
