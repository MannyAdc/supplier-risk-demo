"""PR #114 review fixes: the M5 plan (owner, 1 Dec 2026, "fix all").

Each test names the review finding it checks. The plan writes no product code, so these
tests read the plan files and the code facts they rely on.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
D = "specs/004-ai-router/"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def section(text, heading):
    start = text.index(heading)
    nxt = text.find("\n## ", start + 1)
    return text[start:nxt if nxt != -1 else len(text)]


def test_1_two_years_with_one_company_and_no_years_uses_its_two_filings():
    router = read(D + "contracts/router.md")
    r2 = section(read(D + "research.md"), "## R2.")
    for text in (router, r2):
        assert "one company and no fiscal years" in text
        assert "that company's two filings" in text


def test_2_the_leak_check_has_a_router_mode_and_the_field_names_match():
    r9 = section(read(D + "research.md"), "## R9.")
    assert "router mode" in r9 and "company list" in r9
    data = read(D + "data-model.md")
    for field in ("`answer`", "`alternatives`", "`evidence`"):
        assert field in data, field
    assert "| `key` |" not in data
    # the names the leak check reads today
    assert all(f'q.get("{f}")' in read("tests/test_answer.py") for f in ("answer", "alternatives"))


def test_3_years_for_the_refusal_come_from_the_question_text():
    r2 = section(read(D + "research.md"), "## R2.")
    router = read(D + "contracts/router.md")
    for text in (r2, router):
        assert "extract_filters" in text
    row = next(l for l in router.splitlines() if l.startswith("| Year in the reply not held"))
    assert "dropped" in row
    assert "def extract_filters" in read("src/procrisk/retrieve.py")


def test_4_a_router_error_stops_an_evaluation_run_and_fallbacks_count_as_misses():
    r3 = section(read(D + "research.md"), "## R3.")
    spec = read(D + "spec.md")
    for text in (r3, spec):
        assert "stops the run" in text
        assert "routing miss" in text


def test_5_the_wiring_keeps_the_dry_run_free_and_counts_the_router_call():
    r5 = section(read(D + "research.md"), "## R5.")
    for needle in ("estimate_question", "no model call", "own counter", '"route"', "CALL_KINDS",
                   "call_cap", "src/procrisk/api.py"):
        assert needle in r5, needle
    # The code fact the finding relied on was CALL_KINDS without "route". Task S4 (D61) added it,
    # as the finding asked, so this now checks the fix.
    wiring = read("src/procrisk/agent/wiring.py")
    assert 'CALL_KINDS = ("judge", "answer", "route")' in wiring and "router.route(" in wiring


def test_6_the_claims_are_not_too_strong():
    from procrisk.agent.budget import CALL_CAPS
    spec = read(D + "spec.md")
    assert "never takes a wrong path silently" not in spec.lower()
    assert "up to 20" not in spec
    assert f"up to {CALL_CAPS['many']} model calls" in spec
    fr1 = next(l for l in spec.splitlines() if l.startswith("- **FR-001**"))
    fr6 = next(l for l in spec.splitlines() if l.startswith("- **FR-006**"))
    for line in (fr1, fr6):
        assert "When the AI router is selected" in line, line


def test_7_the_hidden_set_stays_fair_and_the_targets_are_counts():
    r7 = section(read(D + "research.md"), "## R7.")
    assert "reads only" in r7 and "data-model.md" in r7
    assert "compares each sealed question" in r7
    spec = read(D + "spec.md")
    sc1 = next(l for l in spec.splitlines() if l.startswith("- **SC-001**"))
    sc3 = next(l for l in spec.splitlines() if l.startswith("- **SC-003**"))
    assert "at least 44 of 48" in sc1 and "path, companies and fiscal years" in sc1
    assert "count" in sc1
    assert "regression check" in sc3


def test_8_the_guard_settings_edit_needs_the_owner():
    plan = read(D + "plan.md")
    s1 = next(l for l in plan.splitlines() if l.startswith("| S1 |"))
    assert "owner's own yes" in s1


def test_9_the_future_idea_uses_a_per_filing_miss():
    ideas = section(read("docs/FUTURE_IDEAS.md"), "## A research loop")
    assert "two test-set refusals" not in ideas
    assert "talc" in ideas and "D32" in ideas


def stated_total(plan):
    part = plan[plan.index("## Stage 2 task outline"):]
    rows = re.findall(r"^\| S\d+[a-z]? \|.*\| ([0-9.]+) \|$", part, re.M)   # S7a to S7d: D63
    return sum(float(h) for h in rows)


def test_10_agents_and_the_plan_give_the_same_hours():
    total = stated_total(read(D + "plan.md"))
    rule = next(l for l in read("AGENTS.md").splitlines() if l.startswith("12. **Milestones.**"))
    assert f"about {total:g} hours of tasks" in rule
    assert "about 10 to 15 hours" not in rule
    spec = read(D + "spec.md")
    assert "about 10 to 15 hours" not in spec


def test_11_the_router_wording_test_is_listed_in_the_plan():
    plan = read(D + "plan.md")
    for task in ("| S2 |", "| S10 |"):
        row = next(l for l in plan.splitlines() if l.startswith(task))
        assert "tests/test_router_wording_limit.py" in row, task
    assert (ROOT / "tests/test_router_wording_limit.py").exists()


def test_12a_the_route_note_counts_its_fields():
    note = read(D + "contracts/route-note.md")
    rows = re.findall(r"^\| `\w+` \|", note, re.M)
    words = {3: "three", 4: "four", 5: "five"}
    assert f"gains {words[len(rows)]} fields" in note


def test_12b_fallback_strings_match_the_contract():
    router = read(D + "contracts/router.md")
    for name in ("data-model.md", "contracts/route-note.md"):
        for s in re.findall(r'"([a-z][A-Za-z -]+)"', read(D + name)):
            if any(w in s for w in ("valid", "unknown path", "did not fit", "failed")):
                assert f'`fallback` = "{s}"' in router, (name, s)


def test_12c_the_check_table_covers_many_with_one_company():
    router = read(D + "contracts/router.md")
    assert any(l.startswith("| `many` with exactly one company") for l in router.splitlines())


def test_12d_the_stated_cap_is_the_code_cap():
    from procrisk.agent.budget import CALL_CAPS
    r3 = section(read(D + "research.md"), "## R3.")
    assert f"up to {CALL_CAPS['many']} calls" in r3


def test_12e_the_price_arithmetic_adds_up():
    price = read(D + "price-check.md")
    row = next(l for l in price.splitlines() if l.startswith("| One router call"))
    tin, tout = (int(x.replace(",", "")) for x in re.findall(r"about ([0-9,]+) input and ([0-9,]+) output", row)[0])
    usd = tin * 0.6386 / 1e6 + tout * 1.9055 / 1e6
    stated = float(re.findall(r"about USD ([0-9.]+) \|$", row)[0])
    assert abs(usd - stated) < 0.00005, (usd, stated)
    rows = {}
    for l in price.splitlines():
        m = re.match(r"^\| (.+?) \|.*\| about USD ([0-9.]+)(?: to ([0-9.]+))? \|$", l)
        if m and not l.startswith("| One router call"):
            rows[m.group(1)] = (float(m.group(2)), float(m.group(3) or m.group(2)))
    low = sum(v[0] for v in rows.values())
    high = sum(v[1] for v in rows.values())
    assert f"**about USD {low:.1f} to {high:.1f}**" in price, (low, high)


def test_12f_no_banned_words_in_the_m5_plan():
    for path in sorted((ROOT / D).rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        low = text.lower()
        for word in ("production", "scalable", "inter" + "view"):   # split so this file passes test_wording
            assert word not in low, (path.name, word)
        assert "—" not in text, path.name
