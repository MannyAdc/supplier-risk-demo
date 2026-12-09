"""The M3 cost figures agree across the spec files (PR #66 review).

The cost table in specs/002-aws-deploy/plan.md is the source. Its totals are repeated in the plan's
summary, in tasks.md, in spec.md (FR-007) and in research.md (R8). When the table changes, every
copy must change with it, or a reader gets an old number.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "specs" / "002-aws-deploy"
PLAN = (SPECS / "plan.md").read_text(encoding="utf-8")
SPEC = (SPECS / "spec.md").read_text(encoding="utf-8")
RESEARCH = (SPECS / "research.md").read_text(encoding="utf-8")
TASKS = (SPECS / "tasks.md").read_text(encoding="utf-8")


def table_total():
    """The (low, high) USD and AUD totals from the cost table's Total row."""
    row = next(l for l in PLAN.splitlines() if l.startswith("| **Total**"))
    usd = re.search(r"\*\*about ([\d.]+) to ([\d.]+)\*\*", row).groups()
    aud = re.search(r"AUD ([\d.]+) to ([\d.]+)", row).groups()
    return usd, aud


def worst_normal_month():
    """The worst normal month in USD, from the plan's notes under the table."""
    return re.search(r"So about USD ([\d.]+) at most", PLAN).group(1)


def test_the_plan_summary_repeats_the_table_total():
    (lo, hi), (aud_lo, aud_hi) = table_total()
    assert f"about USD {lo} to {hi} a month (about AUD {aud_lo} to {aud_hi})" in PLAN


def test_tasks_repeat_the_table_total():
    (lo, hi), _ = table_total()
    assert f"about USD {lo} to {hi} a month" in TASKS


def test_the_worst_normal_month_is_the_same_everywhere():
    worst = worst_normal_month()
    assert f"about USD {worst})" in SPEC   # FR-007, the Budget stop action's margin
    assert f"worst normal month with all limits working is about USD {worst}" in RESEARCH   # R8


def test_the_table_total_is_the_sum_of_its_rows():
    # T016 changed the domain row, so the total is now checked against the rows themselves.
    lines = PLAN[PLAN.index("| Item | Unit price |"):].splitlines()
    lo = hi = 0.0
    for line in lines[2:]:
        if line.startswith("| **Total**"):
            break
        cell = line.split("|")[4].strip()
        a, _, b = cell.partition(" to ")
        lo += float(a)
        hi += float(b or a)
    (t_lo, t_hi), _ = table_total()
    # The total says "about": the sum of the rounded rows, rounded to the nearest 0.05
    # (PR #67 review: a fixed tolerance would break as rows are added).
    assert (f"{round(lo * 20) / 20:.2f}", f"{round(hi * 20) / 20:.2f}") == (t_lo, t_hi), (lo, hi)


def test_the_domain_is_the_porkbun_price_and_not_on_the_aws_bill():
    # T016 (D39): the domain is bought at Porkbun, so the AWS Budget never sees it, and there is
    # no "domain month" above the USD 12 stop any more.
    row = next(l for l in PLAN.splitlines() if l.startswith("| Domain name"))
    assert "11.81 per year" in row and "Porkbun" in row and "| 0.98 |" in row
    assert "Domain purchase or renewal month" not in PLAN
    model = (SPECS / "data-model.md").read_text(encoding="utf-8")
    for text in (PLAN, SPEC, RESEARCH, TASKS, model):
        # "USD 16.00" stays in the price gate's Route 53 list, so only "USD 16" alone is refused
        # (PR #67 review: tasks.md T018 still opened with it).
        assert not re.search(r"USD 16([^.\d]|$)", text)
        assert "leaving out domain registration" not in text
        assert "leaving out the once-a-year domain charge" not in text


def test_no_size_is_still_called_unmeasured_after_t015():
    # The dump and the image were measured in T015 (D38). The arm64 image is named as not measured
    # on purpose, so only the older wording is refused.
    for text in (PLAN, RESEARCH):
        assert "Size not measured" not in text
        assert "size not measured" not in text
