"""The short README and the docs it points to (M4 task 9, owner's request, 30 Nov 2026).

The owner found the README too long for a visitor. It becomes one or two screens: a one-line
summary, the disclaimer in a warning box, a screenshot, how to try it, a "find your path" table, a
diagram, the tech stack (the owner asked for it), a small results table, the status, the main
limits, a short "run it", the folder layout and links. The details move, unchanged in meaning, to
files in docs/. Ideas from the README survey: the owner's voc-demo and well-starred public
repositories (a tagline, one picture, a warning box, links out, a path table, an annotated tree).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
EVALUATION_OLDER = (lambda e: e[e.index("## Older tests of the harder questions"):e.index("\n## ", e.index("## Older tests of the harder questions") + 5)])(
    (ROOT / "docs" / "EVALUATION.md").read_text(encoding="utf-8"))   # the older rows moved from the README (D132)
DOCS = {name: ROOT / "docs" / name for name in
        ("STATUS.md", "HOW_IT_WORKS.md", "EVALUATION.md", "LIVE_DEMO.md", "RUN.md", "LIMITS.md")}


def section(heading):
    start = README.index(f"\n## {heading}")
    end = README.find("\n## ", start + 1)
    return README[start:end if end != -1 else len(README)]


def test_the_readme_is_short():
    # 150 lines, plus the data freshness section, a glossary and a license line (owner, 30 Nov 2026),
    # plus 5 for the live-demo callout box (owner, 30 Nov 2026, tests/test_readme_callout.py),
    # plus 1 for the RAG glossary term (owner, 30 Nov 2026, tests/test_readme_rag.py),
    # plus 13 for the four-levels section (owner, 30 Nov 2026, tests/test_readme_levels.py),
    # plus 2 for why there is no re-ranking (owner, 4 Dec 2026, tests/test_rerank_docs.py),
    # plus 10 for why there is no agent swarm, with its table (owner, 4 Dec 2026, tests/test_swarm_docs.py),
    # plus 16 for how the search was chosen, on several criteria (owner, 4 Dec 2026, tests/test_search_choice_docs.py).
    # plus 26 for the five levels and the cost of more companies (owner, 5 Dec 2026, tests/test_level_results_docs.py).
    # plus 4 for the bar chart of the harder questions (owner, 8 Dec 2026: "include the bar chart and label the numbers there").
    # plus 8 for the chart's data labels, the build history row and the note on this repository's history
    # (owner, 9 Dec 2026, publishing decisions).
    assert len(README.splitlines()) <= 270, len(README.splitlines())


def test_the_sections_come_in_this_order():
    # First-time-reader review (owner, 30 Nov 2026): the results come before the build details,
    # and the status, which only the author follows, comes late.
    # Second first-time reader: "In one minute" right under the screenshot, so a 1-minute skim
    # reaches it, and the disclaimer right after it.
    # The owner (30 Nov 2026): a plain table of the four levels right before the results.
    headings = re.findall(r"^## (.+)$", README, re.M)
    assert headings == ["In one minute", "Disclaimer", "For visitors: try the live demo", "Find your path",
                        "The five retrieval levels", "Results", "How it works", "Tech stack", "Data and updates", "Limits", "Status",
                        "Run the tests (Windows PowerShell)", "Repository layout", "Glossary", "License",
                        "Read more"], headings


# ---- first-time-reader review (owner, 30 Nov 2026) ----

def test_no_internal_code_or_tag_reaches_a_first_time_reader():
    # A visitor does not know the project's milestone, decision, task or criterion codes, nor its
    # source tags. They stay in docs/.
    for pattern in (r"\bM[1-5]\b", r"\bMilestone\b", r"\bD\d{1,2}\b", r"\bSC-\d", r"\bT0\d\d\b",
                    r"\[inference", r"\[tested", r"\[read", r"\bthe owner\b", r"\bswitch-on\b"):
        assert not re.search(pattern, README), pattern


def test_the_first_lines_say_who_it_is_for_and_who_made_it():
    intro = README.split("\n## ", 1)[0]
    assert "how a company's purchasing team could check a supplier" in intro
    assert "short for procurement risk assessment" in intro
    # The owner's names stay out of the files (AGENTS.md rule 2, the local names list).
    assert "a project by its author" in intro


def test_the_glossary_defines_the_terms_a_visitor_meets():
    text = section("Glossary")
    for term in ("SEC", "EDGAR", "10-K", "Item 1A", "XBRL", "Risk theme", "Quote check", "Retrieval level",
                 "Test set", "Chunk and vector", "Fiscal year"):
        assert f"**{term}" in text, term
    assert "Level 0" in text and "Level 3" in text


def test_each_warning_appears_once_outside_the_glossary():
    body = README.replace(section("Glossary"), "")
    assert body.count("not investment advice") == 1
    assert body.count("does not prove that the quote supports") + body.count("not that it supports") <= 1


def test_the_results_rows_all_give_numbers():
    text = section("Results")
    assert "the same at both levels" not in text
    # Since 5 Dec 2026 the details are in docs/ and the README keeps the totals (the owner: details go to docs/).
    # Second first-time reader: totals, the other two levels, and what happens to failed quotes.
    # Since 8 Dec 2026 the older rows are in docs/EVALUATION.md (D132).
    assert "| 24 of 50 | 29 of 50 | 42 of 50, with fixed rules |" in EVALUATION_OLDER and "never counted as checked" in text
    evaluation = DOCS["EVALUATION.md"].read_text(encoding="utf-8")
    assert "still shown and never counted as checked" in evaluation and "For 78 of them, a script found the filing's own words" in evaluation


def test_the_totals_are_computed_from_the_results():
    # PR #105 review, finding 9: Level 3 from the results file, Levels 1 and 2 from the share table
    # in docs/EVALUATION.md (A 8, B 8, C 6, D 6, P 8, R 14 questions).
    results = (ROOT / "eval" / "results" / "level3_test_run_2026-11-25.txt").read_text(encoding="utf-8")
    l3 = dict(re.findall(r"([ABCDPR]) (\d+) of \d+", re.search(r"Correct per type \(Level 3\): (.*)", results).group(1)))
    l3 = {k: int(v) for k, v in l3.items()}
    counts = {"A": 8, "B": 8, "C": 6, "D": 6, "P": 8, "R": 14}
    evaluation = DOCS["EVALUATION.md"].read_text(encoding="utf-8")

    def level(label):
        row = re.search(rf"\| {re.escape(label)} \| ([^\n]+)", evaluation[evaluation.index("## Test-set results"):]).group(1)
        shares = [float(x) for x in row.split("|")[:6]]
        return dict(zip("ABCDPR", (round(s * counts[t]) for s, t in zip(shares, "ABCDPR"))))

    l1, l2 = level("1 (vector)"), level("2 (hybrid + filters)")
    text = EVALUATION_OLDER   # the row moved from the README on 8 Dec 2026 (D132)
    assert f"| {sum(l1.values())} of 50 | {sum(l2.values())} of 50 | {sum(l3.values())} of 50, with fixed rules |" in text   # 24, 29, 42


def test_the_license_is_the_full_mit_text():
    lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
    for part in ("Permission is hereby granted, free of charge, to any person obtaining a copy",
                 "The above copyright notice and this permission notice shall be included in all",
                 "copies or substantial portions of the Software.",
                 "IN NO EVENT SHALL THE\nAUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER"):
        assert part in lic, part
    assert "not covered by this license" in section("License")


def test_the_pr105_review_points():
    # Finding 1: the router is rules only (src/procrisk/agent/router.py), and most questions take
    # the Level 2 path. Finding 2: correct answers, not answers given.
    assert "AI agent that picks a route" not in README
    # M5 S11: an AI model now picks the path (D70, D71). The rules stay as the baseline.
    assert "an AI model picks a path from the question" in README
    text = section("Results")
    # Since 5 Dec 2026 the details are in docs/ and the README keeps the totals (the owner: details go to docs/).
    assert "Right answers" in text and "| 0 of 50, not a fair test |" in EVALUATION_OLDER   # moved on 8 Dec 2026 (D132)
    assert "take the Level 2 path, so they score the same as Level 2" in DOCS["EVALUATION.md"].read_text(encoding="utf-8")
    assert "about 20 hours on and 100 questions" in section("In one minute")
    assert "USD 0.085 of server time" in DOCS["LIVE_DEMO.md"].read_text(encoding="utf-8")
    assert "before any Level 3 prompt existed" in section("Glossary")
    assert "no monitoring other than the Budget alerts" in section("Limits")
    build_log = (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")
    assert any(l.startswith("| 30 Nov") and "PR #105" in l and "rules only" in l for l in build_log.splitlines())


def test_the_second_reader_points():
    assert "the last two 10-Ks of each of 20 companies" in section("Limits")
    assert "by comparing the risk headings with the year before" in section("In one minute")
    assert "an estimate from the price list" in section("In one minute")
    run = section("Run the tests (Windows PowerShell)")
    assert "need Docker" in run and "not AWS" in run
    assert "Claude (Anthropic)" in section("Tech stack")
    assert "the story page, the overview, the company page and the question page" in section("Repository layout")


def test_the_license_is_mit_without_a_personal_name():
    # The owner chose MIT (30 Nov 2026). The local names list keeps names out, so the copyright
    # line names the project's author, not a person.
    lic = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert lic.startswith("MIT License") and "Copyright (c) 2026 the proc-risk-assess-demo author" in lic
    assert 'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND' in lic
    text = section("License")
    assert "MIT License" in text and "[LICENSE](LICENSE)" in text and "public SEC filings" in text


def test_the_readme_says_where_the_data_came_from_and_that_it_does_not_update():
    # Owner, 30 Nov 2026: say the data was pulled through the SEC's API, that no automatic update
    # was built, and that newer data needs a manual run. The URLs are in scripts/list_filings.py,
    # src/procrisk/filings.py and src/procrisk/xbrl.py [read].
    text = " ".join(section("Data and updates").split())
    # First-time-reader review: the README keeps the plain facts, and the server details (the
    # database dump and reset, the ticker file, Milestone 5 in D40) move to docs/LIMITS.md.
    for part in ("`data.sec.gov`", "EDGAR archive", "run by hand", "24 and 25 Nov 2026", "29 Nov 2026",
                 "30 Nov 2026", "Nothing updates by itself.", "No job checks the SEC", "again by hand",
                 "two paid AI steps", "docs/LIMITS.md", "possible next step"):
        assert part in text, part
    limits = DOCS["LIMITS.md"].read_text(encoding="utf-8")
    for part in ("It does not update by itself", "Milestone 5", "D40", "theme check", "role check",
                 "the owner's review", "snapshot", "database reset", "30 Nov 2026"):
        assert part in limits, part
    build_log = (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")
    assert any(l.startswith("| 30 Nov") and "PR #102" in l and "restore_db.sh" in l for l in build_log.splitlines())
    how = DOCS["HOW_IT_WORKS.md"].read_text(encoding="utf-8")
    assert "submissions" in how and "`data.sec.gov`" in how


def test_the_warning_then_a_one_line_summary_sit_under_the_title():
    """The owner, 5 Dec 2026: the disclaimer's warning box comes first, right under the title."""
    lines = [l for l in README.splitlines() if l.strip()]
    assert lines[0] == "# supplier-risk-demo"
    assert lines[1] == "> [!WARNING]" and lines[2].startswith("> **A demonstration of AI tool development only.**")
    summary = lines[3].replace("<ins>", "").replace("</ins>", "")
    assert summary.startswith("**") and summary.endswith("**") and len(summary) < 160


def test_the_disclaimer_section_points_to_the_warning_box():
    body = section("Disclaimer").split("\n", 2)[2].lstrip("\n")
    assert body.startswith("The warning at the top of this page applies to all of it. Also:\n- ")


def test_the_screenshot_exists_and_says_what_it_shows():
    m = re.search(r"!\[([^\]]+)\]\((docs/images/[^)]+)\)", README)
    assert m, "no screenshot"
    assert len(m.group(1).split()) >= 10, "the alt text should be a full sentence"
    image = ROOT / m.group(2)
    assert image.exists() and image.stat().st_size > 20_000
    assert README.index(m.group(0)) < README.index("\n## For visitors")
    # A short clip that plays by itself, so a visitor sees the demo while the server is off (the owner, 5 Dec 2026).
    data = image.read_bytes()
    assert data[:6] == b"GIF89a" and b"NETSCAPE2.0" in data and len(data) < 2_000_000
    assert "saved real answer" in README


def test_how_it_works_has_a_diagram_github_draws():
    text = section("How it works")
    assert "```mermaid" in text and "flowchart" in text
    for part in ("EDGAR", "pgvector", "Quote check", "DeepSeek V3.2", "Claude"):
        assert part in text, part


def test_the_tech_stack_names_every_part():
    # Owner, 30 Nov 2026: the tech stack is what a technical visitor looks for.
    text = section("Tech stack")
    for part in ("Python 3.13", "FastAPI", "PostgreSQL 18", "pgvector", "Amazon Bedrock", "DeepSeek V3.2",
                 "Titan Text Embeddings V2", "Nova 2 Lite", "LangGraph", "Docker Compose", "Caddy",
                 "CloudFormation", "GitHub Actions", "pip-audit", "pytest", "Spec Kit"):
        assert part in text, part


def test_the_results_match_the_detailed_results():
    text = section("Results")
    for figure in ("295 of 303", "848 of 948", "23 of 69"):
        assert figure in text, figure
    # Since 5 Dec 2026 the details are in docs/ and the README keeps the totals (the owner: details go to docs/).
    evaluation = DOCS["EVALUATION.md"].read_text(encoding="utf-8")
    for figure in ("0 of 6 to 6 of 6", "from 6 to 13 of 14", "Level 2 USD 0.15, Level 3 USD 0.50", "2 of 3"):
        assert figure in evaluation, figure
    assert "| 3 (agentic) | 0.50 | 1.00 | 0.67 | 1.00 | 0.88 | 0.93 | 2 |" in evaluation


def test_every_link_in_the_readme_points_to_a_file_that_exists():
    for target in re.findall(r"\]\(([^)#]+)\)", README):
        if target.startswith("http"):
            continue
        assert (ROOT / target).exists(), target


def test_each_docs_file_holds_what_moved_out_of_the_readme():
    moved = {
        "STATUS.md": ("| Part | State |", "Milestone 4", "D54"),
        "HOW_IT_WORKS.md": ("reciprocal rank fusion", "What the quote check proves", "0.6386", "ANSWER_MODEL"),
        "EVALUATION.md": ("FinanceBench", "A correction.", "Mellanox", "Test-set results"),
        "LIVE_DEMO.md": ("t4g.small", "manual release gate", "7.75 to 8.15", "USD 4.48"),
        "RUN.md": ("--require-hashes -r requirements.lock", "SSO profile", "AWS_CA_BUNDLE"),
        "LIMITS.md": ("pip-audit", "spending total", "nothing enforces this"),
    }
    for name, needles in moved.items():
        text = DOCS[name].read_text(encoding="utf-8")
        assert text.startswith("# "), name
        for needle in needles:
            assert needle in text, (name, needle)


def test_the_read_more_table_links_every_docs_file():
    text = section("Read more")
    for name in DOCS:
        assert f"docs/{name}" in text, name


def test_the_layout_is_an_annotated_folder_tree():
    text = section("Repository layout")
    assert "```" in text
    for folder in ("src/procrisk/", "scripts/", "tests/", "eval/", "deploy/", "docs/", "specs/"):
        assert folder in text, folder


# ---- PR #101 review fixes ----

def test_the_cost_line_gives_the_month_first_and_keeps_its_tag():
    # Finding 1: the switch-on figure is an inference, and the fixed IP and disk cost every day.
    text = section("In one minute")
    assert "USD 7.75 to 8.15 a month" in text and "an estimate from the price list" in text
    line = next(l for l in DOCS["LIVE_DEMO.md"].read_text(encoding="utf-8").splitlines() if l.startswith("- **Cost of one switch-on:**"))
    assert "about USD 0.15" in line and "[inference]" in line


def test_the_risk_compare_gap_is_a_stated_limit():
    # Finding 2: specs/003 plan.md, "The page and README say so".
    assert "19 of 20" in section("Limits") and "JPM" in section("Limits")
    assert "19 of 20" in DOCS["LIMITS.md"].read_text(encoding="utf-8")


def test_the_visitor_section_keeps_its_conditions():
    # Finding 3: the route shows only at Level 3, and the cost is the model calls, not the bill.
    text = section("For visitors: try the live demo")
    assert "at Levels 3 and 4, the route the question took" in text and "cost in model calls" in text


def test_the_headline_result_carries_its_sample_caveat():
    # Finding 4.
    text = section("In one minute")
    assert "The test sets are small, with one run each." in text and "Other AI agents checked the keys" in text


def test_the_retry_is_not_claimed_to_have_run():
    # Finding 5: D54, a retry has not been seen in action.
    for name in ("LIVE_DEMO.md", "LIMITS.md"):
        assert "A retry has not been seen in action yet" in DOCS[name].read_text(encoding="utf-8"), name


def test_the_smaller_points():
    assert "Nova 2 Lite (a second model, for comparison)" in section("Tech stack")          # finding 6
    assert "It never recommends trades" in README                                          # finding 8
    how = DOCS["HOW_IT_WORKS.md"].read_text(encoding="utf-8")
    for result in ("found exactly in the filing", "not found in the filing", "too short to check"):
        assert result in how, result                                                       # finding 9
    status = DOCS["STATUS.md"].read_text(encoding="utf-8")
    assert "Left: the README rewrite" not in status                                        # finding 10
    assert "are live since" not in status and "are live since" not in README
    assert "Risk changes" in section("How it works")                                       # finding 11


def test_the_results_rows_are_the_detailed_ones():
    # Finding 12: the README table comes from these rows (6 of 14 is 0.43, 13 of 14 is 0.93).
    evaluation = DOCS["EVALUATION.md"].read_text(encoding="utf-8")
    assert "| 2 (hybrid + filters) | 0.50 | 1.00 | 0.67 | 0.00 | 0.88 | 0.43 | 2 |" in evaluation
    assert "Cost: Level 2 USD 0.15, Level 3 USD 0.50" in evaluation
    assert round(6 / 14, 2) == 0.43 and round(13 / 14, 2) == 0.93


def test_the_shortening_mistakes_are_logged():
    # Findings 1 and 3 were Claude's mistakes while shortening (AGENTS.md, Mistake log).
    build_log = (ROOT / "docs" / "BUILD_LOG_ROWS.md").read_text(encoding="utf-8")
    assert any(l.startswith("| 30 Nov") and "PR #101" in l and "[inference]" in l and "Level 3" in l
               for l in build_log.splitlines())


def test_agents_md_points_to_the_status_file():
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "the Status table in `docs/STATUS.md`" in agents
    assert "the Status table in `README.md`" not in agents
