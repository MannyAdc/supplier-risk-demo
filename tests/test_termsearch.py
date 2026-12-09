"""M6 task T3: the exact word search inside one filing (specs/005-level3-search research R2).

These tests need no database: they check the pattern text, the term cleaning and the ranking. The
database tests, which run the patterns in Postgres, are in tests/test_db_termsearch.py.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from procrisk import termsearch as ts  # noqa: E402

NBSP = " "
BEFORE, AFTER = "(?:^|(?<=\\W))", "(?=\\W|$)"


def test_the_pattern_has_word_edges_that_work_with_signs_and_repeats():
    # \m and \M need a word character at the edge, so a term like U.S. would never match (R2).
    # The edges are lookarounds, so they use up no character and back-to-back repeats all count
    # (PR #146 review, finding 2).
    p = ts.term_pattern("U.S.")
    assert p.startswith(BEFORE) and p.endswith(AFTER)
    assert "\\m" not in p and "\\M" not in p


def test_signs_in_a_term_are_escaped():
    assert ts.term_pattern("C++") == BEFORE + "C\\+\\+" + AFTER
    assert ts.term_pattern("U.S.") == BEFORE + "U\\.S\\." + AFTER


def test_spaces_inside_a_phrase_match_any_run_of_spaces():
    assert ts.term_pattern("seabed  mining") == BEFORE + f"seabed[\\s{NBSP}]+mining" + AFTER


def test_rank_orders_by_matches_then_place_and_counts_chunks_per_term():
    rows = [("A:3", 3, [1, 0]), ("A:1", 1, [2, 1]), ("A:2", 2, [1, 0]), ("A:4", 4, [0, 0])]
    result = ts.rank(rows, ["alpha", "beta"])
    assert result.ranked == ("A:1", "A:2", "A:3")      # 3 matches first, then the two with 1, by place
    assert result.term_hits == {"alpha": 3, "beta": 1}


def test_pick_skips_chunks_already_shown_and_caps():
    result = ts.TermSearch(("A:1", "A:2", "A:3", "A:4", "A:5"), {})
    assert ts.pick(result, n=4) == ("A:1", "A:2", "A:3", "A:4")
    assert ts.pick(result, n=4, exclude={"A:1", "A:3"}) == ("A:2", "A:4", "A:5")
    assert ts.FIRST == 4 and ts.SECOND == 4                # research R2 and R3


class Recorder:
    """A fake connection that records the query parameters and returns no rows."""
    def __init__(self):
        self.params = None

    def execute(self, sql, params):
        self.params = params
        return self

    def fetchall(self):
        return []


def test_terms_without_a_letter_or_digit_and_repeats_are_dropped():
    # PR #146 review, findings 1 and 4: an empty or sign-only term matched every chunk, and a
    # repeat (also in another case) counted twice in the rank.
    conn = Recorder()
    r = ts.search(conn, "A", ["AI", "ai", "", "   ", ".", "--", "U.S.", "AI"])
    assert conn.params == [ts.term_pattern("AI"), ts.term_pattern("U.S."), "A"]
    assert r.term_hits == {"AI": 0, "U.S.": 0}


def test_no_usable_terms_gives_no_hits_and_needs_no_database():
    class NoCalls:
        def execute(self, *a, **k):
            raise AssertionError("no query for no terms")
    for terms in ([], ["", ".", "  "]):
        assert ts.search(NoCalls(), "A", terms) == ts.TermSearch((), {})


# M6 task T7 (the owner's choice B, D81): the loose count over a whole filing text, for the checked
# "no". It is looser than the word search on purpose (PR #151 review, findings 1 and 6): a looser
# count can only make the "no" rarer, never wrong.

def test_loose_count_allows_any_ending():
    text = "Tariffs rose. A tariff-free zone. Our expense2 note. LITHIUM."
    assert ts.loose_count(text, "tariff") == 2               # "Tariffs" and "tariff-free"
    assert ts.loose_count(text, "expense") == 1              # a footnote digit stuck to the end
    assert ts.loose_count(text, "lithium") == 1 and ts.loose_count(text, "cobalt") == 0


def test_loose_count_turns_a_final_y_into_ies():
    assert ts.loose_count("Two subsidiaries and one subsidiary.", "subsidiary") == 2
    assert ts.loose_count("Our companies.", "company") == 1


def test_loose_count_treats_curly_and_straight_apostrophes_alike():
    assert ts.loose_count("Moody’s and Moody's and Moodyʼs", "Moody's") == 3
    assert ts.loose_count("Moody's", "Moody’s") == 1


def test_loose_count_treats_a_hyphen_and_spaces_alike_inside_a_phrase():
    text = f"Rare-earth metals, rare earth\nmetals and rare{NBSP}earth metals."
    assert ts.loose_count(text, "rare earth metals") == 3
    assert ts.loose_count("deep sea and deep-sea", "deep-sea") == 2


def test_loose_count_needs_no_letter_just_before_the_term():
    assert ts.loose_count("prelithium and nonlithium", "lithium") == 0
    assert ts.loose_count("²lithium, 3lithium, _lithium and (lithium)", "lithium") == 4
    assert ts.loose_count("Sales in the U.S. and C++ code", "U.S.") == 1
    assert ts.loose_count("C++ code", "C++") == 1
