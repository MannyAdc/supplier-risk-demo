"""The profiles.json snapshot (M4 task 7, data-model.md "The snapshot file", contracts/pages.md).

The pages read only this file, so it carries every rule the pages must keep: a quote is shown
as checked only if the quote check passed, a flagged theme carries the checker's reason, a named
supplier or customer is shown only if its quote passed and a checker confirmed its role, the
figure notes sit next to their ratios, no score or rating field exists (FR-012), and no banned
judging phrase appears in a theme. These tests use small rows for assemble() and then check the
committed file itself. tests/test_db_snapshot.py runs gather() on real tables.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import snapshot  # noqa: E402

SNAPSHOT = ROOT / "src" / "procrisk" / "static" / "profiles.json"
RUN = "20261129_214524"


def rows():
    """The shape gather() returns from the database, for one company and one bank."""
    return {
        "run_id": RUN,
        "run": {"dry_run": False, "finished": True, "error": None, "filings_done": 3, "quotes_total": 6, "quotes_passed": 4},
        "filings": [
            {"ticker": "TST", "company": "TEST CO", "fiscal_year": 2024, "accession": "A24", "report_date": "2024-12-31", "url": "https://x/a24"},
            {"ticker": "TST", "company": "TEST CO", "fiscal_year": 2025, "accession": "A25", "report_date": "2025-12-31", "url": "https://x/a25"},
            {"ticker": "JPM", "company": "JPMORGAN", "fiscal_year": 2025, "accession": "J25", "report_date": "2025-12-31", "url": "https://x/j25"},
        ],
        "ratios": [
            {"ticker": "TST", "fiscal_year": 2025, "ratio": "interest_cover", "accession": "A25", "status": "ok", "value": 7.7,
             "reason": None, "note": None, "formula": "operating profit / interest paid",
             "inputs": [{"name": "interest paid", "concept": "InterestPaidNet", "value": 1000.0, "unit": "USD",
                         "period_end": "2025-12-31", "accession": "A25"},
                        {"name": "operating profit", "concept": "OperatingIncomeLoss", "value": 7700.5, "unit": "USD",
                         "period_end": "2025-12-31", "accession": "OTHER"}]},
            {"ticker": "JPM", "fiscal_year": 2025, "ratio": "acid", "accession": "J25", "status": "not_applicable", "value": None,
             "reason": "does not apply to banks", "note": None, "inputs": [], "formula": "f"},
        ],
        "themes": [
            {"theme_id": 1, "ticker": "TST", "fiscal_year": 2025, "position": 1, "title": "Supplier delays",
             "summary": "Parts may arrive late."},
            {"theme_id": 2, "ticker": "TST", "fiscal_year": 2025, "position": 2, "title": "Competition",
             "summary": "Rivals compete on price."},
        ],
        "quotes": [
            {"theme_id": 1, "party_id": None, "text": "Parts may arrive late from our suppliers.", "check_passed": True, "item": "1A"},
            {"theme_id": 1, "party_id": None, "text": "A paraphrase the model wrote itself.", "check_passed": False, "item": None, "same_words": True},
            {"theme_id": 2, "party_id": None, "text": "Our rivals compete on price every day.", "check_passed": True, "item": None},
            {"theme_id": None, "party_id": 9, "text": "Example Parts Ltd makes our parts.", "check_passed": True, "item": "1A"},
            {"theme_id": None, "party_id": 10, "text": "We bought Acquired Co.", "check_passed": False, "item": None},
            {"theme_id": None, "party_id": 11, "text": "Rival Inc competes with us.", "check_passed": True, "item": "1A"},
        ],
        "parties": [{"party_id": 9, "ticker": "TST", "fiscal_year": 2025, "name": "Example Parts Ltd", "role": "supplier"},
                    {"party_id": 10, "ticker": "TST", "fiscal_year": 2025, "name": "Acquired Co", "role": "supplier"},
                    {"party_id": 11, "ticker": "TST", "fiscal_year": 2025, "name": "Rival Inc", "role": "customer"}],
        "changes": [{"ticker": "TST", "kind": "added", "heading_text": "A new risk about artificial intelligence.",
                     "fiscal_year": 2025, "accession": "A25", "similarity": 0.1, "check_passed": True}],
        "statuses": [{"ticker": "TST", "status": "compared", "reason": None, "unchanged": 10, "total": 12},
                     {"ticker": "JPM", "status": "not_compared", "reason": "most headings were reworded", "unchanged": 7, "total": 43}],
    }


SECTORS = {"TST": {"sic": 1, "sic_description": "Test", "sector": "Testing"},
           "JPM": {"sic": 6021, "sic_description": "National Commercial Banks", "sector": "Banks"}}
NAMES = {"TST": ["Test"], "JPM": ["JPMorgan"]}


def checks():
    return [{"run": RUN, "theme": "TST-2025-1", "title": "Supplier delays", "checker": 1, "verdict": "fair",
             "flag": False, "reason": "Matches."},
            {"run": RUN, "theme": "TST-2025-2", "title": "Competition", "checker": 1, "verdict": "not_fair",
             "flag": True, "reason": "Adds a fact."}]


def party_checks():
    """Only parties whose quote passed are checked: Acquired Co is left out before the role check."""
    return [{"run": RUN, "ticker": "TST", "fiscal_year": 2025, "name": "Example Parts Ltd", "role": "supplier",
             "verdict": "right", "reason": "The text says it makes the company's parts."},
            {"run": RUN, "ticker": "TST", "fiscal_year": 2025, "name": "Rival Inc", "role": "customer",
             "verdict": "wrong", "reason": "The text names it as a competitor."}]


NOTES = [{"ticker": "TST", "fiscal_year": 2025, "ratios": ["interest_cover"], "text": "Interest paid is rounded."}]
PARTY_NOTES = [{"ticker": "TST", "fiscal_year": 2025, "name": "Example Parts Ltd", "text": "Sold through a distributor."}]


def build(r=None, theme_checks=None, roles=None, notes=None, party_notes=None):
    return snapshot.assemble(r or rows(), SECTORS, NAMES, checks() if theme_checks is None else theme_checks,
                             NOTES if notes is None else notes, party_checks() if roles is None else roles,
                             PARTY_NOTES if party_notes is None else party_notes)


def company(snap, ticker):
    return next(c for c in snap["companies"] if c["ticker"] == ticker)


def test_each_company_has_its_name_sector_filings_and_bank_flag():
    s = build()
    assert s["profile_run"] == RUN and [c["ticker"] for c in s["companies"]] == ["JPM", "TST"]
    t = company(s, "TST")
    assert (t["name"], t["sector"], t["bank"]) == ("Test", "Testing", False)
    assert [f["fiscal_year"] for f in t["filings"]] == [2024, 2025]
    assert company(s, "JPM")["bank"] is True


def test_a_quote_is_checked_only_if_the_quote_check_passed():
    theme = company(build(), "TST")["themes"][0]
    assert [(q["text"][:5], q["checked"]) for q in theme["quotes"]] == [("Parts", True), ("A par", False)]


def test_a_quote_that_differs_only_in_capital_letters_or_its_end_is_not_called_missing():
    """The pages called 96 quotes "written by the model". For 78 of them, the filing has the same words."""
    text = "Sales fell. However, the Company’s net sales are subject to volatility, and downward pressure."
    for quote, want in (("The Company's net sales are subject to volatility", True), ("the company’s net sales are subject to volatility.", True),
                        ("The Company's net sales are subject to sharp falls", False), ("Sales fell.", False)):
        assert snapshot.same_words(quote, text) is want, quote
    assert not snapshot.same_words("However, the company's ... downward pressure.", text)                    # text left out
    cut = "Members of Congress and others have\n15\nTable of Contents\nraised concerns about the price of the program."     # a page header inside a sentence
    assert snapshot.same_words("members of Congress and others have raised concerns about the price", cut)
    two = "Tariffs and trade rules\n15\nTable of Contents\nSupply shortages may hurt our sales"                            # two separate statements
    assert not snapshot.same_words("Tariffs and trade rules Supply shortages may hurt our sales", two)
    theme = company(build(), "TST")["themes"][0]
    assert [q["same_words"] for q in theme["quotes"]] == [False, True]          # a quote that passed needs no second look


def test_the_committed_snapshot_says_which_quotes_are_only_spelled_differently():
    quotes = [q for c in json.loads(SNAPSHOT.read_text(encoding="utf-8"))["companies"] for t in c["themes"] for q in t["quotes"]]
    assert Counter((q["checked"], q["same_words"]) for q in quotes) == {(True, False): 783, (False, True): 78, (False, False): 18}


def test_each_quote_says_whether_it_is_inside_item_1a():
    """PR #97 review, finding 3: a quote passes when it is anywhere in the filing. The page may
    say "Item 1A" only for a quote that is also inside the Item 1A text."""
    themes = company(build(), "TST")["themes"]
    assert [q["item"] for t in themes for q in t["quotes"]] == ["1A", None, None]
    assert company(build(), "TST")["parties"][0]["item"] == "1A"


def test_only_flagged_themes_carry_the_checkers_verdict_and_reason():
    s = build()
    themes = company(s, "TST")["themes"]
    assert themes[0]["check"] is None
    assert themes[1]["check"] == {"verdict": "not_fair", "reason": "Adds a fact."}


def test_the_checker_label_is_plain_words_for_a_visitor():
    """PR #96 review, finding 8: no internal decision numbers such as D50 on a visitor's page."""
    labels = build()["checked_by"]
    assert set(labels) == {"themes", "party_roles"}
    for text in labels.values():
        assert "Claude" in text and not re.search(r"\bD\d+\b", text)


@pytest.mark.parametrize("change, match", [
    ({"run": "20261201_000000"}, "another run"),      # PR #96 review, finding 2: a check of an older run
    ({"title": "Different title"}, "title"),          # the same position now holds another theme
])
def test_a_theme_check_of_another_run_or_theme_stops_the_export(change, match):
    c = checks()
    c[1].update(change)
    with pytest.raises(ValueError, match=match):
        build(theme_checks=c)


def test_a_theme_without_a_check_row_stops_the_export():
    with pytest.raises(ValueError, match="TST-2025-2"):
        build(theme_checks=checks()[:1])


def test_only_parties_with_a_passed_quote_and_a_confirmed_role_are_shown():
    """PR #96 review, finding 1: the quote check cannot check a role, so a checker confirms it."""
    t = company(build(party_notes=[]), "TST")
    assert t["parties"] == [{"fiscal_year": 2025, "name": "Example Parts Ltd", "role": "supplier",
                             "quote": "Example Parts Ltd makes our parts.", "item": "1A", "note": None}]
    assert t["parties_left_out"] == 2


def test_a_party_note_sits_next_to_its_party():
    """The owner kept LMT 2024 "Taiwan" with a note (30 Nov 2026): the direct seller is the U.S. Government."""
    assert company(build(), "TST")["parties"][0]["note"] == "Sold through a distributor."


@pytest.mark.parametrize("name", ["Rival Inc", "Acquired Co", "Nobody"])
def test_a_party_note_that_matches_no_shown_party_stops_the_export(name):
    """A note on a party that is left out, or a mistyped name, must not vanish silently."""
    bad = [{"ticker": "TST", "fiscal_year": 2025, "name": name, "text": "A note."}]
    with pytest.raises(ValueError, match=name):
        build(party_notes=bad)


def test_a_party_note_with_a_banned_judging_phrase_stops_the_export():
    bad = [{"ticker": "TST", "fiscal_year": 2025, "name": "Example Parts Ltd", "text": "A safe supplier."}]
    with pytest.raises(ValueError, match="safe supplier"):
        build(party_notes=bad)


@pytest.mark.parametrize("change, match", [
    ({"run": "20261201_000000"}, "another run"),
    ({"role": "customer"}, "role"),
    ({"name": "Someone Else"}, "Example Parts Ltd"),
])
def test_a_role_check_that_does_not_match_its_party_stops_the_export(change, match):
    p = party_checks()
    p[0].update(change)
    with pytest.raises(ValueError, match=match):
        build(roles=p)


def test_changes_and_figure_notes_are_carried():
    t = company(build(), "TST")
    assert t["risk_changes"]["status"] == "compared"
    assert t["risk_changes"]["added"] == [{"heading": "A new risk about artificial intelligence.", "fiscal_year": 2025, "checked": True}]
    ratio = t["ratios"][0]
    assert ratio["figure_notes"] == ["Interest paid is rounded."] and ratio["accession"] == "A25"
    assert company(build(), "JPM")["risk_changes"]["reason"] == "most headings were reworded"


def test_ratio_inputs_drop_the_repeated_accession_and_whole_number_decimals():
    """PR #96 review, finding 6: an input's accession is kept only when it differs from the ratio's."""
    inputs = company(build(), "TST")["ratios"][0]["inputs"]
    assert inputs[0] == {"name": "interest paid", "concept": "InterestPaidNet", "value": 1000, "unit": "USD",
                         "period_end": "2025-12-31"}
    assert isinstance(inputs[0]["value"], int)
    assert inputs[1]["accession"] == "OTHER" and inputs[1]["value"] == 7700.5


def test_a_figure_note_that_matches_no_ratio_stops_the_export():
    """PR #96 review, finding 7: a mistyped ratio or year must not vanish silently."""
    bad = [{"ticker": "TST", "fiscal_year": 2024, "ratios": ["interest_cover"], "text": "Wrong year."}]
    with pytest.raises(ValueError, match="TST 2024"):
        build(notes=bad)


@pytest.mark.parametrize("change", [
    {"dry_run": True}, {"finished": False}, {"error": "throttled"},
    {"filings_done": 2}, {"quotes_total": 5}, {"quotes_passed": 3},
])
def test_a_partial_or_mismatched_run_stops_the_export(change):
    """PR #96 review, finding 9: the run's own counts must match the rows exported."""
    r = rows()
    r["run"].update(change)
    with pytest.raises(ValueError, match=RUN):
        build(r)


@pytest.mark.parametrize("phrase", ["low risk", "High Risk", "high-risk", "Low  risk", "risk-score", "credit score",
                                    "we recommend", "strong buy"])
def test_a_banned_judging_phrase_stops_the_export(phrase):
    r = rows()
    r["themes"][0]["summary"] = f"This is a {phrase} matter."
    with pytest.raises(ValueError, match="TST-2025-1"):
        build(r)


def test_the_disclaimer_and_plain_words_pass_and_hide_no_banned_phrase():
    """PR #96 review, finding 5: "not a credit rating" holds no banned phrase, so no allow-list is
    needed, and nothing may hide a banned phrase that sits next to it."""
    r = rows()
    r["themes"][0]["summary"] = "This is not a credit rating. We sell products and value safety."
    build(r)
    assert snapshot.judging_phrases("This is not a credit rating, but a high risk.") == ["high risk"]


def test_a_company_without_a_sector_stops_the_export():
    with pytest.raises(KeyError, match="TST"):
        snapshot.assemble(rows(), {"JPM": SECTORS["JPM"]}, NAMES, checks(), NOTES, party_checks(), PARTY_NOTES)


def test_write_leaves_out_indent(tmp_path):
    path = tmp_path / "p.json"
    snapshot.write(path, build())
    text = path.read_text(encoding="utf-8")
    assert text.count("\n") == 1 and json.loads(text) == build()


def keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from keys(v)


# ---- the committed file ----

def committed():
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def jsonl(path):
    return [json.loads(l) for l in (ROOT / path).read_text(encoding="utf-8").splitlines() if l.strip()]


def test_the_committed_snapshot_has_the_20_companies_and_the_run_counts():
    s = committed()
    companies = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["tickers"]
    assert sorted(c["ticker"] for c in s["companies"]) == sorted(companies)
    themes = [t for c in s["companies"] for t in c["themes"]]
    quotes = [q for t in themes for q in t["quotes"]]
    # D51: 948 quotes, 848 passed. 69 of them are party quotes, 65 passed.
    assert len(themes) == 303 and len(quotes) == 879 and sum(q["checked"] for q in quotes) == 783
    assert sum(t["check"] is not None for t in themes) == 8
    assert sum(len(c["ratios"]) for c in s["companies"]) == 200


def test_the_committed_snapshot_marks_item_1a_only_on_found_quotes():
    # PR #97 review, finding 3. profiles.py sets item to "1A" only for a passed quote that is
    # also inside the Item 1A text.
    s = committed()
    quotes = [q for c in s["companies"] for t in c["themes"] for q in t["quotes"]]
    quotes += [p for c in s["companies"] for p in c["parties"]]
    assert all(q["item"] in ("1A", None) for q in quotes)
    assert all(q.get("checked", True) or q["item"] is None for q in quotes)


def test_every_company_has_two_filings_oldest_first():
    # PR #97 review, finding 7: the pages draw two years, older first.
    for c in committed()["companies"]:
        years = [f["fiscal_year"] for f in c["filings"]]
        assert len(years) == 2 and years[0] < years[1], (c["ticker"], years)


def test_the_committed_snapshot_shows_only_parties_the_role_check_confirmed():
    s = committed()
    roles = jsonl("docs/checks/party-check.jsonl")
    assert len(roles) == 65 and {r["run"] for r in roles} == {s["profile_run"]}
    right = {(r["ticker"], r["fiscal_year"], r["name"], r["role"]) for r in roles if r["verdict"] == "right"}
    shown = [(c["ticker"], p["fiscal_year"], p["name"], p["role"]) for c in s["companies"] for p in c["parties"]]
    assert sorted(shown) == sorted(right)
    assert len(shown) + sum(c["parties_left_out"] for c in s["companies"]) == 69


def test_the_committed_snapshot_notes_that_the_us_government_sells_to_taiwan():
    """Owner's decision, 30 Nov 2026: keep LMT 2024 "Taiwan" as a customer, with a note that the
    direct seller to Taiwan is the U.S. Government (foreign military sales)."""
    s = committed()
    taiwan = next(p for p in company(s, "LMT")["parties"] if p["name"] == "Taiwan")
    assert taiwan["fiscal_year"] == 2024 and "U.S. Government" in taiwan["quote"]
    assert "U.S. Government" in taiwan["note"] and "foreign military sales" in taiwan["note"]
    assert [(c["ticker"], p["name"]) for c in s["companies"] for p in c["parties"] if p["note"]] == [("LMT", "Taiwan")]
    page = (ROOT / "docs" / "checks" / "party-check.md").read_text(encoding="utf-8")
    assert "The owner kept" in page and "The owner decides whether to keep it" not in page


def test_the_party_check_page_gives_the_counts_of_its_file():
    roles = jsonl("docs/checks/party-check.jsonl")
    page = (ROOT / "docs" / "checks" / "party-check.md").read_text(encoding="utf-8")
    n = Counter(r["verdict"] for r in roles)
    assert set(n) <= {"right", "wrong", "unsure"}
    assert f"**{n['right']} of 65 roles confirmed" in page
    for r in roles:
        if r["verdict"] != "right":
            assert r["name"] in page, r["name"]


def test_the_committed_snapshot_has_no_score_rating_or_judging_phrase():
    s = committed()
    assert not [k for k in keys(s) if "score" in k.lower() or "rating" in k.lower()]
    for c in s["companies"]:
        for t in c["themes"]:
            assert snapshot.judging_phrases(t["title"] + " " + t["summary"]) == [], (c["ticker"], t["title"])


def test_the_committed_snapshot_matches_the_theme_check_file():
    s = committed()
    rows_ = jsonl("docs/checks/theme-check.jsonl")
    assert {r["run"] for r in rows_} == {s["profile_run"]}
    by_code = {r["theme"]: r for r in rows_}
    for c in s["companies"]:
        for t in c["themes"]:
            row = by_code[f"{c['ticker']}-{t['fiscal_year']}-{t['position']}"]
            assert row["title"] == t["title"] and (t["check"] is not None) == row["flag"]


def test_the_committed_snapshot_is_written_without_indent():
    text = SNAPSHOT.read_text(encoding="utf-8")
    assert text.count("\n") == 1
    s = json.loads(text)
    for c in s["companies"]:
        for r in c["ratios"]:
            assert all(i.get("accession") != r["accession"] for i in r["inputs"])


def test_the_build_script_writes_the_snapshot_and_calls_no_model():
    script = (ROOT / "scripts" / "build_snapshot.py").read_text(encoding="utf-8")
    assert "snapshot.gather" in script and "snapshot.assemble" in script and "profiles.json" in script
    assert "party-check.jsonl" in script and "party_notes.json" in script
    for word in ("bedrock", "boto3", "converse", "requests"):
        assert word not in script.lower()
