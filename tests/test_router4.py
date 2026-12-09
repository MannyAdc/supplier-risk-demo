"""M6 task T2: the Level 4 router (specs/005-level3-search research R1, R4, data-model.md, D74).

One call picks the path, the companies, the years, the relation of the new many-companies two-year
path, and up to 4 search terms. It changes no Level 3 file: the router lives in its own module
and reuses router.build_route for the old paths. Every model reply here is fake. No test calls Bedrock.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk.agent import router4  # noqa: E402
from procrisk.agent.budget import CALL_CAPS, CapReached  # noqa: E402

ALIASES = json.loads((ROOT / "config/companies.json").read_text(encoding="utf-8"))["aliases"]
FILINGS = [{"accession": f["accession"], "ticker": f["ticker"], "fiscal_year": int(f["report_date"][:4])}
           for f in json.loads((ROOT / "data/filing_list.json").read_text(encoding="utf-8"))]


def years_of(ticker):
    return sorted(f["fiscal_year"] for f in FILINGS if f["ticker"] == ticker)


def acc(ticker, year):
    return next(f["accession"] for f in FILINGS if f["ticker"] == ticker and f["fiscal_year"] == year)


# A pair of years that some companies hold both of and some hold only one of (spec edge cases).
ALL_YEARS = sorted({f["fiscal_year"] for f in FILINGS})
OLD, NEW = ALL_YEARS[-2], ALL_YEARS[-1]
BOTH = sorted(t for t in ALIASES if OLD in years_of(t) and NEW in years_of(t))
ONE = sorted(t for t in ALIASES if (OLD in years_of(t)) != (NEW in years_of(t)))


class Fake:
    """A fake model call that returns one fixed reply and counts the calls."""
    def __init__(self, text=None, error=None):
        self.text, self.error, self.calls = text, error, []

    def __call__(self, system, prompt):
        self.calls.append((system, prompt))
        if self.error:
            raise self.error
        return {"text": self.text, "input_tokens": 950, "output_tokens": 40}


def reply(path, tickers=(), years=(), relation=None, terms=()):
    obj = {"path": path, "tickers": list(tickers), "fiscal_years": list(years), "relation": relation,
           "terms": list(terms)}
    return Fake(json.dumps(obj))


def route(question, fake, on_error="fallback"):
    return router4.ai_route4(question, ALIASES, FILINGS, fake, on_error=on_error)


# --- the old paths work as in Level 3, plus terms ---------------------------------------------

def test_many_keeps_level_3s_route_and_adds_the_terms():
    d = route("Which companies discuss drought?", reply("many", terms=["drought", "water scarcity"]))
    assert d.route.path == "many" and d.fallback == ""
    assert d.terms == ("drought", "water scarcity")
    assert len(d.route.accessions) == len(ALIASES)        # the newest filing of each company


def test_two_years_with_one_company_and_two_years():
    t = BOTH[0]
    d = route(f"Did {t} mention drought in fiscal {OLD} and {NEW}?", reply("two_years", [t], [OLD, NEW], terms=["drought"]))
    assert d.route.path == "two_years" and set(d.route.accessions) == {acc(t, OLD), acc(t, NEW)}


def test_level2_is_used_and_its_terms_are_kept_for_the_log():
    d = route("How much cash did a company hold?", reply("level2", terms=["cash"]))
    assert d.route.path == "level2" and d.fallback == "" and d.route.call_cap == CALL_CAPS["level2"]
    assert d.terms == ("cash",)


# --- the new path ------------------------------------------------------------------------------

def test_many_two_years_with_named_years_pairs_the_filings_and_lists_one_year_companies_apart():
    d = route(f"Which companies mention drought in both fiscal {OLD} and fiscal {NEW}?",
              reply("many_two_years", [], [OLD, NEW], "both", ["drought"]))
    assert d.route.path == "many_two_years" and d.fallback == "" and d.relation == "both"
    assert [p[0] for p in d.pairs] == BOTH
    assert all(p == (t, acc(t, OLD), acc(t, NEW)) for p, t in zip(d.pairs, BOTH))
    assert [n[0] for n in d.not_compared] == ONE
    assert all(n[1] == tuple(y for y in (OLD, NEW) if y in years_of(n[0])) for n in d.not_compared)
    assert set(d.route.accessions) == {a for _, o, n in d.pairs for a in (o, n)}
    assert d.route.call_cap == router4.CALL_CAP_MANY_TWO_YEARS


def test_many_two_years_with_no_years_uses_each_companys_two_filings():
    d = route("Which companies mention drought in both of their last two reports?",
              reply("many_two_years", [], [], "both", ["drought"]))
    assert d.route.path == "many_two_years"
    two = sorted(t for t in ALIASES if len(years_of(t)) == 2)
    assert [p[0] for p in d.pairs] == two
    assert all(p[1] == acc(p[0], years_of(p[0])[0]) and p[2] == acc(p[0], years_of(p[0])[1]) for p in d.pairs)


def test_many_two_years_keeps_a_named_group():
    group = BOTH[:3]
    d = route("Which of these mention drought in both years?", reply("many_two_years", group, [OLD, NEW], "either"))
    assert [p[0] for p in d.pairs] == group and d.not_compared == ()


@pytest.mark.parametrize("relation", ["both", "older_only", "newer_only", "either"])
def test_each_relation_is_accepted(relation):
    d = route("q?", reply("many_two_years", [], [OLD, NEW], relation))
    assert d.route.path == "many_two_years" and d.relation == relation


@pytest.mark.parametrize("bad, why", [
    (dict(relation="neither"), "unknown relation"),
    (dict(relation=None), "unknown relation"),
    (dict(tickers=["AAPL"]), "many-companies two-year route did not fit"),     # exactly one company
    (dict(years=[OLD]), "many-companies two-year route did not fit"),          # one year named
])
def test_a_new_path_reply_that_does_not_fit_takes_the_level2_path(bad, why):
    args = dict(tickers=[], years=[OLD, NEW], relation="both")
    args.update(bad)
    d = route("q?", reply("many_two_years", args["tickers"], args["years"], args["relation"]))
    assert d.route.path == "level2" and d.fallback == why


def test_a_year_named_in_the_text_and_not_held_gives_the_refusal_on_the_new_path():
    # extract_filters reads only years from 2000 on, so the year not held must be one of those.
    gone = ALL_YEARS[0] - 5
    d = route(f"Which companies mention drought in both fiscal {gone} and fiscal {NEW}?",
              reply("many_two_years", [], [NEW], "both"))
    assert d.route.path == "outside" and d.fallback == ""


# --- the terms ---------------------------------------------------------------------------------

def test_terms_are_cleaned_by_shape_only():
    long_phrase = "one two three four five"
    d = route("q?", reply("many", terms=["  Drought ", "drought", "", "x" * 41, long_phrase,
                                         "water", "heat", "flood", "storm"]))
    # Trimmed, repeats dropped without regard to case, empty and too long dropped, first 4 kept.
    assert d.terms == ("Drought", "water", "heat", "flood")


def test_no_terms_is_allowed():
    d = route("q?", Fake(json.dumps({"path": "many", "tickers": [], "fiscal_years": []})))
    assert d.route.path == "many" and d.terms == () and d.relation == ""


@pytest.mark.parametrize("terms", ["drought", [1, 2], [["x"]]])
def test_terms_of_the_wrong_shape_make_the_reply_not_valid(terms):
    d = route("q?", Fake(json.dumps({"path": "many", "tickers": [], "fiscal_years": [], "terms": terms})))
    assert d.route.path == "level2" and d.fallback == "reply was not valid"


# --- failing safe ------------------------------------------------------------------------------

def test_an_unknown_path_and_a_reply_that_is_not_valid_take_the_level2_path():
    assert route("q?", reply("everything")).fallback == "unknown path"
    assert route("q?", Fake("not json")).fallback == "reply was not valid"


def test_a_call_error_falls_back_for_a_visitor_and_raises_in_a_run():
    assert route("q?", Fake(error=RuntimeError("boom"))).fallback == "router call failed"
    with pytest.raises(RuntimeError):
        route("q?", Fake(error=RuntimeError("boom")), on_error="raise")


def test_a_spending_cap_is_always_raised():
    with pytest.raises(CapReached):
        route("q?", Fake(error=CapReached("cap")))


def test_there_is_one_call_per_question_and_the_tokens_are_kept():
    fake = reply("many")
    d = route("q?", fake)
    assert len(fake.calls) == 1 and (d.input_tokens, d.output_tokens) == (950, 40)


# --- the prompt --------------------------------------------------------------------------------

def test_the_fixed_prompt_names_no_real_company():
    fixed = router4.SYSTEM + " ".join(q for q, _ in router4.EXAMPLES)
    for t, names in ALIASES.items():
        for name in names:
            assert name.lower() not in fixed.lower(), name


def test_the_prompt_examples_follow_the_contract():
    assert {r["path"] for _, r in router4.EXAMPLES} == set(router4.PATHS)
    for _, r in router4.EXAMPLES:
        assert router4.parse(json.dumps(r)) is not None, r


# ---- PR #145 review fixes ----
# Finding 8: the freeze check of every frozen file is tests/test_level3_freeze.py and
# tests/test_m5_freeze.py, so no partial copy of it is kept here.

from procrisk.agent import ai_router  # noqa: E402


def test_the_year_pair_has_companies_of_both_kinds():
    assert BOTH and ONE        # otherwise the not-compared checks above would pass on nothing


def level3_reply(path, tickers=(), years=()):
    return json.dumps({"path": path, "tickers": list(tickers), "fiscal_years": list(years)})


T0 = BOTH[0]
SAME_CASES = [
    ("Which companies discuss drought?", ("many", [], [])),
    ("Which of these discuss drought?", ("many", BOTH[:3], [])),
    ("q?", ("many", [T0], [])),                                   # one company: did not fit
    ("q?", ("many", [], [OLD, NEW])),                             # two years: did not fit
    (f"Which companies discussed drought in fiscal {NEW}?", ("many", [], [NEW])),
    (f"Did {T0} mention drought in fiscal {OLD} and {NEW}?", ("two_years", [T0], [OLD, NEW])),
    (f"Did {T0} mention drought in fiscal {NEW} and {OLD}?", ("two_years", [T0], [NEW, OLD])),   # newest first
    ("Did it come up in both of its last two reports?", ("two_years", [T0], [])),
    ("How much cash?", ("level2", [T0], [NEW])),
    (f"Which companies mention drought in fiscal {ALL_YEARS[0] - 5}?", ("many", [], [])),       # refusal
    (f"Did {T0} mention drought in fiscal {ALL_YEARS[0] - 5} and {NEW}?", ("two_years", [T0], [NEW])),  # refusal
    ("q?", ("everything", [], [])),                               # unknown path
]


@pytest.mark.parametrize("question, rep", SAME_CASES)
def test_the_old_paths_route_exactly_as_level_3(question, rep):
    text = level3_reply(*rep)
    d3 = ai_router.ai_route(question, ALIASES, FILINGS, Fake(text))
    d4 = route(question, Fake(text))
    assert (d4.route, d4.fallback, d4.model_path) == (d3.route, d3.fallback, d3.model_path)


def test_a_reply_that_is_not_valid_falls_back_as_in_level_3():
    for text in ("not json", None):
        d3 = ai_router.ai_route("q?", ALIASES, FILINGS, Fake(text))
        d4 = route("q?", Fake(text))
        assert (d4.route, d4.fallback) == (d3.route, d3.fallback)


def test_years_in_the_question_must_match_the_reply_on_the_new_path():
    # Finding 2: otherwise each company's own two filings would be compared, with mixed years.
    q = f"Which companies mention drought in both fiscal {OLD} and fiscal {NEW}?"
    for years in ([], [ALL_YEARS[0], OLD]):
        d = route(q, reply("many_two_years", [], years, "both"))
        assert d.route.path == "level2" and d.fallback == "years did not match the question", years


def test_reply_years_newest_first_still_pair_older_first():
    q = f"Which companies mention drought in both fiscal {NEW} and fiscal {OLD}?"
    d = route(q, reply("many_two_years", [], [NEW, OLD], "both"))
    assert all(p == (t, acc(t, OLD), acc(t, NEW)) for p, t in zip(d.pairs, BOTH))


@pytest.mark.parametrize("years", [ALL_YEARS[:3], [2010, 2011]])
def test_not_two_years_after_the_check_does_not_fit(years):
    d = route("q?", reply("many_two_years", [], years, "both"))
    assert d.route.path == "level2" and d.fallback == "many-companies two-year route did not fit"


def test_no_company_holding_both_years_does_not_fit():
    d = route("q?", reply("many_two_years", ONE[:2], [OLD, NEW], "both"))
    assert d.route.path == "level2" and d.fallback == "many-companies two-year route did not fit"


MADE_UP = {"XX": ["X Co"], "YY": ["Y Co"], "ZZ": ["Z Co"]}


def made_up(rows):
    return [{"accession": f"{t}-{y}", "ticker": t, "fiscal_year": y} for t, y in rows]


def test_a_company_holding_neither_named_year_is_listed_apart():
    filings = made_up([("XX", 2030), ("XX", 2031), ("YY", 2032), ("YY", 2033)])
    d = router4.ai_route4("q?", MADE_UP, filings, reply("many_two_years", ["XX", "YY"], [2030, 2031], "both"))
    assert d.pairs == (("XX", "XX-2030", "XX-2031"),) and d.not_compared == (("YY", ()),)


def test_with_no_year_named_the_two_newest_filings_are_used():
    # Finding 5: research R4 says each company's two newest filings.
    filings = made_up([("XX", 2029), ("XX", 2030), ("XX", 2031), ("YY", 2030), ("ZZ", 2030), ("ZZ", 2031)])
    d = router4.ai_route4("q?", MADE_UP, filings, reply("many_two_years", [], [], "either"))
    assert d.pairs == (("XX", "XX-2030", "XX-2031"), ("ZZ", "ZZ-2030", "ZZ-2031"))
    assert d.not_compared == (("YY", (2030,)),)


def test_a_relation_on_another_path_is_ignored():
    d = route("q?", reply("many", relation="both"))
    assert d.route.path == "many" and d.relation == ""


def test_null_terms_mean_no_terms():
    # Finding 11: a null terms value is read as an empty list, as a null relation is read as none.
    d = route("q?", Fake(json.dumps({"path": "many", "tickers": [], "fiscal_years": [], "terms": None})))
    assert d.route.path == "many" and d.terms == ()


def test_a_call_result_that_is_not_a_dict_and_bad_token_counts():
    class Odd(Fake):
        def __call__(self, system, prompt):
            self.calls.append(1)
            return self.text
    assert route("q?", Odd(["not", "a", "dict"])).fallback == "reply was not valid"
    text = json.dumps({"path": "many", "tickers": [], "fiscal_years": []})
    d = router4.ai_route4("q?", ALIASES, FILINGS,
                          lambda s, p: {"text": text, "input_tokens": "9", "output_tokens": 1.5})
    assert (d.input_tokens, d.output_tokens) == (0, 0)


def test_the_examples_follow_the_contract_as_strictly_as_level_3s():
    for q, r in router4.EXAMPLES:
        assert set(r) == {"path", "tickers", "fiscal_years", "relation", "terms"}, r
        assert q.endswith("?") and json.dumps(r) in router4.SYSTEM
        if r["tickers"]:
            assert router4.MADE_UP_COMPANY in q


def test_the_prompt_wording_fixes():
    assert "a change between two years" not in router4.SYSTEM          # finding 3: it overlapped
    assert "a change in a figure between two years" in router4.SYSTEM
    assert "changing prompt part" in router4.__doc__                   # finding 6


def test_d75_and_the_plan_are_exact():
    text = (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8")
    d75 = text[text.index("## D75."):]
    d75 = d75[:d75.find("\n## D", 1)] if "\n## D" in d75[1:] else d75
    for needle in ("new topics, not taken from any question set", "years did not match the question",
                   "unknown path", "no company holds both years", "router4.CALL_CAP_MANY_TWO_YEARS",
                   "tests/test_level3_freeze.py"):
        assert needle in d75, needle
    plan = (ROOT / "specs/005-level3-search/plan.md").read_text(encoding="utf-8")
    t2 = next(l for l in plan.splitlines() if l.startswith("| T2 |"))
    assert "with a freeze record" not in t2 and "D75" in t2


# M6 task T7, PR #151 review finding 2: the decision says what code dropped from the reply, so the
# checked "no" can skip a route that lost a company or a year the model named.

def test_the_decision_records_what_code_dropped():
    q = "Does Apple mention lithium in fiscal 2025?"
    d = route(q, reply("level2", ["ZZZZ", "AAPL"], [2025], terms=["lithium"]))
    assert d.route.tickers == ("AAPL",) and d.dropped == ("ZZZZ",)
    d = route(q, reply("level2", ["AAPL"], [1999, 2025], terms=["lithium"]))
    assert d.route.years == (2025,) and d.dropped == (1999,)
    d = route(q, reply("level2", ["aapl "], [2025], terms=["lithium"]))
    assert d.route.tickers == ("AAPL",) and d.dropped == ()       # case and spaces are not a drop
    d = route(q, reply("bogus", ["ZZZZ"], [2025]))
    assert d.fallback and d.dropped == ()                         # a fallback says why in `fallback`


def test_the_new_field_does_not_shift_the_token_counts():
    # Decision4 is built by position on the new path, so `dropped` must come after the counts.
    d = route(f"Which companies mention drought in fiscal {OLD} and fiscal {NEW}?",
              reply("many_two_years", [], [OLD, NEW], "both", ["drought"]))
    assert d.route.path == "many_two_years" and (d.input_tokens, d.output_tokens) == (950, 40) and d.dropped == ()
