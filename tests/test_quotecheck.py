import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk.quotecheck import check_quote  # noqa: E402

FILING = ("Our business depends on third-party suppliers.\n"
          "Apple’s net sales grew in the “Americas” segment — driven by iPhone.\n"
          "Total net sales | $ | 416,161 | $ | 391,035\n"
          "We face intense competition in every market we serve today.")


def test_exact_match_reports_position():
    q = "Our business depends on third-party suppliers."
    r = check_quote(q, FILING)
    assert r.status == "exact" and r.found and r.char_start == 0


def test_typographic_differences_match_after_normalizing():
    r = check_quote('Apple\'s net sales grew in the "Americas" segment - driven by iPhone.', FILING)
    assert r.status == "normalized" and r.found


def test_table_row_without_bars_matches():
    assert check_quote("Total net sales $ 416,161 $ 391,035", FILING).found


def test_changed_word_or_number_fails():
    assert check_quote("Our business depends on first-party suppliers.", FILING).status == "not_found"
    assert check_quote("Total net sales $ 416,162 $ 391,035", FILING).status == "not_found"


def test_case_must_match():
    assert not check_quote("OUR BUSINESS DEPENDS ON THIRD-PARTY SUPPLIERS.", FILING).found


def test_too_short_quote_refused():
    assert check_quote("net sales", FILING).status == "too_short"
    assert check_quote("", FILING).status == "too_short"


def test_fragments_in_order_pass_but_out_of_order_fail():
    ok = "Our business depends on third-party suppliers. ... We face intense competition in every market"
    assert check_quote(ok, FILING).status == "fragments"
    bad = "We face intense competition in every market ... Our business depends on third-party suppliers."
    assert check_quote(bad, FILING).status == "not_found"


def test_short_fragment_does_not_count():
    assert check_quote("Our business depends on third-party suppliers. ... market", FILING).status == "not_found"


def test_cut_off_number_or_word_fails():
    assert check_quote("Total net sales $ 416,161 $ 391,03", FILING).status == "not_found"
    assert check_quote("ur business depends on third-party suppliers.", FILING).status == "not_found"


def test_fragments_far_apart_fail():
    far = ("Our business depends on third-party suppliers.\n" + "Filler sentence here. " * 30
           + "\nWe face intense competition in every market we serve today.")
    q = "Our business depends on third-party suppliers. ... We face intense competition in every market"
    assert check_quote(q, far).status == "not_found"


def test_bracketed_and_long_ellipsis_accepted():
    for sep in (" [...] ", " .... ", "…"):
        q = "Our business depends on third-party suppliers." + sep + "Apple's net sales grew in the"
        assert check_quote(q, FILING).status == "fragments", sep


def test_curly_outer_quotes_and_currency_cells():
    assert check_quote("“We face intense competition in every market we serve today.”", FILING).found
    assert check_quote("Total net sales $416,161 $391,035", FILING).found


def test_surrounding_quote_marks_ignored():
    assert check_quote('"We face intense competition in every market we serve today."', FILING).status == "exact"


def test_a_quote_of_dots_or_underscores_is_too_short():
    # Each quote is in the text, so the old check found every one of them "exact".
    text = (FILING + "\nSignature ______________________________ Date\nContents ............................ 12"
            "\nName _____ _____ _____ _____ _____ Title")
    for q in ("_" * 30, "." * 25, "_____ _____ _____ _____ _____"):
        assert q in text
        assert check_quote(q, text).status == "too_short", q


def test_a_real_quote_with_a_dot_leader_still_counts():
    text = "Risk Factors .......................... 12"
    assert check_quote("Risk Factors .......................... 12", text).found
