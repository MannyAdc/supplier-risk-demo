"""M6 task T5: the answer of the many-companies two-year path (research R4, decision 7, D78).

Code builds the answer from the judge's verdict on each filing. A company fits the relation only
when every possible reading of its unclear or not-searched filings fits it. It is left out only
when no reading fits. Otherwise it is "not decided". No model call.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk.agent import assemble4  # noqa: E402
from procrisk.agent.nodes import Finding  # noqa: E402

QUOTE = "The company describes this topic in its annual report."


def finding(t, y, verdict):
    acc = f"{t}-{y}"
    if verdict == "yes":
        return Finding(acc, t, y, verdict="yes", quote=QUOTE, chunk_id=f"{acc}:1")
    return Finding(acc, t, y, verdict=verdict)


def run(relation, verdicts, not_compared=()):
    """`verdicts`: {ticker: (older verdict, newer verdict)} for years 2030 and 2031."""
    pairs = tuple((t, f"{t}-2030", f"{t}-2031") for t in verdicts)
    findings = [finding(t, y, v) for t, (o, n) in verdicts.items() for y, v in ((2030, o), (2031, n))]
    texts = {f.accession: f"x {QUOTE} y" for f in findings}
    return assemble4.many_two_years(relation, (2030, 2031), pairs, not_compared, findings, texts)


@pytest.mark.parametrize("relation, fits", [
    ("both", {"A"}), ("older_only", {"B"}), ("newer_only", {"C"}), ("either", {"A", "B", "C"}),
])
def test_each_relation_lists_the_companies_that_fit(relation, fits):
    reply, _ = run(relation, {"A": ("yes", "yes"), "B": ("yes", "no"), "C": ("no", "yes"), "D": ("no", "no")})
    assert set(reply["companies"]) == fits and not reply["refused"]


def test_an_unclear_filing_decides_only_when_every_reading_agrees():
    v = {"A": ("yes", "unclear"), "B": ("no", "unclear"), "C": ("unclear", "not_searched")}
    reply, _ = run("either", v)
    assert reply["companies"] == ["A"]                   # A fits whatever its newer filing says
    assert reply["not_decided"] == ["B", "C"]
    reply, _ = run("both", v)
    assert reply["companies"] == [] and reply["not_decided"] == ["A", "C"]   # B cannot fit "both"


def test_companies_that_do_not_hold_both_years_are_listed_apart():
    reply, _ = run("both", {"A": ("yes", "yes")}, not_compared=(("B", (2030,)), ("C", ())))
    assert reply["not_compared"] == [{"ticker": "B", "holds": [2030]}, {"ticker": "C", "holds": []}]
    assert "Not compared, holding only fiscal 2030: B." in reply["answer"]
    assert "Not compared, holding neither year: C." in reply["answer"]


def test_no_company_fits_gives_an_empty_list_with_the_caution():
    reply, _ = run("both", {"A": ("no", "no"), "B": ("yes", "no")})
    assert reply["companies"] == [] and not reply["refused"]
    assert assemble4.EMPTY_CAUTION in reply["answer"]        # worded for this path (PR #148 review)


def test_nothing_clear_at_all_is_a_refusal_that_still_names_the_companies_apart():
    reply, _ = run("both", {"A": ("unclear", "not_searched")}, not_compared=(("B", (2030,)),))
    assert reply["refused"] and "Not compared, holding only fiscal 2030: B." in reply["answer"]


def test_a_yes_whose_quote_fails_the_second_check_becomes_unclear():
    pairs = (("A", "A-2030", "A-2031"),)
    findings = [finding("A", 2030, "yes"), finding("A", 2031, "yes")]
    texts = {"A-2030": "nothing like it", "A-2031": f"x {QUOTE} y"}
    reply, quotes = assemble4.many_two_years("both", (2030, 2031), pairs, (), findings, texts)
    assert reply["companies"] == [] and reply["not_decided"] == ["A"] and len(quotes) == 1


def test_each_company_has_its_two_filings():
    with pytest.raises(ValueError):
        assemble4.many_two_years("both", (2030, 2031), (("A", "A-2030", "A-2031"),), (),
                                 [finding("A", 2030, "yes")], {"A-2030": QUOTE})


def test_the_relation_words_in_the_answer():
    reply, _ = run("older_only", {"B": ("yes", "no")})
    assert reply["answer"].startswith("Companies whose filing mentions it in fiscal 2030 but not in fiscal 2031: B.")


# ---- PR #148 review fixes ----

@pytest.mark.parametrize("relation, verdicts", [("older_only", ("yes", "no")), ("newer_only", ("no", "yes"))])
def test_a_one_year_list_says_the_other_year_is_not_proof(relation, verdicts):
    # Finding 2: the listed company fits only because one filing is "no", which is not proof (D23).
    reply, _ = run(relation, {"B": verdicts})
    assert reply["companies"] == ["B"] and assemble4.ONE_YEAR_CAUTION in reply["answer"]


def test_the_empty_list_caution_matches_the_words_of_this_path():
    reply, _ = run("both", {"A": ("no", "no")})
    assert assemble4.EMPTY_CAUTION in reply["answer"] and "'do not fit'" in assemble4.EMPTY_CAUTION
    assert "no mention found" not in reply["answer"]


def test_with_no_years_named_the_answer_gives_each_companys_years():
    # Finding 9: companies can compare different years, so the answer names them.
    pairs = (("A", "A-2024", "A-2025"), ("B", "B-2025", "B-2026"))
    findings = [finding("A", 2024, "yes"), finding("A", 2025, "yes"), finding("B", 2025, "yes"),
                finding("B", 2026, "no")]
    texts = {f.accession: f"x {QUOTE} y" for f in findings}
    reply, _ = assemble4.many_two_years("both", (), pairs, (), findings, texts)
    assert reply["answer"].startswith("Companies whose two newest filings both mention it: A.")
    assert "Years compared: A fiscal 2024 and 2025, B fiscal 2025 and 2026." in reply["answer"]


def test_the_data_model_matches_the_reply():
    # Finding 7.
    text = (ROOT / "specs/005-level3-search/data-model.md").read_text(encoding="utf-8")
    row = next(l for l in text.splitlines() if l.startswith("| `not_compared` |"))
    assert '{"ticker", "holds"}' in row
    assert next(l for l in text.splitlines() if l.startswith("| `companies` |"))
