"""M9: the judge setting "m9", whose note asks the judge to check the time and status of what the question asks
about (specs/014-judge-year-check/spec.md, FR-001 and FR-002). No database, no paid call."""
import dataclasses
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import test_graph4 as l4t  # noqa: E402
from procrisk import quotecheck  # noqa: E402
from procrisk.agent import graph4, wiring4  # noqa: E402


def test_m9_is_a_judge_and_the_default_stays_m7():
    assert graph4.JUDGES == ("m6", "m7", "m9")
    assert graph4.Level4Deps.__dataclass_fields__["judge"].default == "m7"
    assert wiring4.level4_judge({}) == "m7"
    assert wiring4.level4_judge({"LEVEL4_JUDGE": "m9"}) == "m9"


NOTE_M9 = ("You see one filing only, for the fiscal year named above. Decide only whether this filing shows what the "
           "question is about for that fiscal year. If the question asks about an event or an action, say true only "
           "if the filing states that it was completed during this filing's fiscal year. Say false if the filing "
           "shows it only in another year, or only as planned, pending, agreed but not completed, proposed or under "
           "review. If the question asks whether a topic is mentioned or discussed, a mention in this filing is "
           "enough. Do not judge conditions about other filings or other companies: the tool checks those itself.")


def test_the_m9_note_is_the_one_the_design_fixed():
    """The pass rule was fixed for this wording (specs/014-judge-year-check). A later change needs its own run."""
    assert graph4.JUDGE_NOTE_M9 == NOTE_M9


def test_the_m9_note_states_the_time_and_status_rule():
    note = graph4.JUDGE_NOTE_M9
    for needle in ("one filing", "fiscal year", "completed", "another year", "planned", "pending",
                   "mentioned or discussed", "other filings or other companies"):
        assert needle in note, needle


def test_the_m9_note_names_no_company_topic_or_question():
    """FR-001: a general rule. No ticker, company name or the topics of the errors it follows."""
    import json
    aliases = json.loads((ROOT / "config" / "companies.json").read_text(encoding="utf-8"))["aliases"]
    words = {w.lower() for w in re.findall(r"[A-Za-z]+", graph4.JUDGE_NOTE_M9)}
    names = {str(k).lower() for k in aliases} | {str(v).lower() for v in aliases.values()}
    assert not words & names
    for topic in ("pension", "annuity", "insurer", "acquisition", "divestiture", "satellite", "taiwan", "drought"):
        assert topic not in graph4.JUDGE_NOTE_M9.lower()


def test_only_m9_adds_the_m9_note():
    q = "Which companies?"
    assert graph4.judge_question(q, "m9") == f"{q}\n\n{graph4.JUDGE_NOTE_M9}"
    assert graph4.JUDGE_NOTE_M9 not in graph4.judge_question(q, "m7")
    assert graph4.JUDGE_NOTE_M9 not in graph4.judge_question(q, "m6")


def test_m9_uses_m7_s_quote_check():
    assert graph4.quote_rules("m9") is quotecheck.check_quote_m7
    assert graph4.quote_rules("m7") is quotecheck.check_quote_m7
    assert graph4.quote_rules("m6") is quotecheck.check_quote


_INTC_YEARS = sorted(f["fiscal_year"] for f in l4t.FILINGS if f["ticker"] == "INTC")


@pytest.mark.parametrize("reply, question", [
    (l4t.many(), "Which companies discuss drought?"),
    ({"path": "two_years", "tickers": ["INTC"], "fiscal_years": _INTC_YEARS, "relation": None, "terms": ["14A"]},
     f"Did Intel mention 14A in fiscal {_INTC_YEARS[0]} and fiscal {_INTC_YEARS[1]}?"),
    (l4t.two_year_reply([l4t.OLD, l4t.NEW]), f"Which companies mention drought in both fiscal {l4t.OLD} and fiscal {l4t.NEW}?"),
], ids=["many", "two_years", "many_two_years"])
def test_every_judge_prompt_holds_the_m9_note_only_with_m9(reply, question):
    for judge in ("m9", "m7", "m6"):
        fk = l4t.Fakes(reply)
        r = graph4.run_graph4(question, dataclasses.replace(fk.deps(), judge=judge))
        assert fk.prompts
        assert all((graph4.JUDGE_NOTE_M9 in p) == (judge == "m9") for _, _, p in fk.prompts), judge
        assert r["steps"][0]["outputs"]["judge"] == judge


def test_the_router_never_gets_the_m9_note():
    routed = []

    class Rec(l4t.Fakes):
        def route(self, question_text):
            routed.append(question_text)
            return super().route(question_text)

    q = "Which companies discuss drought?"
    fk = Rec(l4t.many())
    graph4.run_graph4(q, dataclasses.replace(fk.deps(), judge="m9"))
    assert routed == [q]
