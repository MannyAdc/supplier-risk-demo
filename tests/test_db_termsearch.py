"""M6 task T3: the exact word search inside one filing, run in Postgres (research R2).

Database tests run against the local Docker Postgres, in a throwaway schema. They are skipped when
the database is not reachable. The cases are the ones R2 names: signs at the edge of a term, a phrase
across a line break or a double space, a hyphen and a non-breaking space.
"""
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk import config, db, termsearch as ts  # noqa: E402

psycopg = pytest.importorskip("psycopg")

ACC, OTHER = "0000000001-25-000001", "0000000002-25-000001"
NBSP = " "


@pytest.fixture
def conn():
    config.load_env()
    try:
        c = db.connect(config.db_conninfo())
    except Exception as exc:  # no database, or no password set
        pytest.skip(f"database not reachable: {type(exc).__name__}")
    schema = "test_" + uuid.uuid4().hex[:8]
    c.execute(f"CREATE SCHEMA {schema}")
    c.execute(f"SET search_path TO {schema}, public")
    c.commit()
    try:
        db.apply_schema(c)
        yield c
    finally:
        c.rollback()
        c.execute(f"DROP SCHEMA {schema} CASCADE")
        c.commit()
        c.close()


def filing(acc, ticker):
    return {"accession": acc, "ticker": ticker, "company": "Test Co", "cik": 1,
            "fiscal_year": 2025, "report_date": "2025-12-31", "filing_date": "2026-02-01",
            "url": "https://example.test", "sha256": "0" * 64, "text": "x"}


def chunk(seq, text, acc=ACC, ticker="TST"):
    return {"chunk_id": f"{acc}:{seq:05d}", "accession": acc, "ticker": ticker, "fiscal_year": 2025,
            "seq": seq, "item": "1A", "item_title": "Risk Factors", "item_method": "headings",
            "char_start": 0, "char_end": len(text), "text": text}


TEXTS = [
    "Tariffs on goods from the U.S. may rise.",           # 0: U.S. inside a sentence
    "Sales in the U.S.",                                   # 1: U.S. at the very end
    "Our US business and the USA market.",                 # 2: no U.S. with dots
    "We said the AI tools are new. AI, AI and more AI.",   # 3: AI four times, and inside "said"
    "Code written in C++ runs here.",                      # 4
    "Seabed\nmining comes up once here.",                  # 5: a line break
    "seabed  mining, with a double space.",                # 6: a double space
    f"seabed{NBSP}mining in a third form.",                # 7: a non-breaking space
    "Deep-sea projects only.",                             # 8: the hyphen form only
    "Deep sea ones only.",                                 # 9: the spaced form only
    "Seabed mining, seabed mining and seabed mining.",     # 10: three matches, placed last
]


def load(conn):
    db.load(conn, [filing(ACC, "TST"), filing(OTHER, "OTH")],
            [chunk(i, t) for i, t in enumerate(TEXTS)] + [chunk(0, "U.S. and AI and C++", OTHER, "OTH")])


def ids(*seqs):
    return tuple(f"{ACC}:{s:05d}" for s in seqs)


def test_signs_at_the_edge_match_as_written(conn):
    load(conn)
    assert ts.search(conn, ACC, ["U.S."]).ranked == ids(0, 1)          # not "US" or "USA"
    assert ts.search(conn, ACC, ["C++"]).ranked == ids(4)


def test_whole_words_only_without_case(conn):
    load(conn)
    r = ts.search(conn, ACC, ["ai"])
    assert r.ranked == ids(3) and r.term_hits == {"ai": 1}             # "said" does not count


def test_a_phrase_matches_across_a_line_break_a_double_space_and_a_non_breaking_space(conn):
    # Each form is in its own chunk, so each one must match on its own (PR #146 review, finding 3).
    load(conn)
    r = ts.search(conn, ACC, ["seabed mining"])
    assert set(r.ranked) == set(ids(5, 6, 7, 10))


def test_more_matches_beat_an_earlier_place(conn):
    load(conn)
    r = ts.search(conn, ACC, ["seabed mining"])
    assert r.ranked == ids(10, 5, 6, 7)                  # chunk 10 has 3 matches, so it comes before 5, 6 and 7


def test_a_hyphen_is_matched_as_written(conn):
    load(conn)
    assert ts.search(conn, ACC, ["deep-sea"]).ranked == ids(8)
    assert ts.search(conn, ACC, ["deep sea"]).ranked == ids(9)


def count(conn, text, term):
    return conn.execute("SELECT regexp_count(%s, %s, 1, 'i')", [text, ts.term_pattern(term)]).fetchone()[0]


def test_back_to_back_repeats_all_count(conn):
    # PR #146 review, finding 2: the old trailing edge used up the character the next match needed.
    assert count(conn, "AI AI AI", "AI") == 3
    assert count(conn, "U.S. U.S.", "U.S.") == 2
    assert count(conn, "x_AI and AIx", "AI") == 0


def test_letters_outside_ascii_are_word_characters(conn):
    # PR #146 review, finding 5: whole words depend on the database locale. This fails if the
    # locale changes so that a letter like Ä counts as a sign.
    assert count(conn, "Äai and éAI and AIé", "ai") == 0
    assert count(conn, "ÄRGER and ärger", "ärger") == 2


def test_fetch_returns_the_chunks_in_the_order_asked(conn):
    # M6 task T4: the term hits are fetched by ID, in the shape the searches return.
    load(conn)
    rows = ts.fetch(conn, list(ids(4, 0)))
    assert [r["chunk_id"] for r in rows] == list(ids(4, 0))
    assert set(rows[0]) >= {"chunk_id", "accession", "ticker", "fiscal_year", "item", "text"}
    assert rows[0]["source"] == "term" and ts.fetch(conn, []) == []


def test_quotes_and_a_backslash_in_a_term_are_matched_as_written(conn):
    assert count(conn, "the company's plan", "company's") == 1
    assert count(conn, 'a "quoted" word', '"quoted"') == 1
    assert count(conn, "path a\\b here", "a\\b") == 1


def test_rank_counts_every_match_and_stays_inside_one_filing(conn):
    load(conn)
    r = ts.search(conn, ACC, ["AI", "U.S."])
    assert r.ranked == ids(3, 0, 1)                                     # 4 AI matches, then by place
    assert r.term_hits == {"AI": 1, "U.S.": 2}
    assert all(c.startswith(ACC) for c in r.ranked)                     # never the other filing


PROBES = TEXTS + [
    "AI AI AI", "U.S. U.S.", "x_AI and AIx", "Äai and éAI and AIé", "ÄRGER and ärger",
    "the company's plan", 'a "quoted" word', "path a\\b here", "lithium-ion and prelithium",
    # Unicode cases where Python and Postgres differ (PR #151 review, finding 6)
    "lithium² and ²lithium and lithium½", "seabed mining", "seabed mining",
    "seabed\u0085mining", "seabed\u001fmining", "Ki and ſea and İt and ǅx",
]
PROBE_TERMS = ["U.S.", "C++", "ai", "seabed mining", "deep-sea", "deep sea", "ärger", "company's",
               '"quoted"', "a\\b", "lithium", "ki", "sea", "it", "dzx"]


def test_the_loose_count_never_counts_less_than_postgres(conn):
    # M6 task T7 (D81): the checked "no" counts in Python on the whole filing text. Where Python
    # finds no match, Postgres's word search must find none either, so the loose count is never
    # below the Postgres count, on every case above and the Unicode probes.
    for text in PROBES:
        for term in PROBE_TERMS:
            assert ts.loose_count(text, term) >= count(conn, text, term), (text, term)


def test_a_term_with_no_match_counts_zero(conn):
    load(conn)
    r = ts.search(conn, ACC, ["helium", "C++"])
    assert r.term_hits == {"helium": 0, "C++": 1} and r.ranked == ids(4)
