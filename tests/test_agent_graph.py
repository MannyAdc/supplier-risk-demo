"""Level 3 graph, end to end on fakes (M2, task T009; specs/001 research R1 and R6).

No database and no paid call. The fakes stand in for search, keyword search, the judge
model and the Level 2 answer.
"""
import json
import re
import sys
from dataclasses import fields
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk.agent import budget, graph, nodes, run_level3  # noqa: E402
from procrisk.agent.budget import CapReached  # noqa: E402

ALIASES = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
LISTED = json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))
FILINGS = [{"accession": f["accession"], "ticker": f["ticker"], "fiscal_year": int(f["report_date"][:4])}
           for f in LISTED]
SENTENCE = "The company describes this topic in several places in its annual report."
TEXTS = {f["accession"]: f"Item 1A. {SENTENCE} Second passage about the same topic for this filing." for f in FILINGS}

TWO = ("Which of Intel's 10-Ks for fiscal year 2024 and fiscal year 2025 mention Intel 14A in their Risk Factors "
       '(Item 1A)? Answer with exactly one of: "both", "only fiscal 2025", "only fiscal 2024", "neither".')
MANY = "Which of the companies in this corpus mention Ukraine in their most recent 10-K?"
LEVEL2 = "How many employees did Apple report in its 10-K for fiscal year 2026?"
YES = '{"mentions": true, "chunk_id": "%s", "quote": "%s"}'
NO = '{"mentions": false, "chunk_id": null, "quote": ""}'


class Fakes:
    """Configurable fakes. `first` and `second` map an accession to the judge reply for that pass."""

    def __init__(self, first=None, second=None, fail_search=(), fail_call_on=None, fail_keyword=False):
        self.first, self.second = first or {}, second or {}
        self.fail_search, self.fail_call_on, self.fail_keyword = set(fail_search), fail_call_on, fail_keyword
        self.searches, self.keyword_searches, self.prompts, self.level2_calls = [], [], [], 0
        self.judged = {}

    def make_search(self, question_text):
        def search(text, accession):
            self.searches.append((text, accession))
            if accession in self.fail_search:
                raise RuntimeError("database down")
            return [{"chunk_id": f"{accession}:1", "accession": accession, "ticker": "X", "fiscal_year": 0,
                     "item": "1A", "text": f"Item 1A. {SENTENCE}"}]
        return search

    def keyword_search(self, query, accession):
        self.keyword_searches.append((query, accession))
        if self.fail_keyword:
            raise RuntimeError("database down")
        return [{"chunk_id": f"{accession}:2", "accession": accession, "ticker": "X", "fiscal_year": 0,
                 "item": "1A", "text": "Second passage about the same topic for this filing."}]

    def make_call(self, counter):
        def call(prompt):
            acc = re.search(r"\(accession ([^)]+)\)", prompt).group(1)
            if acc == self.fail_call_on:
                raise RuntimeError("ThrottlingException")
            counter.take()
            n = self.judged.get(acc, 0)
            self.judged[acc] = n + 1
            self.prompts.append(prompt)
            text = (self.first if n == 0 else self.second).get(acc, NO)
            return {"text": text, "input_tokens": 100, "output_tokens": 10, "cost_usd": 0.0001}
        return call

    def level2_answer(self, question_text, counter):
        counter.take()
        self.level2_calls += 1
        reply = {"answer": "164,000", "value": 164000, "companies": [], "quotes": [], "refused": False}
        step = {"kind": "answer", "inputs": {}, "outputs": {"answer": reply["answer"]}, "input_tokens": 900,
                "output_tokens": 40, "cost_usd": 0.0007, "seconds": 0.0, "ok": True, "error": ""}
        return reply, step

    def deps(self):
        return graph.Level3Deps(aliases=ALIASES, filings=FILINGS, filing_texts=TEXTS, make_search=self.make_search,
                                keyword_search=self.keyword_search, make_call=self.make_call,
                                level2_answer=self.level2_answer)


def accs(ticker, years=None):
    return [f["accession"] for f in sorted(FILINGS, key=lambda f: f["fiscal_year"])
            if f["ticker"] == ticker and (years is None or f["fiscal_year"] in years)]


def yes(acc):
    return YES % (f"{acc}:1", SENTENCE)


def yes_second(acc):
    return YES % (f"{acc}:2", "Second passage about the same topic for this filing.")


def kinds(result):
    return [s["kind"] for s in result["steps"]]


# --- Level 2 path ---------------------------------------------------------------------

def test_level2_path_makes_one_answer_call_and_no_search():
    fk = Fakes()
    r = run_level3(LEVEL2, deps=fk.deps())
    assert r["path"] == "level2" and fk.level2_calls == 1 and fk.searches == []
    assert kinds(r) == ["route", "answer"] and r["reply"]["value"] == 164000
    assert r["filings_searched"] == [] and r["step_count"] == 2 and r["cost_usd"] == pytest.approx(0.0007)
    assert [s["step_no"] for s in r["steps"]] == [1, 2]


# --- two-year path --------------------------------------------------------------------

def test_two_year_path_judges_each_filing_in_order():
    old, new = accs("INTC", [2024, 2025])
    fk = Fakes(first={old: yes(old), new: yes(new)})
    r = run_level3(TWO, deps=fk.deps())
    assert r["path"] == "two_years"
    assert kinds(r) == ["route", "search", "judge", "search", "judge", "assemble"]
    assert [s[1] for s in fk.searches] == [old, new]
    assert [f["verdict"] for f in r["filings_searched"]] == ["yes", "yes"]
    assert r["cost_usd"] == pytest.approx(0.0002)
    assert r["reply"]["answer"] == "both" and r["reply"]["refused"] is False
    assert [q["chunk_id"] for q in r["quotes"]] == [f"{old}:1", f"{new}:1"]
    assert r["steps"][-1]["outputs"]["answer"] == "both" and r["steps"][-1]["input_tokens"] == 0


def test_a_no_triggers_one_research_and_a_second_judgement():
    old, new = accs("INTC", [2024, 2025])
    fk = Fakes(first={new: yes(new)}, second={old: yes_second(old)})
    r = run_level3(TWO, deps=fk.deps())
    assert kinds(r) == ["route", "search", "judge", "research", "judge", "search", "judge", "assemble"]
    assert [f["verdict"] for f in r["filings_searched"]] == ["yes", "yes"]
    assert [f["searches"] for f in r["filings_searched"]] == [2, 1]
    assert fk.keyword_searches[0][0] == '"Intel 14A"'


def test_a_failed_search_is_not_searched_and_costs_no_call():
    old, new = accs("INTC", [2024, 2025])
    fk = Fakes(first={new: yes(new)}, fail_search=[old])
    r = run_level3(TWO, deps=fk.deps())
    assert [f["verdict"] for f in r["filings_searched"]] == ["not_searched", "yes"]
    assert old not in fk.judged and fk.keyword_searches == []
    assert kinds(r) == ["route", "search", "search", "judge", "assemble"]
    assert r["reply"]["refused"] is True and "Not searched: INTC fiscal 2024" in r["reply"]["answer"]
    assert not r["steps"][1]["ok"]


# --- many-companies path and caps -----------------------------------------------------

def test_many_path_judges_all_20_filings_and_researches_with_spare_calls_only():
    fk = Fakes()   # every judgement says no
    r = run_level3(MANY, deps=fk.deps())
    assert r["path"] == "many" and len(r["filings_searched"]) == 20
    assert all(f["verdict"] == "no" for f in r["filings_searched"])   # none left not searched
    assert sum(fk.judged.values()) == 30                               # the call cap for this path
    assert [f["searches"] for f in r["filings_searched"]] == [2] * 10 + [1] * 10
    assert kinds(r)[-1] == "assemble"
    assert r["reply"]["companies"] == [] and r["reply"]["refused"] is False and r["quotes"] == []


def test_many_path_lists_the_companies_with_a_passing_quote():
    newest = {}
    for f in sorted(FILINGS, key=lambda f: f["fiscal_year"]):
        newest[f["ticker"]] = f["accession"]
    picked = [newest["AAPL"], newest["F"]]
    fk = Fakes(first={a: yes(a) for a in picked})
    r = run_level3(MANY, deps=fk.deps())
    assert r["reply"]["companies"] == ["AAPL", "F"]
    assert sorted(q["chunk_id"] for q in r["quotes"]) == sorted(f"{a}:1" for a in picked)


def test_reaching_the_question_cap_leaves_the_rest_not_searched(monkeypatch):
    monkeypatch.setitem(budget.CALL_CAPS, "many", 5)
    fk = Fakes()
    r = run_level3(MANY, deps=fk.deps())
    verdicts = [f["verdict"] for f in r["filings_searched"]]
    assert verdicts == ["no"] * 5 + ["not_searched"] * 15
    assert sum(fk.judged.values()) == 5 and len(fk.searches) == 5
    assert all(f["note"] == "call cap reached" for f in r["filings_searched"][5:])
    assert r["reply"]["refused"] is False and "Not searched:" in r["reply"]["answer"]


# --- errors ---------------------------------------------------------------------------

def test_a_model_error_stops_the_question_once_with_the_trace_attached():
    old, new = accs("INTC", [2024, 2025])
    fk = Fakes(first={old: yes(old)}, fail_call_on=new)
    with pytest.raises(RuntimeError) as e:
        run_level3(TWO, deps=fk.deps())
    trace = e.value.trace
    assert [s["kind"] for s in trace] == ["route", "search", "judge", "search", "judge"]
    assert not trace[-1]["ok"] and "ThrottlingException" in trace[-1]["error"]
    assert [s[1] for s in fk.searches] == [old, new]   # no retry: the failing filing was searched once


def test_the_run_cap_is_raised_not_turned_into_not_searched():
    fk = Fakes()

    def make_call(counter):
        def call(prompt):
            raise CapReached("a call could pass the run cap of USD 3.00")
        return call

    deps = graph.Level3Deps(aliases=ALIASES, filings=FILINGS, filing_texts=TEXTS, make_search=fk.make_search,
                            keyword_search=fk.keyword_search, make_call=make_call, level2_answer=fk.level2_answer)
    with pytest.raises(CapReached) as e:
        run_level3(TWO, deps=deps)
    trace = e.value.trace
    assert [s["kind"] for s in trace] == ["route", "search", "judge"]
    assert [s["step_no"] for s in trace] == [1, 2, 3]
    assert not trace[-1]["ok"] and "run cap" in trace[-1]["error"]


def test_a_level2_model_error_is_logged_and_raised():
    fk = Fakes()

    def level2_answer(question_text, counter):
        e = RuntimeError("ThrottlingException")
        e.step = {"kind": "answer", "inputs": {}, "outputs": {}, "input_tokens": 0, "output_tokens": 0,
                  "cost_usd": 0.0, "seconds": 0.0, "ok": False, "error": "RuntimeError: ThrottlingException"}
        raise e

    deps = graph.Level3Deps(aliases=ALIASES, filings=FILINGS, filing_texts=TEXTS, make_search=fk.make_search,
                            keyword_search=fk.keyword_search, make_call=fk.make_call, level2_answer=level2_answer)
    with pytest.raises(RuntimeError) as e:
        run_level3(LEVEL2, deps=deps)
    trace = e.value.trace
    assert [s["kind"] for s in trace] == ["route", "answer"] and [s["step_no"] for s in trace] == [1, 2]
    assert not trace[-1]["ok"]


def test_a_failed_research_keeps_the_verdict_with_a_note():
    old, new = accs("INTC", [2024, 2025])
    fk = Fakes(first={new: yes(new)}, fail_keyword=True)
    r = run_level3(TWO, deps=fk.deps())
    first = r["filings_searched"][0]
    assert first["verdict"] == "no" and first["note"] == "re-search failed" and first["searches"] == 2
    assert kinds(r) == ["route", "search", "judge", "research", "search", "judge", "assemble"]
    assert r["reply"]["answer"] == "only fiscal 2025"


def test_many_wording_with_two_years_makes_no_judge_call():
    fk = Fakes()
    q = "Which companies, among Apple and Ford, mention tariffs in their 10-Ks for fiscal year 2024 and fiscal year 2025?"
    r = run_level3(q, deps=fk.deps())
    assert r["path"] == "level2" and fk.judged == {} and fk.level2_calls == 1


def test_a_year_outside_the_corpus_is_refused_with_no_call():
    fk = Fakes()
    q = "Which of Intel's 10-Ks for fiscal year 2019 and fiscal year 2025 mention Intel 14A?"
    r = run_level3(q, deps=fk.deps())
    assert r["path"] == "outside" and kinds(r) == ["route", "refuse"]
    assert fk.searches == [] and fk.judged == {} and fk.level2_calls == 0
    assert r["reply"]["refused"] is True and r["cost_usd"] == 0
    assert "outside the 40 filings" in r["reply"]["answer"]
    assert "INTC: fiscal 2024, fiscal 2025" in r["reply"]["answer"]


def test_an_unknown_path_raises(monkeypatch):
    from procrisk.agent import router
    accs = (FILINGS[0]["accession"],)
    monkeypatch.setattr(router, "route", lambda *a: router.Route("other", "test", 1, (), (), accs))
    monkeypatch.setitem(budget.CALL_CAPS, "other", 1)
    with pytest.raises(ValueError):
        run_level3(MANY, deps=Fakes().deps())


# --- FR-011 and the trace -------------------------------------------------------------

@pytest.mark.parametrize("question", [TWO, MANY])
def test_searches_get_only_the_question_text_and_code_built_queries(question):
    fk = Fakes()
    r = run_level3(question, deps=fk.deps())
    assert fk.searches and all(text == question for text, _ in fk.searches)
    allowed = set(nodes.research_queries(question, ALIASES))
    assert fk.keyword_searches and all(q in allowed for q, _ in fk.keyword_searches)
    assert [s["step_no"] for s in r["steps"]] == list(range(1, len(r["steps"]) + 1))


def test_error_trace_step_numbers_run_in_order():
    old, new = accs("INTC", [2024, 2025])
    fk = Fakes(first={old: yes(old)}, fail_call_on=new)
    with pytest.raises(RuntimeError) as e:
        run_level3(TWO, deps=fk.deps())
    assert [s["step_no"] for s in e.value.trace] == [1, 2, 3, 4, 5]


def test_route_step_logs_its_inputs():
    r = run_level3(TWO, deps=Fakes().deps())
    assert r["steps"][0]["inputs"] == {"question_text": TWO, "filings_known": 40}


# --- shape ----------------------------------------------------------------------------

def test_recursion_limit_covers_three_steps_per_filing():
    assert graph.recursion_limit(2) == 16 and graph.recursion_limit(20) == 70


def test_run_level3_needs_its_dependencies():
    with pytest.raises(ValueError):
        run_level3(TWO)


def test_deps_hold_no_question_metadata():
    names = {f.name for f in fields(graph.Level3Deps)}
    # route_question (M5): the AI router, a function of the question text only (research R5, spec FR-004).
    assert names == {"aliases", "filings", "filing_texts", "make_search", "keyword_search", "make_call",
                     "level2_answer", "route_question"}
