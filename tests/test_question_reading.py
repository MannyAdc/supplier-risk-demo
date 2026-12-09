"""How code reads the companies and years of a question (whole-project check, 5 Dec 2026). Made-up services: nothing is paid.

A first version of this fix used many wording rules, and two reviewers found good questions that it broke. So the rules are few,
and a question that fits none of them works as before."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import retrieve  # noqa: E402
from procrisk.agent import ai_router, assemble, nodes, router, router4  # noqa: E402

ALIASES = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
FILINGS = [{"accession": f"{t}-{y}", "ticker": t, "fiscal_year": y} for t in ("BA", "NVDA", "LMT") for y in (2024, 2025)] + [
    {"accession": f"AAPL-{y}", "ticker": "AAPL", "fiscal_year": y} for y in (2025, 2026)]


@pytest.mark.parametrize("question, years", [
    ("How did Boeing's revenue change from fiscal 2024 to 2025?", [2024, 2025]),
    ("Which companies mention tariffs in both fiscal 2024 and 2025?", [2024, 2025]),
    ("What was Boeing's revenue in fiscal years 2022 and 2023?", []),                    # the plural was never a filter, and later filings hold the answer
    ("Between fiscal year 2022 and fiscal year 2024, what changed at Intel?", [2022, 2024]),
    ("How did it change in fiscal 2025 vs 2026?", [2025, 2026]), ("In fiscal 2025/2026, what changed?", [2025, 2026]),
    ("What did Apple earn in fiscal 2025?", [2025]), ("What did Apple earn in 2025?", [])])
def test_every_year_of_a_list_is_read(question, years):
    assert retrieve.extract_filters(question, ALIASES).fiscal_years == years


@pytest.mark.parametrize("question, tickers", [
    ("Compare Boeing's and LMT's backlog", ["BA", "LMT"]), ("Compare Apple's and JP Morgan's net income", ["AAPL", "JPM"]),
    ("What did J.P. Morgan earn?", ["JPM"]), ("What was XOM's revenue?", ["XOM"]),
    ("WHAT WAS INTEL'S COST OF SALES?", ["INTC"]), ("Does Chevron mention PG&E?", ["CVX"]), ("Does Boeing discuss CAT scanners?", ["BA"]),
    ("Which audit firm signed the auditor's report in Apple's 10-K?", ["AAPL"]), ("Which companies mention NVIDIA?", ["NVDA"])])
def test_tickers_and_other_spellings_are_company_names_but_not_ordinary_words(question, tickers):
    """Level 2 keeps its filter for a company that is named, also as a topic. Levels 3 and 4 handle the topic."""
    assert retrieve.extract_filters(question, ALIASES).tickers == tickers


class Conn:
    """Keeps every search, and applies its filters (ticker, fiscal_year, accession) to made-up filings."""

    def __init__(self, filings):
        self.filings, self.seen = filings, []

    def execute(self, sql, params):
        self.seen.append((sql, list(params)))
        if sql.startswith("SELECT ticker"):
            self.rows = [(f["ticker"],) for f in self.filings if f["accession"] == params[0]]
            return self
        wanted = dict(zip(re.findall(r"(\w+) = ANY", sql), [p for p in params if isinstance(p, list)]))
        self.rows = [(f"{f['accession']}:0", f["accession"], f["ticker"], f["fiscal_year"], "1", "text", 0.5)
                     for f in self.filings if all(f[col] in values for col, values in wanted.items())]
        return self

    def fetchall(self):
        return self.rows


def test_a_search_inside_one_filing_keeps_the_topic_and_ignores_other_filters():
    """A company named as the topic was also a search filter, so every other company's filing returned nothing."""
    conn = Conn(FILINGS)
    found = nodes.make_search(conn, "[0]", 1024, 8, ALIASES)("Which companies mention NVIDIA in fiscal 2025?", "BA-2024")
    assert [c["accession"] for c in found] == ["BA-2024"]
    keyword = next(params for sql, params in conn.seen if "websearch" in sql)
    assert "nvidia" in keyword[0].lower()
    assert all("ticker = ANY" not in sql and "fiscal_year = ANY" not in sql for sql, _ in conn.seen)


@pytest.mark.parametrize("question, filing, words", [
    ("Does Apple mention tariffs?", "AAPL-2025", "mention or tariffs"),           # "mention" is searched since D119
    ("Do Boeing and Lockheed Martin mention tariffs?", "BA-2024", "mention or tariffs"),
    ("Which companies mention NVIDIA chips?", "BA-2024", "mention or NVIDIA or chips")])
def test_only_the_topic_company_stays_in_the_words_of_a_search_inside_one_filing(question, filing, words):
    """The names of the companies that are searched do not help inside one of their filings."""
    conn = Conn(FILINGS)
    nodes.make_search(conn, "[0]", 1024, 8, ALIASES)(question, filing)
    assert next(params for sql, params in conn.seen if "websearch" in sql)[0] == words
    assert words in nodes.research_queries(question, ALIASES)                             # Level 3's second search


def ai(question, reply, tool=ai_router):
    fn = tool.ai_route if tool is ai_router else tool.ai_route4
    return fn(question, ALIASES, FILINGS, lambda s, p: {"text": json.dumps(reply), "input_tokens": 1, "output_tokens": 1})


REPLY4 = {"relation": "both", "terms": ["tariff"]}
BOTH = pytest.mark.parametrize("tool", [ai_router, router4])


def reply(path, tickers=(), years=(), tool=ai_router):
    return {"path": path, "tickers": list(tickers), "fiscal_years": list(years), **(REPLY4 if tool is router4 else {})}


@BOTH
@pytest.mark.parametrize("question, ticker", [("Which companies mention NVIDIA?", "NVDA"), ("What companies mention Apple?", "AAPL"), ("Which companies mentioned Apple?", "AAPL"),
                                              ("Which companies name NVIDIA as a competitor?", "NVDA"), ("Which companies mention AAPL?", "AAPL"),
                                              ("Which firms mention Boeing's 737 MAX in their 10-K?", "BA"), ("Do any companies mention Google?", "GOOGL")])
def test_a_company_after_a_mention_word_is_the_topic_at_levels_3_and_4(tool, question, ticker):
    r = ai(question, reply("many", [ticker], tool=tool), tool).route
    assert r.path == "many" and r.tickers == () and len(r.accessions) == len({f["ticker"] for f in FILINGS})


@BOTH
@pytest.mark.parametrize("question", ["Which companies does Apple name as suppliers?", "Which companies mentioned by Apple are suppliers?", "q",
                                      "Describe Apple's main competitors. Which companies are they?", "Which companies are on the supplier list Apple publishes?",
                                      "Tell me which companies supply Apple and describe Apple's dependence on them."])
def test_a_company_asked_about_is_not_the_topic(tool, question):
    assert ai(question, reply("many", ["AAPL"], tool=tool), tool).route.path == "level2"


@BOTH
def test_a_year_that_belongs_to_the_topic_does_not_refuse_the_question(tool):
    """'the Inflation Reduction Act of 2022' names a year that is no fiscal year of a filing."""
    d = ai("Which companies mention the Inflation Reduction Act of 2022?", reply("many", (), [2022], tool=tool), tool)
    assert d.route.path == "many" and "2022" in d.note


@BOTH
def test_an_asked_year_that_is_not_held_is_said_in_the_answer(tool):
    """'Which companies mentioned tariffs in 2019?' was answered from the newest filings without a word."""
    note = ai("Which companies mentioned tariffs in 2019?", reply("many", (), [2019], tool=tool), tool).note
    assert "2019" in note and "newest filing" in note
    # The sentence speaks for the companies searched only: BA and LMT have no filing for fiscal 2026, but AAPL has one.
    note = ai("Do Boeing and Lockheed Martin mention tariffs in 2026?", reply("many", ["BA", "LMT"], [2026], tool=tool), tool).note
    assert note.startswith("BA and LMT have no filing for fiscal 2026 here")
    # One of two named years is held: only that one is searched, and the answer says so.
    assert ai("Which companies mentioned tariffs in 2019 or 2025?", reply("many", (), [2019, 2025], tool=tool), tool).note == "No filing here is for fiscal 2019."


def test_level_4_accepts_a_list_of_years_in_the_text():
    """It rejected 'fiscal 2024 and 2025', because the text rule read only 2024."""
    r = ai("Which companies mention tariffs in both fiscal 2024 and 2025?", reply("many_two_years", (), [2024, 2025], tool=router4), router4)
    assert r.route.path == "many_two_years"
    for text in ("Which companies mention tariffs in fiscal 2025?", "Which companies mention tariffs in fiscal 2024, 2025 and 2026?"):
        assert ai(text, reply("many_two_years", (), [2024, 2025], tool=router4), router4).fallback == "years did not match the question"


def test_a_year_without_filings_of_some_companies_is_said():
    """'Which companies mention tariffs in fiscal 2026?' did not say that the other companies have no such filing."""
    r = router.build_route("many", (), (2026,), FILINGS)
    assert "no filing for BA" in r.reason
    assert assemble.no_filing(r, FILINGS) == "No filing for fiscal 2026 in this demo: BA, LMT, NVDA."
    assert assemble.no_filing(router.build_route("many", (), (2025,), FILINGS), FILINGS) == ""


def test_a_year_without_a_filing_gets_a_helpful_refusal():
    """'What was Apple's revenue in fiscal 2024?' said "No matching excerpts were found", although a later filing shows it."""
    text = retrieve.no_filing_for_year(FILINGS, retrieve.Filters(["AAPL"], [2024]))
    assert "AAPL has no filing for fiscal 2024" in text and "fiscal 2025 and 2026" in text and "also show" in text
    assert retrieve.no_filing_for_year(FILINGS, retrieve.Filters(["AAPL"], [2025])) == ""
    assert retrieve.no_filing_for_year(FILINGS, retrieve.Filters([], [2024])) == "" == retrieve.no_filing_for_year(FILINGS, retrieve.Filters(["AAPL"], []))


def test_that_refusal_reaches_the_visitor(monkeypatch):
    from contextlib import contextmanager

    from fastapi.testclient import TestClient

    from procrisk import api
    sys.path.insert(0, str(ROOT / "tests"))
    from test_api import BUDGET, FakeConn, open_access
    monkeypatch.setattr(router, "load_filings", lambda conn: FILINGS)
    monkeypatch.setattr(retrieve, "level2", lambda conn, q, *a, **k: ([], retrieve.extract_filters(q, ALIASES)))

    @contextmanager
    def connect():
        yield FakeConn()
    deps = api.Deps(connect=connect, embed=lambda q, d: ("[0]", 7), call_model=lambda p: pytest.fail("no model call"), aliases=ALIASES, **BUDGET)
    body = TestClient(api.create_app(deps, access=open_access())).post("/ask", json={"question": "What was Apple's revenue in fiscal 2024?", "level": 2}).json()
    assert body["refused"] is True and "AAPL has no filing for fiscal 2024" in body["reason"]


def test_both_notes_reach_the_visitor_at_level_3():
    from dataclasses import replace

    sys.path.insert(0, str(ROOT / "tests"))
    from procrisk.agent import run_level3
    from test_agent_graph import FILINGS as ALL, MANY, Fakes
    route = router.build_route("many", (), (2026,), ALL)
    deps = replace(Fakes().deps(), route_question=lambda q: ai_router.AiDecision(route, "", "many", note="A note for the visitor."))
    answer = run_level3(MANY, deps=deps)["reply"]["answer"]
    assert "No filing for fiscal 2026 in this demo: AMD" in answer and answer.endswith("A note for the visitor.")


def test_both_notes_reach_the_visitor_at_level_4():
    sys.path.insert(0, str(ROOT / "tests"))
    from procrisk.agent import graph4
    from test_graph4 import Fakes, many
    old = graph4.run_graph4("Which companies discussed drought in 2015?", Fakes({**many(), "fiscal_years": [2015]}).deps())["reply"]["answer"]
    new = graph4.run_graph4("Which companies discuss drought in fiscal 2026?", Fakes({**many(), "fiscal_years": [2026]}).deps())["reply"]["answer"]
    assert "No filing here is for fiscal 2015" in old and "No filing for fiscal 2026 in this demo: AMD" in new


@BOTH
def test_the_refusal_names_the_year_that_is_not_held(tool):
    """It said 'The question names fiscal , which is outside the 40 filings': the routers had dropped the year."""
    route = ai("Which companies discuss drought in fiscal 2019?", reply("many", (), [2019], tool=tool), tool).route
    assert route.path == "outside" and "fiscal 2019, which is outside" in assemble.outside(route, FILINGS)["answer"]


def test_level_2_does_not_filter_on_a_company_that_is_only_the_topic():
    """ "Which companies mention NVIDIA?" searched only NVIDIA's own reports (whole-project check, 6 Dec 2026)."""
    conn = Conn(FILINGS)
    found, filters = retrieve.level2(conn, "Which companies mention NVIDIA?", "[0]", 1024, 8, ALIASES, exact=True)
    assert filters.tickers == []
    assert all("ticker = ANY" not in sql for sql, _ in conn.seen)
    assert {c["ticker"] for c in found} >= {"BA", "LMT"}
    keyword = next(params for sql, params in conn.seen if "websearch" in sql)
    assert "nvidia" in keyword[0].lower()


def test_level_2_still_filters_on_a_company_it_is_asked_about():
    conn = Conn(FILINGS)
    _, filters = retrieve.level2(conn, "Does Boeing mention NVIDIA?", "[0]", 1024, 8, ALIASES, exact=True)
    assert filters.tickers == ["BA", "NVDA"]


@pytest.mark.parametrize("question, tickers", [
    ("How did the company describe Apple's iPhone sales in fiscal 2024?", ["AAPL"]),   # one company, in the singular
    ("Did the company mention Tesla's recalls in fiscal 2024?", ["TSLA"]),
    ("Which companies mention Apple and Microsoft?", ["AAPL", "MSFT"]),                 # two companies: as before
    ("Which companies mention Apple or NVIDIA in fiscal 2024?", ["AAPL", "NVDA"]),
    ("How does the business describe Apple's dealings with other companies?", ["AAPL"]),   # the plural must be the subject
    ("Which company mentions Apple?", ["AAPL"]),
    ("Which Alphabet businesses describe Google Cloud in fiscal 2024?", ["GOOGL"]),   # the company named before the plural
    ("How do Amazon's businesses describe Amazon Web Services?", ["AMZN"]),
    ("Which of Boeing's businesses discuss Boeing Capital?", ["BA"]),
    ("Which firms cite NVIDIA?", [])])
def test_only_a_single_topic_company_of_a_many_companies_question_is_dropped(question, tickers):
    """The same rule as the AI router's (ai_router.drop_topic): one company, after a plural such as "companies"."""
    assert retrieve.search_filters(question, ALIASES).tickers == tickers


def test_a_topic_company_does_not_get_the_one_company_text(monkeypatch):
    from procrisk import search_text
    seen = []

    def level2(conn, question, qvec, dims, k, aliases, exact=False, corpus=None):
        seen.append(k)
        return [], retrieve.Filters()
    monkeypatch.setattr(retrieve, "level2", level2)
    search_text.level2_text("conn", "Which companies mention Apple?", "v", 1024, 8, ALIASES)
    assert seen == [8]


def test_the_routing_score_reads_refusal_years_like_the_routers():
    from procrisk import route_scoring
    q = {"question": "Which companies mention debt due in fiscal 2025 and 2030?", "expected_path": "many", "expected_tickers": [], "expected_fiscal_years": [2025]}
    assert route_scoring.expected_route(q, ALIASES, FILINGS).path == "many"
