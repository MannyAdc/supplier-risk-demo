"""M6 task T9: the development run's record matches its logs (D84). Free: reads committed logs only."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "eval" / "runs"
DEV = "20261202_2308_level4_deepseek.v3.2.jsonl"
NEW = "20261202_2310_level4_deepseek.v3.2_questions_m6_dev.jsonl"


def log(name):
    return [json.loads(line) for line in (RUNS / name).read_text(encoding="utf-8").splitlines() if line.strip()]


def test_the_two_logs_hold_the_questions_with_no_failure():
    assert [r["qid"] for r in log(DEV)] == ["A-emp-AAPL", "B-ni-AAPL", "D-tsmc", "D-ira",
                                            "R-mention-INTC-intel-14a", "R-mention-JNJ-the-separation-of-its-or"]
    assert [r["qid"] for r in log(NEW)] == ["DEV6-B-01", "DEV6-B-02"]
    assert all(r["level"] == 4 and not r["failed"] and not r.get("fallback") for r in log(DEV) + log(NEW))


def d84_text() -> str:
    """D84 only, up to the next decision (PR #154 review, finding 7)."""
    return (ROOT / "docs" / "DECISIONS.md").read_text(encoding="utf-8").split("## D84.")[1].split("\n## D")[0]


def test_d84_names_its_sources_and_tags_its_inference():
    # PR #154 review, findings 1 to 5
    d84 = d84_text()
    for needle in ("R-mention-INTC-intel-14a", "R-mention-JNJ-the-separation-of-its-or", "Risk Factors (Item 1A)",
                   "[inference]", "not in a committed file", "Embedded 4 vectors, 138 tokens, USD 0.000004.",
                   "spent USD 0.1207", "spent USD 0.1434", "1 term quoted, 1 term missing", "102 judge calls",
                   "30 chunks", "27", "4 in each"):
        assert needle in d84, needle


def test_d84_gives_the_figures_of_the_logs():
    d84 = d84_text()
    for name in (DEV, NEW):
        rows = log(name)
        assert f"{sum(r['calls'] for r in rows)} model calls" in d84, name
        assert f"USD {sum(r['cost_usd'] for r in rows):.4f}" in d84, name
    longest = max(log(NEW), key=lambda r: r["seconds"])
    assert longest["qid"] == "DEV6-B-02" and f"{longest['seconds']} seconds" in d84
    assert f"{longest['calls']} calls" in d84 and f"USD {longest['cost_usd']:.4f}" in d84
    paths = {r["qid"]: r["path"] for r in log(DEV) + log(NEW)}
    assert paths["DEV6-B-01"] == paths["DEV6-B-02"] == "many_two_years"
    for needle in ("decides nothing", "Risk Factors", "no code change", "not a measurement", "D83"):
        assert needle in d84, needle


def test_the_router_named_section_names_as_words_on_the_two_year_questions():
    # Recorded in D84 for the miss review in T11, not fixed in T9 (measurement rules, section 1).
    for r in log(DEV):
        if r["path"] == "two_years":
            assert {"Risk Factors", "Item 1A"} <= set(r["terms"])
