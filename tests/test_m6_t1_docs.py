"""M6 task T1: the research notes, the data model and the writer session's brief (specs/005-level3-search/).

The writer session reads only data-model.md and writer-brief.md, so those two files hold no quoted
example wording (research R6). The other checks pin what the plan promised for stage 2's first task.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "specs" / "005-level3-search"
sys.path.insert(0, str(ROOT / "src"))
from procrisk import wording_overlap as wo  # noqa: E402


def read(name):
    return (SPEC / name).read_text(encoding="utf-8")


def test_research_has_r1_to_r8_with_decision_rationale_and_alternatives():
    text = read("research.md")
    parts = re.split(r"\n## (R\d+)\. ", text)
    names = parts[1::2]
    assert names == [f"R{i}" for i in range(1, 9)]
    for name, body in zip(names, parts[2::2]):
        for label in ("**Decision**", "**Rationale**", "**Alternatives considered**"):
            assert label in body, (name, label)


def test_research_settles_the_exact_search():
    text = read("research.md")
    assert "whole-word" in text and "websearch_to_tsquery" in text and "~*" in text
    spec = read("spec.md")
    assert "can serve the exact search inside one filing" not in spec


def test_the_data_model_names_the_new_fields():
    text = read("data-model.md")
    for field in ("`terms`", "`term_hits`", "`relation`", "`not_compared`", "`expected_relation`",
                  "`needs_meaning`", '`"many_two_years"`', "eval/sealed_m6/questions_m6.jsonl",
                  "eval/test_set_m6_seal.json"):
        assert field in text, field


def test_the_writer_reads_no_example_wording():
    for name in ("writer-format.md", "writer-brief.md"):
        assert wo.example_wordings([SPEC / name]) == [], name


def test_the_brief_sets_the_counts_the_limits_and_the_key_check():
    brief = read("writer-brief.md")
    for needle in ("12 of each kind", "about 16", "two blind agent teams", "judges", "pass or fail",
                   "never print", "no paid call", "no AWS", "M6_OVERLAP_QUESTIONS", "eval/sealed_m6/",
                   "writer-format.md"):
        assert needle in brief, needle
    for forbidden in ("analysis.md", "research.md", "plan.md", "spec.md", "docs/EVALUATION.md",
                      "D69", "D71", "eval/sealed_m5/", "eval/runs/", "eval/results/", "src/procrisk/agent/"):
        assert forbidden in brief, forbidden


# ---- PR #141 review fixes ----

def section(text, heading):
    start = text.index(heading)
    nxt = text.find("\n## ", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def test_review_1_the_writer_format_gives_every_shape_the_scorer_reads():
    fmt = read("writer-format.md")
    assert "as in M2" not in fmt
    for kind in ("`number`", "`change`", "`text`", "`choice`", "`terms`", "`set`"):
        assert kind in fmt, kind
    for needle in ("`tolerance_abs`", "`pattern`", "`nocase`", "`{\"change\": ", "only fiscal",
                   "`neither`", "`report_date`", "data/filing_list.json", "`mention_pattern`"):
        assert needle in fmt, needle


def test_review_2_m5s_second_search_stays_for_the_baseline():
    r3 = section(read("research.md"), "## R3.")
    assert "are removed from code" not in r3
    assert "M5's Level 3 keeps" in r3 and "M6's Level 3 does not use" in r3


def test_review_3_the_writer_gets_the_routing_rules():
    fmt = read("writer-format.md")
    for needle in ("exactly one company", "at most one year", "`outside`",
                   "`kind` equals `expected_path` for all 48"):
        assert needle in fmt, needle
    assert "one company in one named year" in read("writer-brief.md")


def test_review_4_the_read_limits_are_closed():
    brief = read("writer-brief.md")
    for needle in ("Read nothing outside this list", "README.md", "git log", "`gh`", "memory",
                   "src/procrisk/questions.py", "every subagent prompt", "`filings`, `chunks` and `xbrl_facts`",
                   "data/processed/question_vectors.json", "Never open or print `.env`"):
        assert needle in brief, needle
    r6 = section(read("research.md"), "## R6.")
    assert "writer-format.md" in r6 and "reads only data-model.md" not in r6


def test_review_5_the_wording_check_is_named_and_defined():
    brief, r6 = read("writer-brief.md"), section(read("research.md"), "## R6.")
    assert "tests/test_m6_wording_overlap.py" in brief and "Start only after" in brief
    for needle in ("tests/test_m6_wording_overlap.py", "eval/sealed/questions_test.jsonl",
                   "eval/questions_draft.jsonl", "eval/questions_handmade.jsonl",
                   "eval/sealed_m5/questions_m5.jsonl", "src/procrisk/questions.py", "IDs"):
        assert needle in r6, needle
    rule = next(l for l in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
                if l.startswith("- **While the M6 test set is sealed**"))
    assert "tests/test_m6_wording_overlap.py" in rule


def test_review_6_the_writer_does_not_see_the_search_design():
    brief = read("writer-brief.md")
    assert "data-model.md" in section(brief, "## What you must never read")
    for name in ("writer-format.md", "writer-brief.md"):
        text = read(name)
        # `terms` is also an answer kind the writer needs, so the route field is matched by its words.
        for needle in ("search terms", "term_hits", "whole-word match", "at most 4"):
            assert needle not in text, (name, needle)
    assert "writer-format.md" in read("data-model.md")


def test_review_7_meaning_questions_have_a_yes_rule():
    assert "`yes_rule`" in read("writer-format.md")
    brief = read("writer-brief.md")
    assert "`yes_rule`" in brief and "confirm `needs_meaning`" in brief


def test_review_9_and_10_freeze_list_and_regex_edges():
    research = read("research.md")
    assert "every Level 3 file that changed, plus the router prompt" in research
    for needle in ("(^|\\W)", "\\s+", "U.S.", "C++"):
        assert needle in section(research, "## R2."), needle


def test_review_11_small_points():
    assert "to be tested in stage 2 task T3" in read("spec.md")
    r4 = section(read("research.md"), "## R4.")
    assert "holds neither is left out" not in r4 and "holds neither year" in r4
    assert "meaning run again" not in read("research.md")
    assert "Bedrock" in read("writer-brief.md")
