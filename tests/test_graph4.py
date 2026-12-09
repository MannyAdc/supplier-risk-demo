"""M6 task T4: the Level 4 loop, end to end on fakes (specs/005-level3-search research R2 and R3, D77).

Level 4 runs Level 3's loop with two changes: the judge also sees up to 4 passages found by the exact
word search, and the second search uses the model's terms. No database and no paid call: the fakes
stand in for both searches, the word search, the judge and the Level 2 answer.
"""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk import termsearch as ts  # noqa: E402
from procrisk.agent import graph4, router4  # noqa: E402

ALIASES = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
FILINGS = [{"accession": f["accession"], "ticker": f["ticker"], "fiscal_year": int(f["report_date"][:4])}
           for f in json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))]
SENTENCE = "The company describes this topic in its annual report."
TEXTS = {f["accession"]: f"Item 1A. {SENTENCE} Term passage text about drought for this filing. Second passage text." for f in FILINGS}
YES = '{"mentions": true, "chunk_id": "%s", "quote": "%s"}'
NO = '{"mentions": false, "chunk_id": null, "quote": ""}'


def chunk(cid, text):
    acc = cid.split(":")[0]
    return {"chunk_id": cid, "accession": acc, "ticker": "X", "fiscal_year": 0, "item": "1A", "text": text}


class Fakes:
    def __init__(self, reply, first=None, second=None, term_hits=10, fail_terms=False):
        self.reply, self.first, self.second = reply, first or {}, second or {}
        self.term_hits, self.fail_terms = term_hits, fail_terms
        self.prompts, self.keyword_queries, self.term_calls, self.level2_calls, self.judged = [], [], [], 0, {}

    def route(self, question_text):
        def call(system, prompt):
            return {"text": json.dumps(self.reply), "input_tokens": 900, "output_tokens": 30}
        return router4.ai_route4(question_text, ALIASES, FILINGS, call)

    def make_search(self, question_text):
        def search(text, accession):
            return [chunk(f"{accession}:1", f"Item 1A. {SENTENCE}")]
        return search

    def term_search(self, accession, terms):
        self.term_calls.append((accession, tuple(terms)))
        if self.fail_terms:
            raise RuntimeError("database down")
        # The meaning chunk is also the best term hit, so the first pick must skip it.
        ranked = (f"{accession}:1",) + tuple(f"{accession}:t{i}" for i in range(1, self.term_hits))
        return ts.TermSearch(ranked, {t: 3 for t in terms})

    def fetch_chunks(self, ids):
        return [chunk(i, "Term passage text about drought for this filing.") for i in ids]

    def keyword_search(self, query, accession):
        self.keyword_queries.append((query, accession))
        return [chunk(f"{accession}:2", "Second passage text.")]

    def make_call(self, counter):
        def call(prompt):
            acc = re.search(r"\(accession ([^)]+)\)", prompt).group(1)
            counter.take()
            n = self.judged.get(acc, 0)
            self.judged[acc] = n + 1
            self.prompts.append((acc, n, prompt))
            text = (self.first if n == 0 else self.second).get(acc, NO)
            return {"text": text, "input_tokens": 100, "output_tokens": 10, "cost_usd": 0.0001}
        return call

    def level2_answer(self, question_text, counter):
        counter.take()
        self.level2_calls += 1
        reply = {"answer": "164,000", "value": 164000, "companies": [], "quotes": [], "refused": False}
        step = {"kind": "answer", "inputs": {}, "outputs": {"answer": "164,000"}, "input_tokens": 900,
                "output_tokens": 40, "cost_usd": 0.0007, "seconds": 0.0, "ok": True, "error": ""}
        return reply, step

    def deps(self):
        return graph4.Level4Deps(
            aliases=ALIASES, filings=FILINGS, filing_texts=TEXTS, make_search=self.make_search,
            keyword_search=self.keyword_search, make_call=self.make_call, level2_answer=self.level2_answer,
            route_question=self.route, term_search=self.term_search, fetch_chunks=self.fetch_chunks)


def many(terms=("drought", "water shortage")):
    return {"path": "many", "tickers": [], "fiscal_years": [], "relation": None, "terms": list(terms)}


def steps(result, kind):
    return [s for s in result["steps"] if s["kind"] == kind]


def test_the_judge_sees_the_meaning_chunk_and_up_to_4_term_hits():
    fk = Fakes(many())
    graph4.run_graph4("Which companies discuss drought?", fk.deps())
    acc = FILINGS[0]["accession"]
    first = next(p for a, n, p in fk.prompts if a == acc and n == 0)
    shown = re.findall(r"\[chunk_id: ([^ |]+)", first)
    assert shown == [f"{acc}:1", f"{acc}:t1", f"{acc}:t2", f"{acc}:t3", f"{acc}:t4"]   # no repeat of :1


def test_each_filing_logs_its_term_hits_and_the_route_logs_the_terms():
    fk = Fakes(many())
    r = graph4.run_graph4("Which companies discuss drought?", fk.deps())
    route = steps(r, "route")[0]["outputs"]
    assert route["router"] == "ai4" and route["terms"] == ["drought", "water shortage"] and route["relation"] == ""
    terms = steps(r, "terms")
    assert len(terms) == len(r["accessions"])
    assert terms[0]["outputs"]["term_hits"] == {"drought": 3, "water shortage": 3}
    assert len(terms[0]["outputs"]["shown"]) == ts.FIRST


def test_the_second_search_uses_the_next_term_hits_and_the_terms_not_the_question():
    fk = Fakes(many())
    acc = FILINGS[0]["accession"]
    graph4.run_graph4("Which companies discuss drought?", fk.deps())
    second = [p for a, n, p in fk.prompts if a == acc and n == 1]
    assert second, "a 'no' gets a second search while calls are left"
    shown = re.findall(r"\[chunk_id: ([^ |]+)", second[0])
    assert shown == [f"{acc}:t5", f"{acc}:t6", f"{acc}:t7", f"{acc}:t8", f"{acc}:2"]
    assert (f'"drought" or "water shortage"', acc) in fk.keyword_queries
    assert all("discuss" not in q for q, _ in fk.keyword_queries)       # no every-word query


def test_a_yes_from_a_term_hit_is_kept():
    acc = FILINGS[0]["accession"]
    fk = Fakes(many(), first={acc: YES % (f"{acc}:t2", "Term passage text about drought for this filing.")})
    r = graph4.run_graph4("Which companies discuss drought?", fk.deps())
    found = next(f for f in r["filings_searched"] if f["accession"] == acc)
    assert found["verdict"] == "yes" and found["chunk_id"] == f"{acc}:t2"


def test_with_no_terms_there_is_no_term_search_and_no_question_word_query():
    fk = Fakes(many(terms=()))
    r = graph4.run_graph4("Which companies discuss drought?", fk.deps())
    assert fk.term_calls == [] and fk.keyword_queries == []
    assert not steps(r, "judge") or all(n == 0 for _, n, _ in fk.prompts)    # nothing new for a second look


def test_a_failed_term_search_is_logged_and_the_filing_is_still_judged():
    fk = Fakes(many(), fail_terms=True)
    r = graph4.run_graph4("Which companies discuss drought?", fk.deps())
    failed = [s for s in steps(r, "terms") if not s["ok"]]
    assert failed and "database down" in failed[0]["error"]
    assert len([1 for _, n, _ in fk.prompts if n == 0]) == len(r["accessions"])


def test_level2_and_outside_work_as_in_level_3():
    fk = Fakes({"path": "level2", "tickers": ["AAPL"], "fiscal_years": [2025], "relation": None, "terms": []})
    r = graph4.run_graph4("How many employees did Apple have?", fk.deps())
    assert r["path"] == "level2" and fk.level2_calls == 1 and fk.term_calls == []
    fk = Fakes(many())
    r = graph4.run_graph4("Which companies discussed drought in fiscal 2015?", fk.deps())
    assert r["path"] == "outside" and r["reply"]["refused"] and fk.prompts == []


def test_two_years_uses_the_term_hits_too():
    t = "INTC"
    years = sorted(f["fiscal_year"] for f in FILINGS if f["ticker"] == t)
    fk = Fakes({"path": "two_years", "tickers": [t], "fiscal_years": years, "relation": None, "terms": ["14A"]})
    r = graph4.run_graph4(f"Did Intel mention 14A in fiscal {years[0]} and fiscal {years[1]}?", fk.deps())
    assert r["path"] == "two_years" and len(fk.term_calls) == 2


ALL_YEARS = sorted({f["fiscal_year"] for f in FILINGS})
OLD, NEW = ALL_YEARS[-2], ALL_YEARS[-1]


def two_year_reply(years=(), relation="both"):
    return {"path": "many_two_years", "tickers": [], "fiscal_years": list(years), "relation": relation,
            "terms": ["drought"]}


def test_the_new_path_judges_each_filing_and_lists_one_year_companies_apart():
    # Task T5 (research R4): the many-companies two-year path, built in this task.
    fk = Fakes(two_year_reply([OLD, NEW]))
    r = graph4.run_graph4(f"Which companies mention drought in both fiscal {OLD} and fiscal {NEW}?", fk.deps())
    assert r["path"] == "many_two_years" and r["relation"] == "both"
    both = {f["ticker"] for f in FILINGS if f["fiscal_year"] == OLD} & {f["ticker"] for f in FILINGS
                                                                        if f["fiscal_year"] == NEW}
    assert len(judged(fk, 0)) == 2 * len(both)
    assert r["reply"]["not_compared"] and all(n["holds"] for n in r["reply"]["not_compared"])
    assert [s for s in r["steps"] if s["kind"] == "assemble"]


def test_the_new_path_has_a_call_cap_of_50():
    # With no years named, all 20 companies are paired: 40 first looks and 10 second looks.
    fk = Fakes(two_year_reply())
    r = graph4.run_graph4("Which companies mention drought in both of their last two reports?", fk.deps())
    assert len(judged(fk, 0)) == 40 and len(judged(fk, 1)) == 10
    route = [s for s in r["steps"] if s["kind"] == "route"][0]["outputs"]
    assert route["call_cap"] == 50


class CostCap(Exception):
    """Stands in for the question's cost limit (spend.RunCapReached in the API)."""


class CostLimited(Fakes):
    def __init__(self, reply, after, error=CostCap, **kw):
        super().__init__(reply, **kw)
        self.after, self.error, self.calls = after, error, 0

    def make_call(self, counter):
        inner = super().make_call(counter)

        def call(prompt):
            if self.calls >= self.after:
                raise self.error("a call could pass the question cap of USD 0.25")
            self.calls += 1
            return inner(prompt)
        return call


def cost_deps(fk, stop=lambda e: type(e) is CostCap):
    from dataclasses import replace as dc_replace
    return dc_replace(fk.deps(), cost_stop=stop)


def test_the_cost_limit_stops_judging_gracefully():
    # The owner's choice A: the rest of the filings are "not searched (cost limit)", and the
    # question still gets an answer.
    # Level 3's order: a spare call goes to a second look at once, so with 40 filings and a cap of
    # 50 the first 10 filings get both looks (20 calls). 30 calls then cover 10 more first looks.
    fk = CostLimited(two_year_reply(), after=30)
    r = graph4.run_graph4("Which companies mention drought in both of their last two reports?", cost_deps(fk))
    stopped = [f for f in r["filings_searched"] if f["note"] == graph4.COST_NOTE]
    assert len(judged(fk, 0)) == 20 and len(judged(fk, 1)) == 10 and len(stopped) == 20
    assert all(f["verdict"] == "not_searched" for f in stopped)
    assert [s for s in r["steps"] if s["kind"] == "cost_stop"]
    assert r["reply"] is not None


def test_a_cost_stop_on_a_second_look_keeps_the_first_verdict():
    # 19 calls: 9 filings with both looks, then the 10th first look. Its second look hits the limit.
    fk = CostLimited(many(), after=19)
    r = graph4.run_graph4(Q, cost_deps(fk))
    assert len(judged(fk, 1)) == 9
    noted = [f for f in r["filings_searched"] if f["note"] == graph4.COST_NOTE]
    assert [f["verdict"] for f in noted] == ["no"] + ["not_searched"] * 10


def test_other_cap_errors_still_stop_the_question():
    # A month or period limit (a subclass in the API) or a run's limit must stop everything.
    class MonthCap(CostCap):
        pass
    fk = CostLimited(two_year_reply(), after=3, error=MonthCap)
    with pytest.raises(MonthCap):
        graph4.run_graph4("Which companies mention drought in both of their last two reports?", cost_deps(fk))
    fk = CostLimited(two_year_reply(), after=3)
    with pytest.raises(CostCap):                         # no cost_stop set: as in Level 3
        graph4.run_graph4("Which companies mention drought in both of their last two reports?", fk.deps())


# ---- PR #147 review fixes ----

Q = "Which companies discuss drought?"


class Broken(Fakes):
    """Fakes with chosen failures."""
    def __init__(self, reply, fail_fetch_on=0, fail_keyword=False, fail_search=(), fail_call=False,
                 short_fetch=False, **kw):
        super().__init__(reply, **kw)
        self.fail_fetch_on, self.fail_keyword, self.fail_search = fail_fetch_on, fail_keyword, set(fail_search)
        self.fail_call, self.short_fetch, self.fetches = fail_call, short_fetch, 0

    def make_search(self, question_text):
        inner = super().make_search(question_text)

        def search(text, accession):
            if accession in self.fail_search:
                raise RuntimeError("database down")
            return inner(text, accession)
        return search

    def fetch_chunks(self, ids):
        self.fetches += 1
        if self.fetches == self.fail_fetch_on:
            raise RuntimeError("fetch failed")
        got = super().fetch_chunks(ids)
        return got[:-1] if self.short_fetch else got

    def keyword_search(self, query, accession):
        if self.fail_keyword:
            raise RuntimeError("keyword down")
        return super().keyword_search(query, accession)

    def make_call(self, counter):
        inner = super().make_call(counter)

        def call(prompt):
            if self.fail_call:
                raise RuntimeError("ThrottlingException")
            return inner(prompt)
        return call


def judged(fk, n):
    return [a for a, k, _ in fk.prompts if k == n]


def test_the_call_cap_allows_second_searches_only_with_a_spare_call():
    # 20 filings and a cap of 30, as in Level 3: every filing is judged once, at most 10 get a
    # second look, and none is left not searched.
    fk = Fakes(many())
    r = graph4.run_graph4(Q, fk.deps())
    assert len(judged(fk, 0)) == 20 and len(judged(fk, 1)) == 10
    assert all(f["verdict"] != "not_searched" for f in r["filings_searched"])


def test_a_judge_error_stops_the_question_with_its_trace():
    fk = Broken(many(), fail_call=True)
    with pytest.raises(RuntimeError) as e:
        graph4.run_graph4(Q, fk.deps())
    nos = [s["step_no"] for s in e.value.trace]
    assert nos == list(range(1, len(nos) + 1)) and e.value.trace[0]["kind"] == "route"


def test_a_router_error_is_logged_as_ai4():
    fk = Fakes(many())
    deps = fk.deps()
    from dataclasses import replace as dc_replace

    def boom(q):
        raise RuntimeError("router down")
    with pytest.raises(RuntimeError) as e:
        graph4.run_graph4(Q, dc_replace(deps, route_question=boom))
    assert e.value.trace[0]["outputs"]["router"] == "ai4" and not e.value.trace[0]["ok"]


def test_a_failed_keyword_search_keeps_the_term_hits_of_the_second_search():
    # Finding 5: each half of the second search fails on its own.
    fk = Broken(many(), fail_keyword=True)
    r = graph4.run_graph4(Q, fk.deps())
    research = [s for s in r["steps"] if s["kind"] == "research"]
    assert research and all(len(s["outputs"]["term_chunk_ids"]) == 4 for s in research)
    assert all("keyword down" in s["outputs"]["errors"][0] for s in research)
    assert len(judged(fk, 1)) == 10


def test_a_failed_fetch_on_the_first_look_still_leaves_the_hits_for_the_second_search():
    fk = Broken(many(), fail_fetch_on=1)
    r = graph4.run_graph4(Q, fk.deps())
    first_terms = [s for s in r["steps"] if s["kind"] == "terms"][0]
    assert not first_terms["ok"] and "fetch failed" in first_terms["error"]
    acc = r["accessions"][0]
    research = next(s for s in r["steps"] if s["kind"] == "research" and s["inputs"]["accession"] == acc)
    assert research["outputs"]["term_chunk_ids"]


def test_the_log_shows_only_the_chunks_the_judge_saw():
    # Finding 6: fetch can return fewer chunks than picked.
    fk = Broken(many(), short_fetch=True)
    r = graph4.run_graph4(Q, fk.deps())
    t = [s for s in r["steps"] if s["kind"] == "terms"][0]
    assert len(t["outputs"]["shown"]) == ts.FIRST - 1


def test_a_second_search_with_nothing_new_makes_no_judge_call():
    fk = Fakes(many(), term_hits=1)             # only the meaning chunk is a term hit
    fk.keyword_search = lambda q, a: [chunk(f"{a}:1", "same chunk")]
    graph4.run_graph4(Q, fk.deps())
    assert judged(fk, 1) == []


def test_a_failed_meaning_search_leaves_the_filing_not_searched_as_in_level_3():
    # Finding 7: kept as in Level 3, and written into D77.
    acc = FILINGS[0]["accession"]
    fk = Broken(many(), fail_search={acc})
    r = graph4.run_graph4(Q, fk.deps())
    f = next(x for x in r["filings_searched"] if x["accession"] == acc)
    assert f["verdict"] == "not_searched" and (acc, ("drought", "water shortage")) not in fk.term_calls


def test_a_yes_on_the_second_look_replaces_the_no():
    acc = FILINGS[0]["accession"]
    fk = Fakes(many(), second={acc: YES % (f"{acc}:t6", "Term passage text about drought for this filing.")})
    r = graph4.run_graph4(Q, fk.deps())
    f = next(x for x in r["filings_searched"] if x["accession"] == acc)
    assert f["verdict"] == "yes" and f["searches"] == 2


def test_two_years_shows_the_term_hits_to_the_judge():
    t = "INTC"
    years = sorted(f["fiscal_year"] for f in FILINGS if f["ticker"] == t)
    fk = Fakes({"path": "two_years", "tickers": [t], "fiscal_years": years, "relation": None, "terms": ["14A"]})
    graph4.run_graph4(f"Did Intel mention 14A in fiscal {years[0]} and fiscal {years[1]}?", fk.deps())
    firsts = [p for _, n, p in fk.prompts if n == 0]
    assert len(firsts) == 2 and all(":t1" in p for p in firsts)


def test_with_no_terms_every_filing_is_judged_once():
    fk = Fakes(many(terms=()))
    graph4.run_graph4(Q, fk.deps())
    assert len(judged(fk, 0)) == 20 and judged(fk, 1) == []


def test_quotes_in_a_term_are_removed_from_the_full_text_query():
    # Finding 4: a quote inside a term would split the phrase.
    assert graph4.term_query(['"quoted"', 'the "Big" Bill', '""']) == '"quoted" or "the Big Bill"'


def test_the_claims_about_question_words_are_exact():
    # Finding 2: the first search is Level 3's hybrid search, which does use the question's words.
    doc = graph4.__doc__
    assert "first search is Level 3's" in doc and "no pattern for picking words is left in this path" not in doc
    text = (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8")
    d77 = text[text.index("## D77."):]
    assert "There is no query built from the question's words" not in d77
    assert "full-text query of the question's words" in d77
    assert "can fill" in d77                                   # finding 8: the risk in the full-text half
    assert "not_searched" in d77                                # finding 7
    d76 = text[text.index("## D76."):text.index("## D77.")]
    assert "The model chooses the terms (FR-002)" in d76         # finding 1: the sentence is back
    assert "\n The model chooses" not in text


# ---- PR #148 review fixes ----

LAST_TWO = "Which companies mention drought in both of their last two reports?"


def test_a_second_search_stopped_by_the_call_cap_is_logged():
    # Finding 1 (research R4): 40 filings, a cap of 50, so 30 filings lose their second search.
    fk = Fakes(two_year_reply())
    r = graph4.run_graph4(LAST_TWO, fk.deps())
    skipped = [f for f in r["filings_searched"] if graph4.CAP_SKIP_NOTE in f["note"]]
    assert len(skipped) == 30
    assert len([s for s in r["steps"] if s["kind"] == "research_skipped"]) == 30


def test_the_answer_says_the_cost_limit_stopped_the_search():
    # Finding 4: the reason is in the answer, with the number of filings not searched.
    fk = CostLimited(two_year_reply(), after=30)
    r = graph4.run_graph4(LAST_TWO, cost_deps(fk))
    reply = r["reply"]
    assert not reply["refused"] and "The question's cost limit was reached, so 20 filings were not searched." in reply["answer"]
    stopped = {f["ticker"] for f in r["filings_searched"] if graph4.COST_NOTE in f["note"]}
    assert stopped and stopped <= set(reply["not_decided"])


def test_a_cost_stop_on_the_first_call_gives_a_refusal_that_says_why():
    fk = CostLimited(two_year_reply(), after=0)
    r = graph4.run_graph4(LAST_TWO, cost_deps(fk))
    assert r["reply"]["refused"] and "The question's cost limit was reached, so 40 filings were not searched." in r["reply"]["answer"]


def test_a_cost_stop_on_the_two_years_path_refuses_and_says_why():
    t = "INTC"
    years = sorted(f["fiscal_year"] for f in FILINGS if f["ticker"] == t)
    fk = CostLimited({"path": "two_years", "tickers": [t], "fiscal_years": years, "relation": None,
                      "terms": ["14A"]}, after=1)
    r = graph4.run_graph4(f"Did Intel mention 14A in fiscal {years[0]} and fiscal {years[1]}?", cost_deps(fk))
    assert r["reply"]["refused"] and "cost limit was reached" in r["reply"]["answer"]


def test_a_cost_stop_on_a_second_look_keeps_the_earlier_note():
    acc = FILINGS[0]["accession"]
    fk = CostLimited(many(), after=1, first={acc: "not json"})
    r = graph4.run_graph4(Q, cost_deps(fk))
    f = next(x for x in r["filings_searched"] if x["accession"] == acc)
    assert f["verdict"] == "unclear" and "reply not in the asked form" in f["note"] and graph4.COST_NOTE in f["note"]


def test_the_new_path_counter_has_a_cap_of_50():
    assert graph4.Level4Counter("many_two_years").cap == 50 and graph4.Level4Counter("many").cap == 30


def test_d78_states_its_assumptions_and_tags():
    text = (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8")
    d78 = text[text.index("## D78."):]
    for needle in ("0.34", "k=8", "router call", "[tested: data/processed/chunks.jsonl]", "TimeLimitReached",
                   "[read: spend.py", "For later tasks"):
        assert needle in d78, needle
    assert "0.33" not in d78


# M6 task T7, the owner's choice B (D81): a refusal on the Level 2 path becomes a checked "no" when
# the question names one filing and none of the router's words appear anywhere in that filing's text.

APPLE_2025 = next(f["accession"] for f in FILINGS if f["ticker"] == "AAPL" and f["fiscal_year"] == 2025)
REFUSED = {"answer": "The excerpts do not mention lithium.", "value": None, "companies": [], "quotes": [],
           "refused": True, "format_error": False}


class Level2Refuses(Fakes):
    def __init__(self, reply, answer=REFUSED):
        super().__init__(reply)
        self.answer = answer

    def level2_answer(self, question_text, counter):
        counter.take()
        self.level2_calls += 1
        step = {"kind": "answer", "inputs": {}, "outputs": {"answer": self.answer["answer"]}, "input_tokens": 900,
                "output_tokens": 40, "cost_usd": 0.0007, "seconds": 0.0, "ok": True, "error": ""}
        return dict(self.answer), step


def level2(terms=("lithium",), tickers=("AAPL",), years=(2025,)):
    return {"path": "level2", "tickers": list(tickers), "fiscal_years": list(years), "relation": None,
            "terms": list(terms)}


LITHIUM = "Does Apple's annual report for fiscal 2025 say anything about lithium?"


def test_a_refusal_becomes_a_checked_no_when_no_word_appears_in_the_filing():
    fk = Level2Refuses(level2(terms=("lithium", "battery metals")))
    r = graph4.run_graph4(LITHIUM, fk.deps())
    reply = r["reply"]
    assert reply["refused"] is False and reply["format_error"] is False and reply["checked_no"] is True
    assert reply["quotes"] == [] and reply["companies"] == [] and reply["value"] is None
    # A neutral first sentence, true for any question kind (PR #151 review, findings 3 and 9)
    assert reply["answer"].startswith("None of these words appear anywhere in the text this tool holds of "
                                      "AAPL's fiscal 2025 10-K: ")
    assert "No mention found" not in reply["answer"]
    for part in ('"lithium"', '"battery metals"', "plural", "in other words"):
        assert part in reply["answer"], part
    step = steps(r, "checked_no")[0]
    assert step["inputs"] == {"accession": APPLE_2025, "terms": ["lithium", "battery metals"]}
    assert step["outputs"] == {"matches": {"lithium": 0, "battery metals": 0}, "used": True}
    assert step["cost_usd"] == 0.0 and fk.level2_calls == 1 and fk.prompts == []    # no further model call


def test_a_word_that_appears_keeps_the_refusal():
    fk = Level2Refuses(level2(terms=("lithium", "drought")))     # "drought" is in every test filing
    r = graph4.run_graph4(LITHIUM, fk.deps())
    assert r["reply"] == REFUSED
    assert steps(r, "checked_no")[0]["outputs"] == {"matches": {"lithium": 0, "drought": 1}, "used": False}


def test_an_answer_the_model_gave_is_never_replaced():
    for answer in ({**REFUSED, "refused": False, "answer": "Yes."}, {**REFUSED, "format_error": True}):
        fk = Level2Refuses(level2(), answer=answer)
        r = graph4.run_graph4(LITHIUM, fk.deps())
        assert r["reply"] == answer and steps(r, "checked_no") == []


def test_the_check_needs_exactly_one_named_filing():
    # Apple's filings here are fiscal 2025 and 2026. A year it does not hold is dropped by the router.
    for tickers, years in ((("AAPL",), ()), (("AAPL", "MSFT"), (2025,)), ((), (2025,)), (("AAPL",), (2025, 2026))):
        fk = Level2Refuses(level2(tickers=tickers, years=years))
        r = graph4.run_graph4(LITHIUM, fk.deps())
        assert r["reply"] == REFUSED and steps(r, "checked_no") == [], (tickers, years)


def test_the_check_needs_usable_words_and_a_used_router_reply():
    for terms in ((), (".", "  ")):
        fk = Level2Refuses(level2(terms=terms))
        r = graph4.run_graph4(LITHIUM, fk.deps())
        assert r["reply"] == REFUSED and steps(r, "checked_no") == []
    # A relation the router does not know: its reply is not used, and the fallback route still holds
    # one company and one year. The words came from a reply that was not used, so no check.
    fk = Level2Refuses({**level2(), "path": "many_two_years", "relation": "sometimes"})
    r = graph4.run_graph4(LITHIUM, fk.deps())
    assert r["fallback"] == "unknown relation" and r["tickers"] == ["AAPL"] and r["fiscal_years"] == [2025]
    assert r["reply"] == REFUSED and steps(r, "checked_no") == []


def test_the_checked_no_is_logged_after_the_answer_and_costs_nothing():
    fk = Level2Refuses(level2())
    r = graph4.run_graph4(LITHIUM, fk.deps())
    assert [s["kind"] for s in r["steps"]] == ["route", "answer", "checked_no"]
    assert r["cost_usd"] == 0.0007       # the Level 2 answer only (the fake router call is priced at 0)


def test_d81_states_the_limit_of_the_checked_no():
    text = (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8")
    d81 = text[text.index("## D81."):]
    for needle in ("N-L-05", "choice B", "in other words", "[tested", "frozen", "never replaces",
                   "plural", "text this tool holds", "extract_filters", "PR #151 review"):
        assert needle in d81, needle
    assert "No mention found." not in d81


# PR #151 review fixes

def deps_with(fk, **texts):
    """The fakes' deps, with some filing texts replaced."""
    from dataclasses import replace
    d = fk.deps()
    return replace(d, filing_texts={**d.filing_texts, **texts})


def test_a_plural_or_a_curly_apostrophe_in_the_filing_keeps_the_refusal():
    # Finding 1: "tariff" must not give a "no" when the filing says "tariffs".
    for term, text in (("tariff", "Tariffs rose."), ("Moody's", "Rated by Moody’s."),
                       ("expense", "Our expense2 note."), ("subsidiary", "Our subsidiaries.")):
        fk = Level2Refuses(level2(terms=(term,)))
        r = graph4.run_graph4(LITHIUM, deps_with(fk, **{APPLE_2025: text}))
        assert r["reply"] == REFUSED, term
        assert steps(r, "checked_no")[0]["outputs"]["used"] is False


def test_the_company_and_year_must_come_from_the_question_too():
    # Finding 2: the router's reply alone never picks the filing.
    cases = [
        ("Does Apple's fiscal 2026 10-K mention lithium?", ["AAPL"], [2025]),       # another year
        ("Does Apple ever mention lithium?", ["AAPL"], [2025]),                     # no year named
        ("Did Apple mention lithium in fiscal 2023 or fiscal 2025?", ["AAPL"], [2023, 2025]),
        ("Does the company mention lithium in fiscal 2025?", ["AAPL"], [2025]),     # no company named
    ]
    for question, tickers, years in cases:
        fk = Level2Refuses(level2(tickers=tickers, years=years))
        r = graph4.run_graph4(question, fk.deps())
        assert r["reply"] == REFUSED and steps(r, "checked_no") == [], question


def test_a_company_or_year_the_router_named_but_code_dropped_stops_the_check():
    # Finding 2: ZZZZ is not a listed company, so code drops it and the route holds Apple only.
    fk = Level2Refuses(level2(tickers=("ZZZZ", "AAPL")))
    r = graph4.run_graph4(LITHIUM, fk.deps())
    assert r["tickers"] == ["AAPL"] and r["reply"] == REFUSED and steps(r, "checked_no") == []


def test_a_refusal_written_by_code_is_never_replaced():
    # Finding 5: the Level 2 step kind "refuse" means no model call (wiring.make_level2_answer).
    class CodeRefuses(Level2Refuses):
        def level2_answer(self, question_text, counter):
            reply, step = super().level2_answer(question_text, counter)
            return reply, {**step, "kind": "refuse"}
    fk = CodeRefuses(level2())
    r = graph4.run_graph4(LITHIUM, fk.deps())
    assert r["reply"] == REFUSED and steps(r, "checked_no") == []


def test_checked_no_used_reads_the_steps():
    fk = Level2Refuses(level2())
    assert graph4.checked_no_used(graph4.run_graph4(LITHIUM, fk.deps())["steps"]) is True
    fk = Level2Refuses(level2(terms=("drought",)))
    assert graph4.checked_no_used(graph4.run_graph4(LITHIUM, fk.deps())["steps"]) is False
    assert graph4.checked_no_used([]) is False


def test_evaluation_points_to_d81_for_n_l_05():
    # Finding 8: the M5 miss table's half-true wording gets a pointer to D81.
    text = (ROOT / "docs/EVALUATION.md").read_text(encoding="utf-8")
    row = next(l for l in text.splitlines() if l.startswith("| `N-L-05` |"))
    assert "D81" in row and "set the refusal flag itself" in row


def test_the_docstrings_say_the_filing_must_be_named_by_the_question_and_the_router():
    # Finding 10
    import inspect
    doc = inspect.getdoc(graph4.checked_no)
    assert "question text" in doc and "router" in doc
    assert "the question names one filing" not in (inspect.getdoc(graph4) or "")
