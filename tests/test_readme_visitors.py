"""The README's visitor section and live-demo section (M3 task T022, FR-014, FR-015, research R13).

The visitor section says what the demo shows, that it is off most of the time, that a question
needs an access code, and how to ask for one. The live-demo section gives the AWS setup, the on and
off steps, the cost and the limits. Two parts wait for the owner: the contact route (T021) and the
measured cost of one switch-on (T020, the next-day Billing reading). Both are now in (T021 on
28 Nov, the Budgets reading on 29 Nov 2026), so no test is marked xfail.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
# M4 task 9 (owner, 30 Nov 2026): the long sections moved from the README to files in docs/.
MOVED = {"Live demo on AWS": "docs/LIVE_DEMO.md", "Limits": "docs/LIMITS.md", "Status": "docs/STATUS.md"}


def section(heading):
    """The text of the `## heading` section, up to the next `## ` heading. A section that moved
    to docs/ is read from its file."""
    if heading in MOVED:
        return (ROOT / MOVED[heading]).read_text(encoding="utf-8")
    start = README.index(f"\n## {heading}")
    end = README.find("\n## ", start + 1)
    return README[start:end if end != -1 else len(README)]


def test_the_visitor_section_comes_right_after_the_intro_and_the_disclaimer():
    # The owner asked for a clear disclaimer first (30 Nov 2026), then the visitor section.
    # Second first-time reader (30 Nov 2026): "In one minute" first, then the disclaimer.
    headings = re.findall(r"^## (.+)$", README, re.M)
    assert headings[:3] == ["In one minute", "Disclaimer", "For visitors: try the live demo"], headings[:4]


def test_the_visitor_section_says_what_the_demo_shows_and_how_to_get_in():
    text = section("For visitors: try the live demo")
    # First-time-reader review (30 Nov 2026): "the author", not "the owner", and the advice warning
    # only in the disclaimer.
    for needle in ("https://riskfilings-analysis-demo.yatabuild.com", "switched off most of the time",
                   "the author switches it on", "access code", "10-K", "quote-check result", "fiscal year",
                   "retrieval level", "route", "cost"):
        assert needle in text, needle
    # FR-014: how the access code works inside belongs in DECISIONS.md, not here.
    assert "X-Access-Code" not in text and "Parameter Store" not in text
    # FR-015 and R13: the text for the day the demo ends is written in advance.
    assert "The live demo has ended" in text


def test_the_live_demo_section_gives_the_setup_the_steps_and_the_cost():
    text = section("Live demo on AWS")
    for needle in ("t4g.small", "Sydney", "deploy/template.yaml", "CloudFormation",
                   "infrastructure as code", "manual release gate", "/proc-risk-assess/image-tag",
                   "4 hours", "USD 1", "USD 3", "USD 12", "7.75 to 8.15",
                   "deploy/OWNER_STEPS.md", "deploy/TEARDOWN.md", "deploy/RESTORE.md",
                   "15 Apr 2027", "D47"):
        assert needle in text, needle


def test_the_limits_name_the_aws_risks():
    text = section("Limits")
    for needle in ("spending total", "database volume", "schema.sql", "journal", "Free plan"):
        assert needle in text, needle


def test_the_intro_no_longer_says_laptop_only():
    intro = README[:README.index("\n## ")]
    assert "demo on one laptop" not in intro
    # The security reviews moved from the intro to the README's Limits (first-time-reader review).
    short = README[README.index("\n## Limits"):README.index("\n## ", README.index("\n## Limits") + 1)]
    assert "docs/security/review-2.md" in short


def test_the_visitor_section_names_the_owners_contact_route():
    # T021, owner's choice (28 Nov 2026): "GitHub issue". Issues are public, so the text warns
    # against personal data, and the code is never posted in an issue (AGENTS.md rule 2).
    text = section("For visitors: try the live demo")
    assert "CONTACT_ROUTE" not in text and "T021" not in text
    for needle in ("open an issue", "Access code request", "public", "personal data",
                   "never posts the code in an issue"):
        assert needle in text, needle
    tasks = (ROOT / "specs" / "002-aws-deploy" / "tasks.md").read_text(encoding="utf-8")
    t021 = next(l for l in tasks.splitlines() if re.match(r"- \[[ x]\] T021 ", l))
    assert t021.startswith("- [x] T021") and 'owner: "GitHub issue"' in t021


def test_the_live_demo_section_gives_the_measured_cost_of_one_switch_on():
    text = section("Live demo on AWS")
    assert re.search(r"switch-on cost(s)? (about )?USD \d", text)   # PR #81 review, finding 15
    # T020 step 6 (29 Nov 2026): the Budgets page showed USD 4.35 late on 28 Nov and USD 4.48 at
    # 10:03 and 13:10 on 29 Nov, less than the prices predict, so the reading is given with its
    # limit, not as the full cost.
    for needle in ("USD 4.35", "USD 4.48", "not complete"):
        assert needle in text, needle



# --- PR #81 review fixes ----------------------------------------------------------------------

def test_the_visitor_section_matches_the_page_and_keeps_owner_notes_hidden():
    text = section("For visitors: try the live demo")
    # Finding 1, changed on 5 Dec 2026: the page names the report of each quote at every level.
    assert "the company and fiscal year of the report the AI names for each quote (not at Level 0)" in text
    assert "(listed in [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md))" in text   # finding 13, Data moved
    # Finding 11: the "ended" text is a note for the owner, so visitors do not see it.
    note = re.search(r"<!--(.*?)-->", text, re.S)
    assert note and "The live demo has ended" in note.group(1)
    assert '"Test-set results"' not in note.group(1)
    # Finding 14: no inside detail of the access code.
    for banned in ("SecureString", "/proc-risk-assess/access-code", "header"):
        assert banned not in text, banned


def test_the_live_demo_section_is_honest_about_the_budget_cost_and_end():
    text = section("Live demo on AWS")
    for needle in ("backstop", "lags", "main control", "whole AWS account",       # finding 3
                   "including the domain's share", "100 questions",                # finding 4
                   "any AWS account that has Bedrock access"):                     # finding 2
        assert needle in text, needle
    assert "keeps working" not in text


def test_the_limits_and_intro_fit_the_server_too():
    limits = section("Limits")
    for needle in ("One laptop or one small server", "nothing enforces this", "`spend_log`"):
        assert needle in limits, needle   # findings 8, 9 and 10
    intro = README[:README.index("\n## ")]
    assert "no regular users" in intro   # finding 7
    # The short README keeps the main limits in view (AGENTS.md rule 8) and links the full list.
    short = README[README.index("\n## Limits"):README.index("\n## ", README.index("\n## Limits") + 1)]
    assert "One laptop or one small server" in short and "docs/LIMITS.md" in short


def test_the_status_table_has_the_live_demo_rows():
    status = section("Status")   # finding 12
    rows = [l for l in status.splitlines() if l.startswith("| ")]
    assert any("AWS" in r and "D47" in r for r in rows)
    assert any("T020" in r for r in rows)


def test_the_t023_audit_findings_for_the_readme_are_fixed():
    # PR #83, audit findings 7, 18 and 20.
    status = section("Status")
    for needle in ("`docker version`", "Budgets"):
        assert needle in status, needle   # finding 7: every open T020 check
    limits = section("Limits")
    assert "and no monitoring." not in limits   # finding 18
    live = section("Live demo on AWS")
    assert "as the laptop's saved run logs" in live   # finding 20
