"""M4 (company risk profiles): the spec, plan, research, mockup and records stay correct.

Stage 1 (approved 29 Nov 2026) was documents and a mockup only. Stage 2 (approved the same day,
D49) builds it. These tests check the claims and rules those documents must keep: the approval
records, the honest limits, the measured figures, and that the mockup loads nothing from another
host. Renamed from test_m4_stage1_docs.py (PR #87 review, finding 8).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC_DIR = ROOT / "specs" / "003-company-risk-profiles"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def rule_12():
    return next(l for l in read("AGENTS.md").splitlines() if l.startswith("12. **Milestones.**"))


def test_rule_12_records_the_m4_approvals_and_nothing_more():
    rule = rule_12()
    assert 'M4 (company risk profiles) stage 1 was approved by the owner on 29 Nov 2026 ("Approve stage 1")' in rule
    assert "specs/003-company-risk-profiles/" in rule
    # Stage 2, 29 Nov 2026 at 12:10: the owner's words, the budget and the four choices.
    assert 'M4 stage 2 (building) was approved by the owner on 29 Nov 2026 ("yes to M4 stage 2 thing")' in rule
    for needle in ("about 23 to 30 hours", "open without the access code", "no score or rating",
                   "the same 20 companies", "the mockup as shown", "D49"):
        assert needle in rule, needle
    # PR #87 review, findings 2, 4 and 5: the guard sentences are in the rule itself.
    for needle in ("The paid profile run still needs the owner's yes on a dry-run cost (rule 6).",
                   "As in M3, the owner does every account step (the push workflow, the image tag, each switch-on), "
                   "and no agent creates, changes or deletes an AWS resource by any route.",
                   "Any raise needs the owner's yes.",
                   "OWNER_STEPS.md steps 28 to 31, then a stop and start"):
        assert needle in rule, needle
    # M5 stage 1 was approved on 1 Dec 2026 (tests/test_m5_stage1.py), so the rule now ends with M6.
    # M6 stage 1 was approved on 2 Dec 2026 (tests/test_m6_stage1_approval.py), so it now ends with M7.
    # M7 was approved on 3 Dec 2026 (tests/test_m7_approval.py), so it now ends with M8.
    assert rule.rstrip().endswith("M10 and later milestones are not approved.")
    # PR #84 review, finding 9: the old closing sentences are gone (case-sensitive, so it can fail).
    assert ". Later milestones are not approved." not in rule
    assert "M4 stage 2 and later milestones are not approved." not in rule


def test_the_stage_2_approval_is_recorded_in_decisions_and_readme():
    decisions = read("docs/DECISIONS.md")
    d49 = decisions[decisions.index("## D49."):]
    # PR #87 review, finding 1: the total uses the 0.52 hours stage 1 used, with its source.
    for needle in ("yes to M4 stage 2 thing", "12:10", "23 to 30 hours", "about 24 to 31 hours",
                   "0.52 hours [tested: `Get-Date`, 00:59 to 01:30", "rule 6", "no new AWS resource",
                   # Findings 3, 6 and 7: the release needs a restart, the open paths are listed,
                   # and the embedding claim is tagged.
                   "then a stop and start", "`/companies`, `/company`, `/question` and `/profiles.json`",
                   "no new embedding run [inference]"):
        assert needle in d49, needle
    # Finding 3: the plan, the quickstart and research R7 give the same release steps.
    for path in ("specs/003-company-risk-profiles/plan.md", "specs/003-company-risk-profiles/quickstart.md",
                 "specs/003-company-risk-profiles/research.md"):
        text = read(path)
        assert "steps 26 to 31" not in text, path
        assert "steps 28 to 31" in text and "stop and start" in text, path
    status = read("docs/STATUS.md")   # moved from the README in M4 task 9
    assert "Milestone 4" in status and "stage 2 was approved on 29 Nov 2026" in status
    assert "Later milestones are not approved." not in status


def test_the_build_log_records_the_missed_gap_and_the_shell_edit():
    log = read("docs/BUILD_LOG_ROWS.md")
    mistakes = log[log.index("## AI mistakes"):log.index("## Overruled suggestions")]
    assert "question page only" in mistakes and "procurement risk assessment" in mistakes
    assert "Get-Content" in mistakes and "Shift-JIS" in mistakes


def test_every_stage_1_document_exists():
    for name in ("spec.md", "plan.md", "research.md", "data-model.md", "quickstart.md",
                 "contracts/pages.md", "checklists/requirements.md", "mockup/index.html"):
        assert (SPEC_DIR / name).is_file(), name


def test_the_spec_says_stage_2_is_approved_and_keeps_the_limits():
    spec = read("specs/003-company-risk-profiles/spec.md")
    assert "Stage 2 (building) is not approved" not in spec
    assert "Stage 2 (building) was approved on 29 Nov 2026" in spec
    assert "never a trade recommendation" in spec
    assert "not that it supports the theme" in spec
    assert "**FR-012**" in spec and "no score, rating" in spec


def test_no_banned_words_in_m4_documents():
    for path in list(SPEC_DIR.rglob("*.md")) + list(SPEC_DIR.rglob("*.html")) + [
            ROOT / "docs" / "proposals" / "M4_company_risk_profiles.md"]:
        text = path.read_text(encoding="utf-8").lower()
        assert "production" not in text and "scalable" not in text, path


def m4_documents():
    return (list(SPEC_DIR.rglob("*.md")) + list(SPEC_DIR.rglob("*.html"))
            + [ROOT / "docs" / "proposals" / "M4_company_risk_profiles.md"])


def test_no_damaged_characters_in_m4_documents():
    # 29 Nov 2026: a PowerShell 5.1 edit read UTF-8 as Shift-JIS and turned box-drawing
    # characters into CJK text (BUILD_LOG). None may remain. Finding 9: the proposal too.
    for path in m4_documents():
        raw = path.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"byte order mark in {path}"
        assert not re.search(r"[぀-ヿ一-鿿]", raw.decode("utf-8")), path


def test_no_em_dashes_in_m4_documents():
    # AGENTS.md writing style. PR #84 review, finding 9.
    for path in m4_documents():
        assert "—" not in path.read_text(encoding="utf-8"), path


def test_research_records_the_measured_figures_and_the_price_read():
    research = read("specs/003-company-risk-profiles/research.md")
    assert "2,996,341 characters" in research
    assert "publication date 2026-11-25T18:40:41Z" in research
    assert "USD 0.00064 per 1,000 input tokens" in research and "USD 0.00191 per 1,000 output tokens" in research
    assert "19 of 20" in research and "13 of 20" in research
    assert "**Decision: no**" in research          # no new AWS resource


def test_the_mockup_loads_nothing_from_another_host_and_says_it_is_sample_data():
    page = read("specs/003-company-risk-profiles/mockup/index.html")
    # Finding 9: any tag attribute, either quote, CSS url() and @import, fetch() and iframes.
    assert not re.search(r"""(src|href|action)\s*=\s*["']?(https?:)?//""", page)
    assert not re.search(r"""url\(\s*["']?(https?:)?//|@import|fetch\(|<iframe""", page, re.I)
    assert "invented sample data" in page
    assert "not a credit rating, not advice and never a trade recommendation" in page


def test_the_proposal_points_to_the_approved_stage_1():
    proposal = read("docs/proposals/M4_company_risk_profiles.md")
    assert "Stage 1 approved on 29 Nov 2026" in proposal
    assert "about USD 1 to 2" in proposal
    # Finding 8: the replaced sections say so, and the hours match the plan.
    assert "about 26 to 34 hours" in proposal
    for heading in ("## 5. Cost", "## 6. Time estimate"):
        part = proposal[proposal.index(heading):]
        assert "Replaced on 29 Nov 2026" in part.split("\n## ")[0], heading


# PR #84 review fixes, one test per finding.

CONTRACT = SPEC_DIR / "contracts" / "pages.md"


def test_finding_1_the_question_page_moves_to_an_open_path_and_post_ask_stays_guarded():
    contract = CONTRACT.read_text(encoding="utf-8")
    for path in ("`GET /question`", "`GET /companies`", "`GET /company`", "`GET /profiles.json`"):
        assert path in contract, path
    assert "`GET /companies/{ticker}`" not in contract and "`GET /ask`" not in contract
    assert "OPEN_PATHS" in contract and "tests/test_api_access.py" in contract
    assert "`POST /ask`" in contract and "never in `OPEN_PATHS`" in contract
    plan = read("specs/003-company-risk-profiles/plan.md")
    assert "Open paths and page security" in plan


def test_finding_2_the_page_security_header_is_planned_and_the_mockup_has_no_inline_styles():
    plan = read("specs/003-company-risk-profiles/plan.md")
    research = read("specs/003-company-risk-profiles/research.md")
    assert "load_page" in plan and "load_page" in research
    assert "Content-Security-Policy" in research
    page = read("specs/003-company-risk-profiles/mockup/index.html")
    assert not re.search(r"\sstyle\s*=", page)
    assert "No `style=` attribute" in CONTRACT.read_text(encoding="utf-8")


def test_finding_3_judging_words_are_whole_phrases_with_an_allow_list():
    contract = CONTRACT.read_text(encoding="utf-8")
    # PR #96 review, finding 5: the allow list held no banned phrase, so it was dropped.
    assert "whole phrases" in contract and "no allowed list is needed" in contract
    assert '"not a credit rating"' in contract and '"high-risk"' in contract
    assert "allowed list without a reason" not in contract
    assert '"sell"' not in contract and '"safe"' not in contract


def test_finding_4_banks_get_a_not_applicable_status():
    model = read("specs/003-company-risk-profiles/data-model.md")
    assert "`not_applicable`" in model
    assert "not applicable" in read("specs/003-company-risk-profiles/spec.md")
    assert "does not apply" in read("specs/003-company-risk-profiles/mockup/index.html")


def test_finding_5_each_ratio_has_one_formula_and_sign_rule_everywhere():
    research = read("specs/003-company-risk-profiles/research.md")
    page = read("specs/003-company-risk-profiles/mockup/index.html")
    formulas = re.findall(r'formula: "([^"]+)"', page)
    assert len(formulas) == 5
    for f in formulas:
        assert f in research, f
    assert "Net debt zero or negative" in research
    # M4 task 2, 29 Nov 2026: Appendix I was read again, word for word. Interest Paid Cover
    # uses interest paid, Net Debt adds lease liabilities and counts short-term investments as
    # cash. The formulas follow the guidance (this replaces the PR #84 interest-expense rule).
    assert formulas == [
        "(current assets - inventories) / current liabilities",
        "operating profit / revenue",
        "(debt + lease liabilities - cash and short-term investments) / (operating profit + depreciation and amortisation)",
        "operating profit / interest paid",
        "(operating cash flow - capital spending) / (debt + lease liabilities - cash and short-term investments)",
    ]
    for needle in ("[read: GOV.UK guidance note, Appendix I, updated 5 Nov 2026, read again 29 Nov 2026]",
                   "`InterestPaid`, then `InterestPaidNet`", "`OperatingLeaseLiability`", "`FinanceLeaseLiability`",
                   "`ShortTermInvestments`", "Interest paid: 15 of 20", "Purchases of intangible assets: 0 of 20",
                   "deferred consideration", "operating loss"):
        assert needle in research, needle
    assert "operating profit / interest expense" not in research
    assert "`InterestPaidNet` is dropped" not in research
    # PR #89 review: fallbacks for XOM, CVX and five capex reporters, exact counts, the sign
    # rules as the guidance sets them, honest wording and the limits.
    for needle in ("`LongTermDebtAndCapitalLeaseObligations`",
                   "`FinanceLeaseLiability` is not added when `LongTermDebtAndCapitalLeaseObligations` is used",
                   "`PaymentsToAcquireProductiveAssets`",
                   "10 of 20 [tested]: AMD, BA, CAT, COST, INTC, LMT, MSFT, PG, TSLA, WMT",
                   "Operating profit zero or negative: 0.0x, because the guidance counts an operating loss as zero",
                   "Net cash is checked first",
                   "where the XBRL facts allow",
                   "counts an operating loss as zero for the margin too",
                   "depletion", "accretion", "including CVX",
                   # PR #90 review: net debt prefers reported totals, and the counts come from
                   # running src/procrisk/standing.py on the 20 latest 10-Ks.
                   "`DebtCurrent`", "counted once", "only a total that may include non-current securities",
                   "net debt to EBITDA: a value for 8 companies and net cash for 3",
                   "free cash flow to net debt: a value for 12 and net cash for 3"):
        assert needle in research, needle
    assert "about 10 of 20" not in research and "the formulas now follow it" not in research
    assert "property, plant and equipment only" not in research
    log = read("docs/BUILD_LOG_ROWS.md")
    assert "now follow the guidance" not in log
    page = read("specs/003-company-risk-profiles/mockup/index.html")
    assert "counts an operating loss as zero" in page and "Left out of net debt" in page


def test_finding_6_the_overview_has_no_sortable_new_risks_column():
    page = read("specs/003-company-risk-profiles/mockup/index.html")
    assert 'head("newRisks"' not in page and "newRisks" not in page
    spec = read("specs/003-company-risk-profiles/spec.md")
    assert "the number of risks that are new this year" not in spec


def test_finding_7_the_data_model_says_what_the_server_gets():
    model = read("specs/003-company-risk-profiles/data-model.md")
    assert "untouched" not in model
    assert "boot.sh" in model and "empty" in model
    assert "config/sectors.json" in read("specs/003-company-risk-profiles/research.md")
    assert "the Dockerfile is not changed" in read("specs/003-company-risk-profiles/research.md")


def test_finding_8_the_documents_agree():
    spec = read("specs/003-company-risk-profiles/spec.md")
    fr015 = next(l for l in spec.splitlines() if l.startswith("- **FR-015**"))
    assert "dump" in fr015 and "no new database dump" in fr015
    model = read("specs/003-company-risk-profiles/data-model.md")
    changes = next(l for l in model.splitlines() if l.startswith("| risk_changes |"))
    assert "check_passed" in changes
    research = read("specs/003-company-risk-profiles/research.md")
    assert "config/prices.json" in research and "under 0.3%" in research


def test_finding_9_the_plan_hours_add_up():
    plan = read("specs/003-company-risk-profiles/plan.md")
    part = plan[plan.index("## Stage 2 task outline"):plan.index("## Risks")]
    low = high = 0.0
    for line in part.splitlines():
        m = re.match(r"\| \d+ \|.*\| (?:about )?([\d.]+)(?: to ([\d.]+))? \|$", line)
        if m:
            low += float(m.group(1))
            high += float(m.group(2) or m.group(1))
    total = re.search(r"\*\*about ([\d.]+) to ([\d.]+)\*\*", part)
    assert total and (round(low, 1), round(high, 1)) == (float(total.group(1)), float(total.group(2)))


def test_finding_10_mockup_accessibility_and_fidelity():
    page = read("specs/003-company-risk-profiles/mockup/index.html")
    assert page.lstrip().lower().startswith("<!doctype html>")
    assert '<html lang="en">' in page and 'name="viewport"' in page
    assert "aria-sort=" in page
    assert all("aria-sort" not in b for b in re.findall(r"<button[^>]*>", page))   # on the th only
    assert 'tabindex="0"' not in page and 'class="co-link"' in page                # a real link per row
    assert not re.search(r"<summary>[^<]*<h3", page)
    assert "Not found in the filing" in page
    assert "themesFor(" in page          # the year switch changes the themes and quotes


def test_finding_11_the_checklist_does_not_claim_an_unbuilt_outcome():
    checklist = read("specs/003-company-risk-profiles/checklists/requirements.md")
    assert "- [ ] Feature meets measurable outcomes defined in Success Criteria" in checklist


def test_d50_says_who_made_and_who_checked_each_result():
    # The owner's request (29 Nov 2026): a reader must see that the Bedrock model is not the
    # agent that wrote the code, and that a Claude check of Claude's code has a limit.
    d = read("docs/DECISIONS.md")
    d50 = d[d.index("## D50."):]
    assert "DeepSeek V3.2, made by DeepSeek and run on Amazon Bedrock" in d50
    assert "Claude (Anthropic" in d50
    assert "not a fully independent check" in d50
    assert "Yeah, then recording them is fine" in d50
    # The owner's choice for the themes (29 Nov 2026): Claude checks all, the owner the flagged.
    assert '"Claude all, me flagged"' in d50
    assert "a different model family from DeepSeek, so this is not a model checking itself" in d50
    spec = read("specs/003-company-risk-profiles/spec.md")
    sc4 = next(l for l in spec.splitlines() if l.startswith("- **SC-004**"))
    assert "all 40 filings" in sc4 and "every theme it flags" in sc4 and "one company" in sc4
    for path in ("specs/003-company-risk-profiles/plan.md", "specs/003-company-risk-profiles/quickstart.md"):
        assert "all 40 filings" in read(path), path


def test_pr94_review_fixes_keep_the_documents_in_step():
    spec = read("specs/003-company-risk-profiles/spec.md")
    # Finding 1: no line still says the owner alone judges 3 companies' themes.
    assert "for 3 companies chosen by the owner, read the themes" not in spec
    assert "owner review of 3 companies' themes" not in read("specs/003-company-risk-profiles/plan.md")
    # Finding 2: SC-002 says what was done, with the owner's yes.
    sc2 = next(l for l in spec.splitlines() if l.startswith("- **SC-002**"))
    assert "CVX, BA and LMT" in sc2 and "chosen by Claude" in sc2 and "separate Claude checker" in sc2
    assert "hand computation" not in read("specs/003-company-risk-profiles/quickstart.md")
    # Finding 7: whose judgement counts.
    sc4 = next(l for l in spec.splitlines() if l.startswith("- **SC-004**"))
    assert "the owner's judgement counts" in sc4
    d = read("docs/DECISIONS.md")
    d50 = d[d.index("## D50."):]
    # Finding 3: all the limits, and the reports kept.
    assert "wrote the check sheets, chose what to check, started the checkers" in d50
    for name in ("balance-sheet-check.md", "risk-heading-check.md"):
        assert (ROOT / "docs" / "checks" / name).exists(), name
        assert f"docs/checks/{name}" in d50
    # Findings 8 and 9.
    assert "one company it did not flag" not in d50
    assert "[inference: the owner's reading" not in d50 and "[not checked]" in d50
    r = read("specs/003-company-risk-profiles/research.md")
    # Finding 4: neutral, exact, both sides.
    assert "Without this gain, operating profit would be a loss of 5,391" in r
    assert "reach-forward losses of 5,283" in r and "about 5,391" not in r
    assert "look better than its operations performed" not in r
    # Finding 3: how the JPM scores were made.
    assert "the checker's own plain word overlap" in r
    # Finding 5: the page promise has a task.
    plan = read("specs/003-company-risk-profiles/plan.md")
    assert "notes from research R1 next to the figures" in plan
    # Finding 6: the notes reach the limits list.
    limits = r[r.index("Limits, stated on the page:"):r.index("The debt rules are tested")]   # the list only
    assert "capital spending also counts investments and dry holes" in limits
    assert "in notes, not on the face" in limits


def test_d51_records_the_paid_profile_run_and_the_theme_review():
    # Task 5: the run's measured figures and the SC-004 result, the same everywhere.
    d = read("docs/DECISIONS.md")
    d51 = d[d.index("## D51."):]
    for fact in ("20261129_214524", "40 of 40 filings", "566,215 input and 68,720 output tokens", "USD 0.4926",
                 "848 of 948", "295 of 303", '"All as checker says"', "I approve the paid profile run"):
        assert fact in d51, fact
    for path in ("README.md", "specs/003-company-risk-profiles/research.md", "docs/checks/theme-check.md"):
        text = read(path)
        assert "295 of 303" in text and "848 of 948" in text, path
    lines = (ROOT / "docs" / "checks" / "theme-check.jsonl").read_text(encoding="utf-8").splitlines()
    assert len([l for l in lines if l.strip()]) == 303


def test_pr95_review_fixes_the_counts_come_from_the_results_file():
    import json
    from collections import Counter
    rows = [json.loads(l) for l in read("docs/checks/theme-check.jsonl").splitlines() if l.strip()]
    # Finding 4: the verdicts in the file give the 295, 6 and 2.
    assert Counter(r["verdict"] for r in rows) == {"fair": 295, "not_fair": 6, "unsure": 2}
    assert len({r["theme"] for r in rows}) == 303
    # Finding 3: each line names its checker, and the table's rows are those groups.
    md = read("docs/checks/theme-check.md")
    for n in range(1, 9):
        group = [r for r in rows if r["checker"] == n]
        c = Counter(r["verdict"] for r in group)
        row = f"| {n} | "
        line = next(l for l in md.splitlines() if l.startswith(row))
        cells = [x.strip() for x in line.strip("|").split("|")]
        assert cells[2:] == [str(len(group)), str(c["fair"]), str(c["not_fair"]), str(c["unsure"])], line
    assert "punctuation adjusted" in md          # finding 5
    # Finding 1: the failed quotes measured ignoring case.
    r3 = read("specs/003-company-risk-profiles/research.md")
    assert "76 match for 80% or more" in r3 and "9 match for less than 40%" in r3
    assert "41 match for less than 40%" not in r3
    d = read("docs/DECISIONS.md")
    d51 = d[d.index("## D51."):]
    assert "about 9" in d51 and "41 failed theme quotes" not in d51
    # Finding 2: the owner's review has its own source.
    assert "[the owner's words in chat, 29 Nov 2026]" in d51
    assert "measured case-sensitive" in read("docs/BUILD_LOG_ROWS.md")


def test_research_records_the_two_checker_results_and_their_notes():
    r = read("specs/003-company-risk-profiles/research.md")
    assert "All 37 inputs (10 for CVX, 14 for BA, 13 for LMT) match" in r
    assert "BA's operating profit (4,281) includes a one-time gain of 9,672" in r
    assert "checked by a separate Claude checker" in r
    assert "the Spirit topic continues" in r
    assert "The owner checks 3 companies against their printed balance sheets in task 2 part 2" not in r
