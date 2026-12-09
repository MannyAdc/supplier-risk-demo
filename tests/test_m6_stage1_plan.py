"""M6 stage 1: the analysis, spec, plan and price check agree with their sources (specs/005-level3-search/)."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "specs/005-level3-search"


def read(name):
    return (D / name).read_text(encoding="utf-8")


def test_the_analysis_figures_match_the_saved_script_output():
    out = read("analysis/loss_analysis.out.txt")
    analysis = read("analysis.md")
    for stage, label in (("judged yes", "Judged yes (found)"),
                         ("not retrieved (research ran)", "Not retrieved, although the second search ran"),
                         ("not retrieved (no research)", "Not retrieved, and the second search did not run (call cap)"),
                         ("filing not searched", "Filing not searched (the route covered one year only)"),
                         ("retrieved, judged no", "Retrieved, but the judge said no")):
        n = re.search(rf"  {re.escape(stage)}: (\d+)", out).group(1)
        assert f"| {label} | {n} |" in analysis, stage
    sim = read("analysis/term_search_sim.out.txt")
    m = re.search(r"found by exact term search: (\d+) of (\d+) missed filings; hits per filing: min \d+, median (\d+), max (\d+)", sim)
    assert f"in {m.group(1)} of {m.group(2)}" in analysis and f"median of {m.group(3)}" in analysis
    assert f"at most {m.group(4)}" in analysis
    # PR #138 review, finding 4: only the real search misses, which the loss analysis lists.
    cases = json.loads(read("analysis/loss_cases.json"))
    misses = [c for c in cases if c["stage"].startswith("not retrieved")]
    assert int(m.group(2)) == len(misses) == 18
    # Finding 3: the rank under the cap of 4.
    cap = re.search(r"evidence chunk within the first 4: (\d+) of (\d+)", sim)
    assert f"{cap.group(1)} of {cap.group(2)} within the cap of 4" in analysis
    # Finding 5: the call cap stopped the second search for these filings only.
    stopped = sum(c["stage"] == "not retrieved (no research)" for c in cases)
    assert f"stopped the second search for {stopped} of them" in analysis
    assert "did not run for every filing" not in analysis


def test_pr138_review_the_success_rules_are_fair():
    spec = read("spec.md")
    # Finding 1: the term search is judged on the kinds both versions can answer.
    sc1 = next(line for line in spec.splitlines() if line.startswith("- **SC-001**"))
    assert "the three kinds both versions can answer" in sc1
    sc2 = next(line for line in spec.splitlines() if line.startswith("- **SC-002**"))
    assert "against Level 2" in sc2 and "many companies over two years" in sc2
    # Finding 2: a rate per searched evidence filing, not a share of all losses.
    sc5 = next(line for line in spec.splitlines() if line.startswith("- **SC-005**"))
    assert "per searched evidence filing" in sc5


def test_pr138_review_plan_fixes():
    plan, check, spec = read("plan.md"), read("price-check.md"), read("spec.md")
    assert "cheaper than the agent teams" in plan                                     # finding 8
    assert "the agent teams" in plan and "agentic RAG" in plan
    assert "`mention_query` is removed" in plan                                       # finding 10
    assert "must not read `analysis.md`" in plan                                      # finding 12
    assert "up to 40 filings" not in (plan + check + spec).replace("40 filings for", "")  # finding 6
    for n in ("34 filings", "26 filings", "40 filings for"):
        assert n in check, n
    assert "about USD 0.05 to 0.4" not in plan                                        # finding 9
    assert "whole-word" in plan and "websearch_to_tsquery" in plan                    # finding 3


def test_pr138_review_the_spec_background_matches_the_analysis():
    # Finding 11.
    out, spec = read("analysis/loss_analysis.out.txt"), read("spec.md")
    for stage, words in (("not retrieved (research ran)", None), ("filing not searched", "were never searched"),
                         ("retrieved, judged no", "judge said no")):
        n = int(re.search(rf"  {re.escape(stage)}: (\d+)", out).group(1))
        if words:
            assert f"{n} filings" in spec or f"In {n} filings" in spec, stage
    lost = sum(int(v) for k, v in re.findall(r"  (not retrieved[^:]*): (\d+)", out))
    assert f"in {lost} filings" in spec


def test_pr138_review_the_price_arithmetic():
    # Finding 11: the price check's sums.
    check = read("price-check.md")
    m6 = 12 * 0.07 + 12 * 0.12 + 12 * 0.01 + 12 * 0.0034
    harm = 18 * 0.07 + 16 * 0.01 + 14 * 0.0034
    assert round(m6, 1) == 2.4 and f"about USD {round(m6, 1)}" in check
    assert round(harm, 1) == 1.5 and f"about USD {round(harm, 1)}" in check


def test_the_plan_lists_the_owner_decisions_first():
    plan = read("plan.md")
    assert plan.index("## Decisions for the owner") < plan.index("## Summary")
    rows = [line for line in plan.split("## Decisions for the owner")[1].split("\n## ")[0].splitlines()
            if re.match(r"\| \d+ \|", line)]
    assert len(rows) == 7   # PR #138 review, finding 7: companies that hold only one of the years


def test_the_task_hours_add_up():
    plan = read("plan.md")
    hours = [float(h) for h in re.findall(r"^\| T\d+ \| .* \| ([\d.]+) \|$", plan, re.M)]
    assert len(hours) == 13
    assert f"The rows add up to {sum(hours):g} hours" in plan


def test_the_price_matches_the_price_file():
    price = json.loads((ROOT / "config/prices.json").read_text(encoding="utf-8"))["models"]["deepseek.v3.2"]
    check = read("price-check.md")
    assert f"USD {price['input_per_million']} per 1M tokens" in check
    assert f"USD {price['output_per_million']} per 1M tokens" in check
    assert "[read, 2 Dec 2026" in check


def test_the_spec_names_its_success_criteria_and_the_owner_approval():
    spec = read("spec.md")
    assert '"Yes, approve M6 stage 1"' in spec
    for sc in ("SC-001", "SC-002", "SC-003", "SC-004", "SC-005"):
        assert f"**{sc}**" in spec, sc


def test_no_file_holds_a_user_folder_path():
    for p in D.rglob("*"):
        if p.is_file():
            assert not re.search(r"[A-Za-z]:\\\\?Users", p.read_text(encoding="utf-8")), p.name
