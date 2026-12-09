"""The final "done" audit of M4 (task 10) and M3 (T023), 30 Nov 2026: each finding stays fixed.

A fresh read-only auditor checked about 260 figures and claims in the Markdown files against the
results files, the snapshot, the check files and the code. About 245 were right. These tests pin
the fixes of its 11 findings. D55 is the closing record.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def d55():
    text = read("docs/DECISIONS.md")
    start = text.index("## D55.")
    nxt = text.find("\n## D", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def test_finding_1_m3_closure_is_recorded_in_status():
    # T020, T022 and T023 closed on 30 Nov 2026 (D57), so STATUS names D57 for M3.
    status = read("docs/STATUS.md")
    assert "D57" in status


def test_finding_2_and_3_the_closing_record_gives_every_success_criterion_and_the_hours():
    text = d55()
    for sc in ("SC-001", "SC-002", "SC-003", "SC-004", "SC-005", "SC-006", "SC-007"):
        assert sc in text, sc
    assert "USD 0.4926" in text and "USD 0.82" in text          # SC-007
    assert "19.3 hours" in text and "13:41 on 29 Nov 2026" in text and "23:32" in text and "08:04" in text
    assert "about 260" in text and "about 245" in text


def test_finding_4_the_budgets_readings_have_a_source():
    text = d55()
    assert "USD 4.48" in text and "[tested by the owner, seen in a screenshot]" in text
    assert "counts cost before credits" in text
    assert "counts cost before credits (D55)" in read("docs/STATUS.md")
    assert "[tested by the owner, seen in a screenshot, D55]" in read("docs/LIVE_DEMO.md")


def test_finding_5_the_security_reviews_are_dated_before_the_m4_pages():
    readme = read("README.md")
    limits = readme[readme.index("\n## Limits"):readme.index("\n## ", readme.index("\n## Limits") + 1)]
    # Security review 3 (30 Nov 2026) then covered the company pages, so the README names three.
    assert "docs/security/review-2.md" in limits and "docs/security/review-3.md" in limits
    assert "code reviews only" not in limits


def test_finding_6_the_risk_row_names_its_two_kinds():
    # Since 5 Dec 2026 the per-type table of the 50 questions is in docs/EVALUATION.md only (the owner: details go to docs/).
    assert "Type R (12 two-year questions and 2 reading questions)" in read("docs/EVALUATION.md")
    seal = json.loads(read("eval/test_set_seal.json"))
    assert "r_reading_questions" in json.dumps(seal)


def test_finding_7_the_plan_points_to_the_corrected_total():
    assert "corrected in `docs/DECISIONS.md`, D49" in read("specs/003-company-risk-profiles/plan.md")


def test_finding_8_the_profiles_were_checked_on_two_days():
    for path in ("README.md", "docs/LIMITS.md"):
        assert "checked on 29 and 30 Nov 2026" in read(path), path


def test_finding_9_claude_read_only_the_roles_whose_quote_passed():
    assert "every supplier or customer role whose quote passed" in read("docs/HOW_IT_WORKS.md")


def test_finding_10_the_boeing_heading_counts_are_explained():
    research = read("specs/003-company-risk-profiles/research.md")
    assert "26 and 24" in research and "35" in research and "lead-ins" in research
    snap = json.loads(read("src/procrisk/static/profiles.json"))
    ba = next(c for c in snap["companies"] if c["ticker"] == "BA")["risk_changes"]
    assert (ba["total"], ba["unchanged"], len(ba["removed"])) == (35, 27, 2)


# ---- PR #103 review fixes ----

def test_review_1_the_budgets_readings_name_their_pages_and_source():
    text = d55()
    assert "Billing home page" in text and "D46" in text and "Claude's session notes" in text


def test_review_2_sc006_is_listed_as_judged_not_measured():
    assert "SC-006" in read("docs/STATUS.md") and "judged" in read("docs/STATUS.md")


def test_review_3_the_hours_tags_each_part():
    text = d55()
    hours = text[text.index("**M4 hours.**"):text.index("**The Budgets readings.**")]
    assert "about 0.25 hours" in hours and "[inference]" in hours
    assert "Claude's clock notes" in hours and "T023" in hours


def test_review_4_to_9_the_smaller_points():
    text = d55()
    assert "the USD 3 run cap the owner approved with the run (D51)" in text                  # 4
    assert "tests/test_standing.py" in text                                                    # 5
    research = read("specs/003-company-risk-profiles/research.md")
    bullet = next(l for l in research.splitlines() if "The heading counts differ" in l)
    assert "6 reworded" in bullet and "[inference]" in bullet                                  # 6
    assert "needs the paid run first" in read("docs/RUN.md")                                   # 7
    assert "after the next release" in text                                                    # 8
    assert "some findings cover more than one claim" in text                                   # 9


def test_review_10_the_figures_are_computed():
    seal = json.loads(read("eval/test_set_seal.json"))
    assert seal["r_reading_questions"] == 2 and sum(seal["r_mention_answers"].values()) == 12
    below = 1 - 0.4926 / 0.82
    assert 0 < below < 0.5 and round(below * 100) == 40      # SC-007: 40% below, within 50%


def test_finding_11_small_figures_and_the_run_page():
    research = read("specs/003-company-risk-profiles/research.md")
    assert "1,634,729" in research and "chunks table" in research
    assert "rounded down from" in read("specs/003-company-risk-profiles/spec.md")
    run = read("docs/RUN.md")
    for script in ("build_ratios.py", "build_risk_changes.py", "build_profiles.py", "build_snapshot.py"):
        assert script in run, script
    assert re.search(r"the question page \(`/question`\)", run)
