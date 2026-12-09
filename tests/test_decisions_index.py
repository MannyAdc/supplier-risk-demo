"""Every engineering decision is recorded in the repository (owner's request, 27 Nov 2026).

An audit compared the owner's private planning log with the repository: 86 decisions, 70 recorded,
7 partly recorded, 9 missing, 2 mismatched. docs/DECISIONS.md D40 records the missing and partial
ones and indexes the design choices that live in the two research files, so a reader of
DECISIONS.md alone finds every decision. The private log itself is not public, so nothing in the
repository may cite it as a source.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECISIONS = (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8")
SPECS = ROOT / "specs"
AGENTS = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
TASKS = (SPECS / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")


def section(number):
    start = DECISIONS.index(f"## D{number}.")
    nxt = DECISIONS.find("\n## D", start + 1)
    return DECISIONS[start:] if nxt == -1 else DECISIONS[start:nxt]


def research_sections(folder):
    text = (SPECS / folder / "research.md").read_text(encoding="utf-8")
    return [int(n) for n in re.findall(r"^## R(\d+)\.", text, re.M)]


def index_block(d40, folder):
    """The index lines under one research file's name, up to the next blank line."""
    start = d40.index(folder)
    body = d40.index("\n", start) + 1   # the lines after the folder's own line
    end = d40.find("\n\n", body)
    return d40[body:end]


def test_d40_indexes_every_research_section_of_both_milestones():
    d40 = section(40)
    for folder in ("001-level3-agentic-retrieval", "002-aws-deploy"):
        assert folder in d40, folder
        # Each block stops at the next blank line, so the M3 list cannot stand in for the M2 one
        # (PR #68 review).
        block = index_block(d40, folder)
        numbers = [int(n) for n in re.findall(r"\bR(\d+) ", block)]
        assert numbers == research_sections(folder), (folder, numbers)


def test_d40_records_the_decisions_that_were_missing():
    d40 = section(40)
    for needle in ("Azure", "Knowledge Bases", "39 hours", "M4", "M5", "webhook", "Langfuse",
                   "500 MB", "68.8 seconds", "8 hours"):
        assert needle in d40, needle


def test_d40_completes_the_partly_recorded_decisions():
    d40 = section(40)
    for needle in ("three spoken questions", "IAM user", "comparisons", "deny rules", "Streamlit",
                   "USD 0.25", "503", "Vite"):
        assert needle in d40, needle


def test_d40_claims_only_what_the_repository_shows():
    d40 = section(40)
    # PR #68 review: no career content or private source, no [tested] on counts a reader cannot
    # repeat, only rule 11 tags, and no line that reads as an open approval.
    for banned in ("job ads", "owner's own files", "[tested: audit agent", "[tested: its report",
                   "[not read at the time]", "interface was approved"):
        assert banned not in d40, banned
    questions = next(l for l in d40.splitlines() if "three spoken questions" in l)
    assert "planned" in questions and "covers M1" in questions
    assert "since superseded" in d40
    limits = d40[d40.index("**Limits:**"):]
    assert "come from the private log" in limits


def test_d1_points_to_the_later_paid_domain():
    # Audit mismatch: D1 says "no recurring spend", but since D39 the domain is paid in money.
    assert "D39" in section(1) and "Added 27 Nov 2026" in section(1)


def test_no_file_cites_the_private_planning_log():
    files = list(SPECS.rglob("*.md")) + [ROOT / "docs" / "DECISIONS.md", ROOT / "README.md",
                                          ROOT / "AGENTS.md", ROOT / "BUILD_LOG.md",
                                          ROOT / "docs" / "BUILD_LOG_ROWS.md"]   # EXPLAIN_ALOUD.md is not in this copy
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "planning file" not in text, path.name
        assert not re.search(r"\bprivate plan\b", text, re.I), path.name   # PR #68 review


def test_the_stage_2_budget_raise_to_30_hours_is_recorded():
    assert "about 30 hours" in AGENTS and "Approve 5 hours" in AGENTS
    assert "about 30 hours" in TASKS and "Approve 5 hours" in TASKS
    # PR #68 review: the time has its source, and the Estimate section says when to ask again.
    assert re.search(r"26\.3 hours[^.]*\[tested: `Get-Date`", TASKS)
    assert "much past 30 hours" in TASKS
