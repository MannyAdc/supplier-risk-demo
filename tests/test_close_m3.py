"""M3 closes (30 Nov 2026, D57): the measured cost of one period, and the last three tasks.

The owner read Cost Explorer for 28 Nov 2026 (UTC), daily, by service, with credits excluded:
USD 0.72 before credits [tested by the owner, seen in a screenshot]. That was the last open item of
T020. T022 (the README's measured cost line) and T023 (the done audit, run again in D55) close with it.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def d57():
    text = read("docs/DECISIONS.md")
    start = text.index("## D57.")
    nxt = text.find("\n## D", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def test_the_measured_cost_is_recorded_by_service():
    text = d57()
    for part in ("USD 0.72", "Route 53", "USD 0.50", "VPC", "USD 0.10", "Bedrock", "USD 0.07", "EC2-Other",
                 "USD 0.04", "credits excluded", "[tested by the owner, seen in a screenshot]"):
        assert part in text, part
    assert "[inference" in text   # the missing server-time line is a guess, not checked


def test_the_last_m3_tasks_are_ticked():
    tasks = read("specs/002-aws-deploy/tasks.md").splitlines()
    for task in ("T020", "T022", "T023"):
        line = next(l for l in tasks if l.startswith(f"- [") and f"] {task} " in l[:12])
        assert line.startswith(f"- [x] {task}") and "D57" in line, task
    assert "all tasks done (D57)" in read("specs/002-aws-deploy/spec.md")


def test_the_readme_and_status_give_the_measured_day():
    # Since 5 Dec 2026 the README gives the monthly estimate only, and the measured day is in docs/LIVE_DEMO.md (the owner).
    readme = read("README.md")
    assert "docs/LIVE_DEMO.md" in readme and "one cost reading" not in readme
    status = read("docs/STATUS.md")
    assert "Still open: the cost of the 28 Nov period" not in status and "D57" in status
    assert "USD 0.72" in read("docs/LIVE_DEMO.md")


# ---- PR #106 review fixes ----

def test_review_1_and_8_the_server_time_cannot_be_in_others():
    text = d57()
    assert 'inside "Others"' not in text
    # 4 hours at USD 0.0212 (plan.md) cannot fit in the USD 0.01 "Others" line.
    assert round(4 * 0.0212, 3) == 0.085 > 0.01
    assert "USD 0.32" in text and "USD 0.22" in text
    assert round(0.12 + 0.051 + 0.085 + 0.065, 2) == 0.32 and round(0.72 - 0.50, 2) == 0.22


def test_review_2_the_readme_says_the_day_is_still_an_estimate():
    line = next(l for l in read("docs/LIVE_DEMO.md").splitlines() if "USD 0.72 before credits" in l)
    assert "(UTC)" in line and "marked the day as estimated" in line and "No line for server time showed" in line
    assert "from the read prices" in line
    assert "an estimate from the price list" in read("README.md")


def test_review_3_the_review_is_reported_after_it_ran():
    tasks = read("specs/002-aws-deploy/tasks.md")
    for text in (tasks, d57()):
        assert "were checked by the fresh review of its pull request" not in text
        assert "PR #106 review" in text and "9 findings" in text


def test_review_4_t020_is_a_first_reading():
    t020 = next(l for l in read("specs/002-aws-deploy/tasks.md").splitlines() if l.startswith("- [x] T020"))
    assert "a first reading, marked estimated by Cost Explorer" in t020
    assert "re-read" in read("docs/STATUS.md")


def test_review_5_live_demo_compares_the_two_figures():
    assert "Without the monthly zone fee, USD 0.22" in read("docs/LIVE_DEMO.md")


def test_review_9_the_hours_keep_their_precision():
    text = d57()
    assert "48.32" not in text and "about 48.3 hours" in text


def test_the_two_mistakes_are_logged():
    log = read("docs/BUILD_LOG_ROWS.md")
    assert log.count("PR #106") >= 2
