"""M7 task 2: the Level 4 quote check (specs/006-judge-fix/plan.md, section 3 item 2).

Two rules, for Level 4 with judge "m7" only. The old check and every default stay as they were, so
Levels 0 to 3, the API and the profiles keep exactly the old behaviour.
- A match may skip a page header: a line that is only "Table of Contents", and a line of 1 to 3 digits
  directly next to it. In the 40 filings, 1496 of the 1672 such lines have a page number directly
  before them (data/processed/judge_probe_2026-12-03/page_headers.py, 3 Dec 2026). Other digit-only
  lines (3072 in all) are not skipped.
  Since D100, only when the sentence goes on across the header.
- A quote under 25 characters is refused, as in the old check. Stretching it was a mistake (D100).
No database, no paid call.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from procrisk import quotecheck  # noqa: E402
from procrisk.agent import assemble, assemble4, graph4, nodes  # noqa: E402

ACC = "0001628280-26-003952"
BROKEN = ("Risk Factors. If\n22\nTable of Contents\nmajor disasters such as earthquakes, floods or other "
          "climate-related events occur, our business could suffer.")
QUOTE = "If major disasters such as earthquakes, floods or other climate-related events occur"
CHUNK_TEXT = "Our segments are as follows. Greater China includes Taiwan. Other regions cover the rest."


def test_page_headers_are_removed_only_next_to_table_of_contents():
    assert quotecheck.strip_page_headers("If\n22\nTable of Contents\nmajor disasters") == "If\nmajor disasters"
    assert quotecheck.strip_page_headers("If\nTable of Contents\n22\nmajor") == "If\nmajor"
    kept = "Revenue\n42\nmore text"
    assert quotecheck.strip_page_headers(kept) == kept            # a table value, not a page number
    assert quotecheck.strip_page_headers("a\n1234\nTable of Contents\nb") == "a\n1234\nb"   # 4 digits stay


def test_the_m7_check_matches_across_a_page_header_and_the_old_check_does_not():
    assert quotecheck.check_quote(QUOTE, BROKEN).status == "not_found"
    r = quotecheck.check_quote_m7(QUOTE, BROKEN)
    assert r.status == "across_page_header" and r.found


@pytest.mark.parametrize("quote, status", [
    ("Risk Factors. If", "too_short"),
    ("our business could suffer.", "exact"),
    ("If big disasters such as earthquakes, floods or other climate-related events occur", "not_found"),
])
def test_the_m7_check_keeps_every_other_result(quote, status):
    assert quotecheck.check_quote_m7(quote, BROKEN).status == status


def test_short_quotes_are_never_stretched():
    """D100: stretching a short quote to its sentence made "the" an accepted quote. The rule is gone."""
    assert not hasattr(quotecheck, "extend_short")


ENDED = "Sales grew in the year.\n22\nTable of Contents\nRisk factors include floods."


def test_only_a_sentence_that_goes_on_is_joined_across_a_page_header():
    """D100: two separate statements must not become one quote."""
    joined = "Sales grew in the year. Risk factors include floods."
    assert quotecheck.check_quote_m7(joined, ENDED).status == "not_found"
    assert quotecheck.strip_page_headers(ENDED) == ENDED
    assert quotecheck.check_quote_m7(QUOTE, BROKEN).found                  # the real case of M6-M-03 still passes


@pytest.mark.parametrize("before, after", [
    ("Fees are paid to", "Amazon in the U.S. and elsewhere."), ("The aircraft is used by the", "U.S. Air Force."),
    ("At", "December 31, 2025, we held cash."), ("It depends on prices and", "2 other factors."), ("Costs of", "(1) staff rose.")])
def test_a_line_that_clearly_goes_on_is_joined_also_before_a_capital_or_a_number(before, after):
    """PR #171 review, finding 5."""
    text = f"{before}\n22\nTable of Contents\n{after}"
    assert quotecheck.strip_page_headers(text) == f"{before}\n{after}"


@pytest.mark.parametrize("text", [
    "Net sales\n22\nTable of Contents\nNet income",                       # a heading, then a heading
    "Total assets | 500\n22\nTable of Contents\nother liabilities",        # a table row
    "Our main risks are:\n22\nTable of Contents\nfloods and storms."])     # a list follows
def test_headings_tables_and_lists_are_not_joined(text):
    assert quotecheck.strip_page_headers(text) == text


def _chunk(text):
    return {"chunk_id": f"{ACC}:7", "accession": ACC, "ticker": "TSLA", "fiscal_year": 2025, "item": "1A",
            "text": text}


def _call(quote):
    text = json.dumps({"mentions": True, "chunk_id": f"{ACC}:7", "quote": quote})
    return lambda prompt: {"text": text, "input_tokens": 100, "output_tokens": 20, "cost_usd": 0.0001}


def _finding():
    return nodes.Finding(accession=ACC, ticker="TSLA", fiscal_year=2025, searches=1)


def test_judge_filing_keeps_the_old_rules_by_default_and_takes_the_m7_ones_when_asked():
    f, _ = nodes.judge_filing("q", _finding(), [_chunk(BROKEN)], BROKEN, _call(QUOTE))
    assert f.verdict == "unclear"                         # the old behaviour, as Level 3 has it
    f, step = nodes.judge_filing("q", _finding(), [_chunk(BROKEN)], BROKEN, _call(QUOTE),
                                 check=quotecheck.check_quote_m7)
    assert f.verdict == "yes" and f.quote == QUOTE


@pytest.mark.parametrize("quote", ["the", "China includes Taiwan.", "Taiwan"])
def test_the_m7_judge_never_accepts_a_short_quote(quote):
    """The audit's case (3 Dec 2026): a "yes" whose quote is one common word must not count."""
    filing = "Intro. " + CHUNK_TEXT
    f, step = nodes.judge_filing("q", _finding(), [_chunk(CHUNK_TEXT)], filing, _call(quote),
                                 check=quotecheck.check_quote_m7)
    assert f.verdict == "unclear" and step["outputs"]["model_quote"] == quote


def test_a_fragments_match_across_a_page_header_keeps_its_weaker_label():
    quote = "If major disasters such as earthquakes ... climate-related events occur, our business could suffer."
    assert quotecheck.check_quote_m7(quote, BROKEN).status == "fragments"


def test_the_scorer_counts_a_quote_across_a_page_header_as_found_and_apart():
    import importlib.util
    spec = importlib.util.spec_from_file_location("score_answers", ROOT / "scripts" / "score_answers.py")
    sa = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sa)
    assert "across_page_header" in sa.PASSING
    assert sa.quote_counts([{"status": "exact"}, {"status": "across_page_header"}, {"status": "not_found"}]) == (2, 1)


def test_the_second_check_keeps_the_old_rule_by_default():
    yes = nodes.Finding(accession=ACC, ticker="TSLA", fiscal_year=2025, verdict="yes", quote=QUOTE,
                        chunk_id=f"{ACC}:7")
    out, checked = assemble._recheck([yes], {ACC: BROKEN})
    assert out[0].verdict == "unclear" and checked == []
    out, checked = assemble._recheck([yes], {ACC: BROKEN}, check=quotecheck.check_quote_m7)
    assert out[0].verdict == "yes" and checked[0]["status"] == "across_page_header"


def test_the_assemble_functions_pass_the_check_on():
    yes = nodes.Finding(accession=ACC, ticker="TSLA", fiscal_year=2025, verdict="yes", quote=QUOTE,
                        chunk_id=f"{ACC}:7")
    reply, checked = assemble.many([yes], {ACC: BROKEN}, check=quotecheck.check_quote_m7)
    assert checked and reply["companies"] == ["TSLA"]
    old = nodes.Finding(accession="A-24", ticker="TSLA", fiscal_year=2024, verdict="no")
    reply, checked = assemble.two_years((2024, 2025), [old, yes], {ACC: BROKEN, "A-24": ""},
                                        check=quotecheck.check_quote_m7)
    assert reply["answer"] == "only fiscal 2025"
    reply, checked = assemble4.many_two_years("newer_only", (2024, 2025), [("TSLA", "A-24", ACC)], [],
                                              [old, yes], {ACC: BROKEN, "A-24": ""},
                                              check=quotecheck.check_quote_m7)
    assert checked and "TSLA" in reply["companies"]


def test_level4_deps_select_the_quote_rules_and_default_to_m7():
    """The default is "m7" since M7 passed (specs/009-m7-judge-default FR-002). "m6" still picks M6's quote check."""
    assert graph4.Level4Deps.__dataclass_fields__["judge"].default == "m7"
    assert graph4.quote_rules("m6") is quotecheck.check_quote
    assert graph4.quote_rules("m7") is quotecheck.check_quote_m7
    with pytest.raises(ValueError):
        graph4.quote_rules("m8")


def test_the_freeze_chain_records_task_2_on_every_file_it_changes():
    from freeze_records import m7_changes, m7_problems
    changes = m7_changes()
    for path in ("src/procrisk/quotecheck.py", "src/procrisk/agent/nodes.py", "src/procrisk/agent/assemble.py",
                 "src/procrisk/agent/assemble4.py", "src/procrisk/agent/graph4.py"):
        assert any(s["task"] == "2" for s in changes.get(path, [])), path
    assert m7_problems() == []
