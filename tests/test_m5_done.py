"""The sixth release (631a98a) puts the AI router on the live demo, and the M5 done audit (D72, task S12).

The owner set the image tag and started the server. Claude checked the live site from the laptop.
The owner also showed AWS's cost page for December 2026, which is checked against the run logs.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FULL = "631a98ae1700725309ba22c9561a10cfffd1fc75"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def d72():
    text = read("docs/DECISIONS.md")
    start = text.index("## D72.")
    nxt = text.find("\n## D", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def section(text, heading):
    start = text.index(heading)
    nxt = text.find("\n## ", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def test_the_release_is_recorded():
    text = d72()
    for part in (FULL, "1ff9c0e", "D58", "push-image", "11 files", "880 lines added and 74 removed",
                 '"Server started, check /version"', "[the owner's words in chat]"):
        assert part in text, part


def test_only_what_the_owner_reported_is_claimed():
    # The owner did not say they read the diff or saw the image in ECR, so the record must not claim it.
    text = d72()
    assert "read the whole diff" not in text and "I see the image tag in ECR" not in text
    assert "not reported" in text


def test_the_live_checks_are_recorded():
    text = d72()
    for part in ("started_at", "2026-12-01T20:38:13+00:00", "07:38:13 in Sydney", "11,336",
                 "3: an AI model picks a search path (some search each filing)", "[tested"):
        assert part in text, part
    assert "NRestarts" in text and "not checked" in text


def test_the_aws_cost_page_is_checked_against_the_logs():
    text = d72()
    # The done audit found that one total mixed log and budget figures, so both counts are given.
    for part in ("[seen in a screenshot]", "Bedrock", "USD 1.91", "about USD 1.90", "about USD 1.92", "USD 12.38",
                 "USD 0.50", "USD 111.64"):
        assert part in text, part
    # The forecast is AWS's figure, not a new monthly estimate.
    assert "forecast" in text and "[inference]" in text


def test_the_m5_hours_are_counted():
    text = d72()
    assert "08:43" in text and "approved 24 hours" in text and "[tested: git" in text


def test_m5_is_recorded_as_complete():
    assert "M5 was completed on 2 Dec 2026 (docs/DECISIONS.md D72)" in read("AGENTS.md")
    m5 = next(l for l in read("docs/STATUS.md").splitlines() if l.startswith("Milestone 5"))
    assert "is complete (D72)" in m5 and "Left: the owner's release" not in m5
    row = next(l for l in read("docs/STATUS.md").splitlines() if l.startswith("| M5: release |"))
    assert "631a98a" in row and "D72" in row


def test_the_readme_no_longer_says_the_release_is_open():
    readme = read("README.md")
    assert "until its next release" not in section(readme, "For visitors: try the live demo")
    status = section(readme, "## Status")
    assert "the release of the AI router" not in status
    assert "live since 2 Dec 2026" in status


# ---- PR #139 review fixes ----

def test_review_1_every_success_criterion_is_reported():
    text = d72()
    for sc in ("SC-001", "SC-002", "SC-003", "SC-004", "SC-005", "SC-006", "SC-007"):
        assert sc in text, sc
    for part in ("43 of 48", "27 of 48", "all 50", "tests/test_ai_router.py", "0.80 seconds",
                 "USD 0.000592", "under USD 3", "one console session"):
        assert part in text, part
    m5 = next(l for l in read("docs/STATUS.md").splitlines() if l.startswith("Milestone 5"))
    for sc in ("SC-004", "SC-006", "SC-007"):
        assert sc in m5, sc


def test_review_2_the_totals_name_their_sources_and_add_up():
    text = d72()
    assert "by the logs only" not in text and "no budget figures" in text
    start = text.index("Their records give these figures")
    bullets = [l for l in text[start:text.index("\n\n", text.index("\n- ", start))].splitlines()
               if l.startswith("- ")]
    assert len(bullets) == 5
    records, budgets = 0.0, 0.0
    for line in bullets:
        main, _, budget = line.partition("The run budget counted")
        figures = [float(x) for x in re.findall(r"USD ([0-9.]+[0-9])", main)]
        records += sum(figures)
        if budget:
            figures[0] = float(re.search(r"USD ([0-9.]+[0-9])", budget).group(1))
        budgets += sum(figures)
    assert f"about USD {records:.2f}" in text and f"{records:.2f}" == "1.90"
    assert f"about USD {budgets:.2f}" in text and f"{budgets:.2f}" == "1.92"
    screen = text[text.index("It lists Bedrock"):text.index("for the month.")]
    parts = [float(x) for x in re.findall(r"USD ([0-9.]+[0-9])", screen)]
    assert round(sum(parts[:-1]), 2) == parts[-1] == 2.49


def test_review_3_and_4_the_hours_are_pinned():
    text = d72()
    assert "07:54" not in text
    for part in ("02:21", "02:31", "17.8 hours", "1.4 hours", "16.4", "08:09",
                 "about 1 to 1.5 hours", "about 17.5 to 19 hours"):
        assert part in text, part


def test_review_4_the_forecast_sentence_has_its_own_tag():
    text = d72()
    sentence = next(s for s in re.split(r"(?<=\.) ", text) if "likely projects" in s)
    assert "[inference]" in sentence


def test_review_5_the_audit_counts_are_tagged():
    assert "[reported by the audit agent, not in a committed file]" in d72()


def test_review_6_small_wording():
    text = d72()
    assert "for the first part" not in text and "for the first run" in text
    row = next(l for l in read("docs/STATUS.md").splitlines() if l.startswith("| M5: release |"))
    assert "has been live since 2 Dec 2026" in row


def test_review_7_completion_closes_the_m5_rules():
    rules = read("AGENTS.md")
    done = rules.index("M5 was completed on 2 Dec 2026")
    assert rules.index("The blocks for the new sealed set") < done < rules.index("M6 (Level 3 search")
