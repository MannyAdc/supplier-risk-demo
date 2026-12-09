"""The M3 "done" audit (task T023, PR #83): each stale or wrong text it found stays fixed.

The audit read every M3 figure and claim against its source on 28 Nov 2026. Findings 7, 18 (the
README part) and 20 are fixed in PR #81 (tests/test_readme_visitors.py), so T023 stays open until
PR #81 is merged.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "specs" / "002-aws-deploy"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def entry(text, name):
    start = text.index(f"## {name}.")
    end = text.find("\n## D", start + 1)
    return text[start:end if end != -1 else len(text)]


PLAN = read("specs/002-aws-deploy/plan.md")
RESEARCH = read("specs/002-aws-deploy/research.md")
TASKS = read("specs/002-aws-deploy/tasks.md")
DECISIONS = read("docs/DECISIONS.md")
BUILD_LOG = read("docs/BUILD_LOG_ROWS.md")


def test_finding_1_and_2_the_plan_uses_todays_figures():
    assert "about USD 10.50" not in PLAN and "The total month is then about USD 10.15" in PLAN
    assert "about USD 94" not in PLAN and "Six months at the expected use" not in PLAN
    assert "USD 115.65" in PLAN and "15 Apr 2027" in PLAN


def test_finding_3_the_task_hours_add_up():
    assert "22.2 hours" in TASKS and "3.2 hours for the owner-led steps" in TASKS


def test_finding_4_r4_shows_the_trust_subject_the_template_uses():
    assert "`repo:<owner>/proc-risk-assess-demo:ref:refs/heads/main`" not in RESEARCH
    assert "@<owner id>/proc-risk-assess-demo@<repository id>:ref:refs/heads/main" in RESEARCH


def test_finding_5_the_stop_is_a_separate_unit_not_boot_sh():
    for text in (RESEARCH, PLAN):
        assert "FIRST schedules the 4-hour stop" not in text
        assert "the **first** thing the boot script does" not in text
        assert "boot.sh schedules the stop first" not in text
    assert "procrisk-stop.service" in RESEARCH and "D37" in RESEARCH


def test_finding_6_owner_steps_have_a_switch_on_and_off_section():
    steps = read("deploy/OWNER_STEPS.md")
    assert "## Switch on and off\n" in steps   # heading reworded 29 Nov 2026 (owner)
    part = steps[steps.index("## Switch on and off\n"):]
    for needle in ('"Start instance"', '"Stop instance"', "4 hours", "(from memory)"):
        assert needle in part, needle


def test_finding_8_and_15_the_missed_mistakes_are_logged():
    for needle in ("about USD 0.14 at most", "`cf-templates-`",
                   "I acknowledge that this template may create IAM resources"):
        assert needle in BUILD_LOG, needle
    # Finding 15: one correction row for the three git times, the old rows untouched.
    assert "00:57 (git 10be811)" in BUILD_LOG and "03:01 (git ee6597c)" in BUILD_LOG
    assert "08:10 (git bf5624a)" in BUILD_LOG


def test_finding_9_10_11_12_stale_open_points_point_to_their_answers():
    assert "Settled in D46" in PLAN and "Settled in D46" in read("specs/002-aws-deploy/price-gate.md")
    assert "Settled in D46" in read("deploy/DOMAIN_STEPS.md")
    assert "The arm64 one is not measured" not in PLAN and "100.46 MB" in PLAN
    assert "The arm64 image is not measured yet" not in RESEARCH and "100.46 MB" in RESEARCH
    assert "Auto renew would also charge USD 11.81 again" not in RESEARCH
    assert "advisory lock" in RESEARCH


def test_finding_13_and_14_older_decisions_carry_later_pointers():
    d35, d36, d37 = (entry(DECISIONS, n) for n in ("D35", "D36", "D37"))
    assert d35.count("Later (D47") >= 2 and "Later (security review 2, finding 3)" in d35
    assert "13 tests" not in d36 or "Later:" in d36
    assert "Later (D47" in d37


def test_finding_16_17_19_tasks_and_specs_are_current():
    header = TASKS[:TASKS.index("\n## ")]
    assert "about 47.5 hours" in header
    t020 = next(l for l in TASKS.splitlines() if re.match(r"- \[[ x]\] T020 ", l))
    assert "(about 1.5 h, raised from 1 h" in t020
    assert "The second pause began" not in TASKS
    t015 = next(l for l in TASKS.splitlines() if re.match(r"- \[[ x]\] T015 ", l))
    assert "(not yet confirmed)" not in t015
    gate = read("specs/002-aws-deploy/price-gate.md")
    assert "All reads were made on 26 Nov 2026." not in gate
    assert "**Status**: Draft" not in read("specs/002-aws-deploy/spec.md")


def test_finding_18_the_usd_10_alert_is_recorded():
    d47 = entry(DECISIONS, "D47")
    assert "My Monthly Cost Budget" in d47 and "24 Nov 2026" in d47


def test_finding_21_the_template_bucket_is_priced():
    assert "cf-templates-" in read("specs/002-aws-deploy/price-gate.md")


def test_the_pr_83_review_fixes():
    steps = read("deploy/OWNER_STEPS.md")
    part = steps[steps.index("## Switch on and off\n"):]
    # Findings 5 and 7: the intro says which steps were used, and tags the 4-hour claim.
    assert "These are the steps used at T020" not in part
    assert "Steps 36 to 39 were used at T020" in part and "seen working once" in part
    numbered = [l for l in part.splitlines() if re.match(r"^\d+\. ", l)]
    start = next(l for l in numbered if '"Start instance"' in l)
    assert '"Instances"' not in start                      # finding 6: split into small steps
    code = next(l for l in numbered if "access-code" in l)
    assert '"Systems Manager"' in code and '"Show"** (from the guide' in code   # finding 4
    assert "[inference]" in next(l for l in numbered if '"starting"' in l)     # finding 7
    assert "does not depend on the boot script" in RESEARCH                     # finding 2
    assert "the start script exits cleanly when no image tag is chosen" in PLAN  # finding 3
    gate = read("specs/002-aws-deploy/price-gate.md")
    assert "(read 26 Nov 2026)" not in gate.splitlines()[0] and "D46 records" in gate   # finding 8
    assert BUILD_LOG.count("(session transcript time") == 3                      # finding 9
    d35, d36 = entry(DECISIONS, "D35"), entry(DECISIONS, "D36")
    assert "Later (D47): the first push worked" in d35 and "Later (D39)" in d35  # finding 11
    assert "Later (D47): deployed on 28 Nov 2026" in d35 and "Later (D38" in d36
    assert "Later: 17 after the PR #63 review fixes" in d36                    # finding 12
    assert "at Levels 0 to 2" in RESEARCH                                         # finding 14
    assert "all tasks done (D57)" in read("specs/002-aws-deploy/spec.md")    # finding 15, M3 closed 30 Nov
    assert "T021 (in PR #81)" in TASKS
    assert "| 2 (one with an action) |" in PLAN                                  # finding 16


def test_the_owner_saw_the_instance_stopped():
    stop = next(l for l in entry(DECISIONS, "D47").splitlines() if l.startswith("- **4-hour stop"))
    assert '"Stopped"' in stop and "[tested by the owner, seen in a screenshot" in stop
    assert "[inference] until" not in stop
