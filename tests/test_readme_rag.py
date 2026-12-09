"""The README names RAG and hybrid search, and explains both (owner, 30 Nov 2026).

The owner saw that the README never says "RAG" or "hybrid", though Levels 1 to 3 are retrieval
followed by a model answer, and Level 2 is hybrid search: a meaning (vector) search and a keyword
(full-text) search merged by reciprocal rank fusion (src/procrisk/retrieve.py, `rrf`).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")


def section(heading):
    start = README.index(f"\n## {heading}")
    end = README.find("\n## ", start + 1)
    return README[start:end if end != -1 else len(README)]


def glossary_entry(term):
    return next(l for l in section("Glossary").splitlines() if l.startswith(f"- **{term}"))


def test_the_glossary_explains_rag_and_hybrid_rag():
    entry = glossary_entry("RAG (retrieval-augmented generation)")
    for needle in ("finds passages", "from those passages", "Hybrid RAG", "by meaning", "by keywords",
                   "reciprocal rank fusion", "Level 2"):
        assert needle in entry, needle


def test_the_retrieval_levels_use_the_words():
    entry = glossary_entry("Retrieval level")
    assert "Level 2: hybrid search" in entry
    assert "| Level 2 (hybrid search: meaning and keywords) |" in section("Results")


def test_the_first_lines_name_rag_and_link_the_glossary():
    text = section("In one minute")
    assert re.search(r"RAG \(retrieval-augmented generation, see the \[Glossary\]\(#glossary\)\)", text)
    assert "hybrid search" in text


def test_the_code_really_fuses_two_searches():
    code = (ROOT / "src" / "procrisk" / "retrieve.py").read_text(encoding="utf-8")
    assert "def rrf(" in code and "websearch_to_tsquery" in code
    assert "rrf([vec, kw]" in code                       # PR #108 review, finding 8


# ---- PR #108 review fixes ----

def test_review_1_level_3_answers_are_built_by_code():
    entry = glossary_entry("RAG (retrieval-augmented generation)")
    assert "code builds the final answer from those judgements" in entry
    assemble = (ROOT / "src" / "procrisk" / "agent" / "assemble.py").read_text(encoding="utf-8")
    assert "with no model call" in assemble.splitlines()[0]


def test_review_2_and_3_level_0_is_not_called_rag():
    text = section("In one minute")
    assert "answers with RAG" not in text
    assert re.search(r"Levels 1 to 4 use RAG \(retrieval-augmented generation, see the \[Glossary\]\(#glossary\)\)",
                     text)
    # M5 S11: an AI model picks Level 3's path (D71).
    assert "no search, a search by meaning, hybrid search, and two kinds of agentic RAG, where an AI model picks a search path" in text


def test_review_4_hybrid_search_is_a_bold_term():
    assert "**Hybrid search**" in glossary_entry("RAG (retrieval-augmented generation)")


def test_review_5_and_7_short_sentences_and_no_overclaim():
    entry = glossary_entry("RAG (retrieval-augmented generation)")
    sentences = [s for s in re.split(r"(?<=\.)\s+", entry) if s]      # split on full stops only
    assert max(len(s.split()) for s in sentences) <= 30, max(sentences, key=lambda s: len(s.split()))
    assert "full-text search" not in entry and "exact names" not in entry
    assert "Keyword search finds exact terms" in entry


def test_the_two_mistakes_are_logged():
    assert (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8").count("PR #108") >= 2
