"""Level 3's path is chosen by fixed wording, and the docs say so (owner, 1 Dec 2026, PR #113).

The owner read the README and asked whether the "fixed rules" mean that only questions worded like
the test questions reach Level 3's special path. They do: the router (src/procrisk/agent/router.py,
a frozen file) matches two text patterns. Every type D and two-year test question took the
per-filing path (eval/results/level3_test_run_2026-11-25.txt). AGENTS.md rule 8: state real
limits in the README. An AI router is planned.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from procrisk.agent.router import route  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
EVALUATION_OLDER = (lambda e: e[e.index("## Older tests of the harder questions"):e.index("\n## ", e.index("## Older tests of the harder questions") + 5)])(
    (ROOT / "docs" / "EVALUATION.md").read_text(encoding="utf-8"))   # the older rows moved from the README (D132)
# Small fakes: two companies, two filings each (the router reads only these).
ALIASES = {"BA": ["Boeing"], "LMT": ["Lockheed Martin"]}
FILINGS = [{"accession": f"{t}-{y}", "ticker": t, "fiscal_year": y} for t in ("BA", "LMT") for y in (2024, 2025)]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def section(heading):
    start = README.index(f"\n## {heading}")
    end = README.find("\n## ", start + 1)
    return README[start:end]


def path_of(question):
    return route(question, ALIASES, FILINGS).path


def test_the_documented_examples_take_the_stated_path():
    # PR #113 review, finding 4: run the real router, not only its two patterns.
    assert path_of("Which companies mention tariffs?") == "many"
    assert path_of("Which of Boeing's 10-Ks for fiscal 2024 and fiscal 2025 mention tariffs?") == "two_years"
    assert path_of("Which firms mention tariffs?") == "level2"
    assert path_of("Did Boeing mention tariffs in both fiscal 2024 and fiscal 2025?") == "level2"
    assert path_of("Which companies mention tariffs in fiscal 2024 and fiscal 2025?") == "level2"


def test_the_levels_table_says_an_ai_model_picks_the_path():
    # M5 S10: the AI router is the default. The keyword router stays only as the measured baseline.
    row = next(l for l in section("The five retrieval levels").splitlines() if l.startswith("| 3 |"))
    assert "an AI model reads the question to decide what kind of question it is" in row and "Code checks" in row
    assert "fixed rules (not AI)" not in row and "The rules match fixed wordings" not in row
    assert "many companies across two years" in row   # the path Level 3 does not have (D69)


def test_the_headline_keeps_the_wording_condition_of_the_old_result():
    # Since 5 Dec 2026 the old result is in the Results table only, so its condition stands next to it.
    line = next(l for l in EVALUATION_OLDER.splitlines() if l.startswith("- In the oldest test"))   # moved on 8 Dec 2026 (D132)
    assert "used the wordings that the old fixed rules match" in line   # PR #113 finding 5, still true


def test_the_readme_limits_state_the_keyword_routers_limit_as_the_baseline():
    limits = section("Limits")
    for part in ('"Which firms mention tariffs?"', "Level 2 way", "fixed rules", "baseline"):
        assert part in limits, part


def test_the_full_limits_and_the_evaluation_state_the_fact_and_tag_the_cause():
    # Findings 1 and 3: the routing is a fact with its file. The cause is an inference.
    limits = read("docs/LIMITS.md")
    line = next(l for l in limits.splitlines() if "fixed wording" in l)
    assert "src/procrisk/agent/router.py" in line and "Which firms mention tariffs?" in line
    assert "level3_test_run_2026-11-25.txt" in line and "[inference" in line
    assert "stage 1 approved" not in line
    evaluation = read("docs/EVALUATION.md")
    start = evaluation.index("## Test-set results")
    part = evaluation[start:evaluation.index("\n## ", start + 1)]
    assert "level3_test_run_2026-11-25.txt" in part and "[inference" in part and "fixed wording" in part
    assert "added on 1 Dec 2026)" not in part and "See `docs/LIMITS.md`." in part      # finding 8
    assert "Level 3 (agentic retrieval, M2)" not in part                                    # finding 6


def test_the_tech_stack_row_names_the_ai_router():
    # Finding 6 kept the row named for what it does. Since M5 an AI model picks the path, and since the done audit
    # of 7 Dec 2026 the row names Level 4 too, which uses the same steps.
    stack = section("Tech stack")
    row = next(l for l in stack.splitlines() if l.startswith("| Levels 3 and 4 steps |"))
    assert "| Agent |" not in stack and "an AI model (DeepSeek V3.2) picks a path" in row


def test_the_mistakes_are_logged():
    log = read("docs/BUILD_LOG_ROWS.md")
    row = next(l for l in log.splitlines() if "keyword router" in l)
    assert "PR #113" in row and "specs/001-level3-agentic-retrieval/" in row            # findings 6 and 9
    assert "did this appear in both years" in log                                           # finding 2
