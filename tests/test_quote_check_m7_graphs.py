"""M7 task 2, PR #162 review: the Level 4 quote rules end to end, and Level 3 unchanged.

Runs Level 4's real loop (graph4.run_graph4, with the fakes of tests/test_graph4.py) on a quote across
a page header and on a short quote, on every per-filing path, with judge "m7" and "m6". And runs Level
3's real loop (graph.run_graph, with the fakes of tests/test_agent_graph.py) on the same quotes, to show
its judge's trace is the old one. No database, no paid call.
"""
import dataclasses
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import test_agent_graph as l3t  # noqa: E402
import test_graph4 as l4t  # noqa: E402
from procrisk.agent import graph, graph4  # noqa: E402

BROKEN = ("Risk Factors. If\n22\nTable of Contents\nmajor disasters such as earthquakes, floods or other "
          "climate-related events occur, our business could suffer.")
QUOTE = "If major disasters such as earthquakes, floods or other climate-related events occur"
SHORT_CHUNK = "Our segments are as follows. Greater China includes Taiwan. Other regions cover the rest."
SHORT = "China includes Taiwan."


class L4(l4t.Fakes):
    """Level 4 fakes whose target filing holds `text`, and whose judge says yes to it with `quote`."""

    def __init__(self, reply, acc, text, quote):
        super().__init__(reply, first={acc: l4t.YES % (f"{acc}:1", quote)})
        self.acc, self.text = acc, text

    def make_search(self, question_text):
        base = super().make_search(question_text)

        def search(text, accession):
            if accession == self.acc:
                return [l4t.chunk(f"{accession}:1", self.text)]
            return base(text, accession)
        return search

    def run(self, question, judge):
        texts = {**l4t.TEXTS, self.acc: "Intro. " + self.text}
        deps = dataclasses.replace(self.deps(), filing_texts=texts, judge=judge)
        return graph4.run_graph4(question, deps)


def _verdict(result, acc):
    return next(f for f in result["filings_searched"] if f["accession"] == acc)


def _paths():
    intc = sorted((f for f in l4t.FILINGS if f["ticker"] == "INTC"), key=lambda f: f["fiscal_year"])
    years = [f["fiscal_year"] for f in intc]
    old, new = l4t.OLD, l4t.NEW
    both = sorted({f["ticker"] for f in l4t.FILINGS if f["fiscal_year"] == old}
                  & {f["ticker"] for f in l4t.FILINGS if f["fiscal_year"] == new})
    target = next(f for f in l4t.FILINGS if f["ticker"] == both[0] and f["fiscal_year"] == new)
    return [
        ("many", l4t.many(), "Which companies discuss drought?", l4t.FILINGS[0]["accession"]),
        ("two_years", {"path": "two_years", "tickers": ["INTC"], "fiscal_years": years, "relation": None,
                       "terms": ["14A"]},
         f"Did Intel mention 14A in fiscal {years[0]} and fiscal {years[1]}?", intc[1]["accession"]),
        ("many_two_years", l4t.two_year_reply([old, new], relation="newer_only"),
         f"Which companies mention drought in fiscal {new} but not in fiscal {old}?", target["accession"]),
    ]


@pytest.mark.parametrize("path, reply, question, acc", _paths(), ids=[p[0] for p in _paths()])
def test_level4_m7_accepts_a_quote_across_a_page_header_on_every_path_and_m6_does_not(path, reply, question, acc):
    m7 = L4(reply, acc, BROKEN, QUOTE).run(question, "m7")
    assert m7["path"] == path
    found = _verdict(m7, acc)
    assert found["verdict"] == "yes" and found["quote"] == QUOTE     # past the judge and the second check
    m6 = L4(reply, acc, BROKEN, QUOTE).run(question, "m6")
    assert _verdict(m6, acc)["verdict"] == "unclear"


@pytest.mark.parametrize("judge", ["m6", "m7"])
def test_level4_refuses_a_short_quote_with_both_judges(judge):
    acc = l4t.FILINGS[0]["accession"]
    run = L4(l4t.many(), acc, SHORT_CHUNK, SHORT).run("Which companies discuss drought?", judge)
    assert _verdict(run, acc)["verdict"] == "unclear"


class L3(l3t.Fakes):
    def __init__(self, acc, text, quote):
        super().__init__(first={acc: l3t.YES % (f"{acc}:1", quote)})
        self.acc, self.text = acc, text

    def make_search(self, question_text):
        base = super().make_search(question_text)

        def search(text, accession):
            if accession == self.acc:
                return [{"chunk_id": f"{accession}:1", "accession": accession, "ticker": "X", "fiscal_year": 0,
                         "item": "1A", "text": self.text}]
            return base(text, accession)
        return search


@pytest.mark.parametrize("text, quote, filing_check, reason", [
    (BROKEN, QUOTE, "not_found", "quote not found in the filing"),
    (SHORT_CHUNK, SHORT, "too_short", "quote too short (under 25 characters)"),
])
def test_level3_s_judge_trace_on_these_quotes_is_the_old_one(text, quote, filing_check, reason):
    fk = L3(None, text, quote)
    acc = l3t.accs("AAPL")[-1]
    fk.acc, fk.first = acc, {acc: l3t.YES % (f"{acc}:1", quote)}
    deps = dataclasses.replace(fk.deps(), filing_texts={**l3t.TEXTS, acc: "Intro. " + text})
    r = graph.run_graph(l3t.MANY, deps)
    first = next(s for s in r["steps"] if s["kind"] == "judge" and s["inputs"]["accession"] == acc)
    assert first["outputs"] == {
        "verdict": "unclear", "final_verdict": "unclear", "chunk_id": "", "quote": "",
        "note": "the model said yes, but its quote failed the quote check",
        "model_quote": quote, "model_chunk_id": f"{acc}:1", "filing_check": filing_check,
        "chunk_check": filing_check, "reason": reason}
