"""Smaller bugs that a visitor could meet (whole-project check, 5 Dec 2026). Made-up services: nothing is paid."""
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from procrisk import answer, api, retrieve  # noqa: E402
from procrisk.quotecheck import check_quote  # noqa: E402
from test_api import BUDGET, CHUNK, fake_connect, open_access  # noqa: E402

TEXT = "Total net sales were $391,035 million in fiscal 2025, and the final $19.8 billion was utilized. Margin rose."


@pytest.mark.parametrize("quote, found", [
    ("Total net sales were $391", False), ("Total net sales were $391,035", True), ("sales were $391,035 million in fiscal 2025", True),
    ("in fiscal 2025, and the final $19", False), ("in fiscal 2025, and the final $19.8 billion", True), ("035 million in fiscal 2025, and the", False),
    ("Total net sales were $391,035 million in fiscal 2025,", True),
    # The quote keeps the comma or the point, for example when a model ends it with a full stop.
    ("in fiscal 2025, and the final $19.", False), ("Total net sales were $391,", False), (",035 million in fiscal 2025, and the", False),
    (".8 billion was utilized. Margin rose.", False), ("Total net sales were $391, ... the final $19.8 billion was utilized", False),
    ("the final $19.8 billion was utilized.", True)])
def test_a_number_cut_at_a_comma_or_a_point_is_not_found(quote, found):
    assert check_quote(quote, TEXT).found is found


def test_a_number_that_starts_with_a_point_is_not_cut_either():
    text = "Common stock, par value $.75 per share CVX New York Stock Exchange"
    assert check_quote("par value $.75 per share CVX New York", text).found
    assert not check_quote("75 per share CVX New York Stock Exchange", text).found and not check_quote("Common stock, par value $.", text).found


@pytest.mark.parametrize("refused, want", [('"partly"', False), ('"false"', False), ('"True"', True), ("true", True), ("null", None)])
def test_every_level_reads_an_odd_refused_value_in_the_same_way(refused, want):
    """Level 4 replaced an answer by a word check, because any text counted as a refusal there."""
    assert answer.parse_reply('{"answer": "Yes.", "refused": %s}' % refused)["refused"] is want


def ask(monkeypatch, level=2, reply=None, fail=False, **deps):
    def call(prompt):
        if fail:
            raise RuntimeError("ThrottlingException: secret details")
        return {"text": json.dumps(reply), "input_tokens": 5, "output_tokens": 3}
    monkeypatch.setattr(retrieve, "level2", lambda *a, **k: ([CHUNK], retrieve.Filters()))
    made = api.Deps(connect=fake_connect, embed=lambda q, d: ("[0]", 7), call_model=call, aliases={"AAPL": ["Apple"]}, **{**BUDGET, **deps})
    client = TestClient(api.create_app(made, access=open_access()), raise_server_exceptions=False)
    return client.post("/ask", json={"question": "What did Apple earn?", "level": level})


def test_a_failing_ai_service_gives_a_clear_502_at_levels_0_to_2(monkeypatch):
    r = ask(monkeypatch, fail=True)
    assert r.status_code == 502 and "secret" not in r.text and "RuntimeError" in r.text


@pytest.mark.parametrize("refused, want", [("partly", False), ("n/a", False), ("not refused", False), ("off", False), ("false", False), ("True", True), ("yes", True), (None, None),
                                           (0, False), (1, True), (True, True), ([], False), (["x"], False)])
def test_an_odd_refused_value_does_not_lose_a_paid_answer(monkeypatch, refused, want):
    r = ask(monkeypatch, reply={"answer": "It earned a lot.", "refused": refused, "quotes": []})
    assert r.status_code == 200 and r.json()["refused"] is want and r.json()["answer"] == "It earned a lot."


def test_each_quote_says_which_company_and_year_it_comes_from(monkeypatch):
    """The owner saw the same quote twice, with two report numbers. Chevron wrote the sentence in both of its reports."""
    quotes = [{"chunk_id": "0000093410-25-000009:00061", "quote": "a"}, {"chunk_id": "0000093410-26-000078:00063", "quote": "a"}, {"chunk_id": "x:1", "quote": "b"}]
    body = ask(monkeypatch, reply={"answer": "No.", "refused": False, "quotes": quotes}).json()
    assert [q["source"] for q in body["quotes"]] == ["Chevron, fiscal 2024 report", "Chevron, fiscal 2025 report", None]


def test_the_page_shows_a_repeated_quote_once_with_all_its_reports():
    page = (ROOT / "src" / "procrisk" / "static" / "ask.html").read_text(encoding="utf-8")
    assert "q.source" in page and "same.sources.push" in page and "filingOf(" not in page
    # the AI can name a report that does not hold the quote
    assert '(q.in_cited_chunk === true ? "From: " : "The AI names: ")' in page
    # the same excerpt cited twice shows once
    assert "!same.sources.some((s) => s.chunk_id === q.chunk_id)" in page
    # an excerpt outside the 40 reports gets a clear name
    assert '(s.name || "an unknown report")' in page


def test_the_reason_of_a_refusal_by_code_reaches_the_page(monkeypatch):
    """The page showed "the model declined" although no model was asked."""
    text = "The question names fiscal 2015, which is outside the 40 filings in this demo."
    result = {"path": "outside", "reason": "outside", "accessions": [], "reply": {"answer": text, "refused": True, "companies": []}, "steps": [],
              "filings_searched": [], "step_count": 1, "cost_usd": 0.0, "tickers": [], "fiscal_years": [], "router": "ai", "fallback": ""}
    body = ask(monkeypatch, level=3, level3=lambda *a: result).json()
    assert body["refused"] is True and body["reason"] == text
