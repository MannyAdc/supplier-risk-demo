"""M5 task S10: the results in the README, EVALUATION, LIMITS and STATUS match the result files.

Spec P2 (specs/004-ai-router/spec.md): the README names "agentic RAG" in the headline, the tech stack
and the glossary once the AI router is built and measured better (D70), not before.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
EVALUATION_OLDER = (lambda e: e[e.index("## Older tests of the harder questions"):e.index("\n## ", e.index("## Older tests of the harder questions") + 5)])(
    (ROOT / "docs" / "EVALUATION.md").read_text(encoding="utf-8"))   # the older rows moved from the README (D132)
COMPARE = (ROOT / "eval/results/answers_2026-12-01_m5_compare.txt").read_text(encoding="utf-8")
ROUTING = json.loads((ROOT / "eval/results/routing_2026-12-01_m5_ai.json").read_text(encoding="utf-8"))
KEYWORD_ROUTING = json.loads((ROOT / "eval/results/routing_2026-12-01_m5_keyword.json").read_text(encoding="utf-8"))


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def section(text, heading):
    start = text.index(f"\n## {heading}")
    end = text.find("\n## ", start + 1)
    return text[start:end if end > 0 else None]


def totals():
    out = {}
    for label, name in (("Level 2", "level2"), ("Level 3, keyword router", "keyword"), ("Level 3, AI router", "ai")):
        line = next(l for l in COMPARE.splitlines() if l.strip().startswith(label + ":"))
        out[name] = {"all": int(re.search(r": (\d+) of 48", line).group(1)),
                     **{k: int(v) for k, v in re.findall(r"(level2|many|two_years) (\d+) of 16", line)}}
    return out


def test_the_headline_gives_the_m5_result_and_names_agentic_rag():
    t = totals()
    minute = section(README, "In one minute")
    assert "agentic RAG" in minute
    # Since 5 Dec 2026 the summary leads with the newest test, and this result is a row of the Results table.
    line = next(l for l in EVALUATION_OLDER.splitlines() if l.startswith("| 48 questions in natural wording"))   # moved on 8 Dec 2026 (D132)
    assert f"| {t['level2']['all']} of 48 | {t['ai']['all']} of 48, and {t['keyword']['all']} of 48 with fixed rules |" in line


def test_the_results_section_gives_the_m5_counts_from_the_comparison_file():
    # The counts by kind are in docs/EVALUATION.md since 5 Dec 2026 (the owner: details go to docs/).
    t = totals()
    evaluation = read("docs/EVALUATION.md")
    for name, label in (("level2", "Level 2"), ("keyword", "Level 3, keyword router"), ("ai", "Level 3, AI router")):
        row = f"| {label} | {t[name]['many']} of 16 | {t[name]['two_years']} of 16 | {t[name]['level2']} of 16 | {t[name]['all']} of 48 "
        assert row in evaluation, name


def test_the_readme_gives_the_routing_score_from_s8():
    s, k = ROUTING["summary"], KEYWORD_ROUTING["summary"]
    assert f"right route for {s['correct']} of {s['n']} questions, the keyword router for {k['correct']}" in read("docs/EVALUATION.md")
    assert "by more than chance would give" in EVALUATION_OLDER   # moved on 8 Dec 2026 (D132)


def test_agentic_rag_is_in_the_tech_stack_and_the_glossary_and_says_what_is_agentic():
    assert "agentic RAG" in section(README, "Tech stack")
    glossary = section(README, "Glossary")
    # A bold term inside the RAG entry, as "Hybrid search" is, so the README keeps its 204 lines.
    entry = next(l for l in glossary.splitlines() if "**Agentic RAG**" in l)
    assert "picks the search path" in entry and "does not plan" in entry


def test_the_readme_limits_state_the_measured_limits():
    limits = section(README, "Limits")
    for part in ("many companies across two years", "missed", "27 of 48", "written by AI", "8 of the 48 keys"):
        assert part in limits, part


def test_evaluation_has_the_m5_section_with_each_ai_miss_and_the_two_reading_keys():
    ev = read("docs/EVALUATION.md")
    part = section(ev, "Hidden natural-wording set")
    for f in ("answers_2026-12-01_m5_compare.txt", "routing_2026-12-01_m5_ai.json", "key_check_2026-12-02"):
        assert f in part, f
    misses = [m.group(1) for m in re.finditer(r"^\s+(N-[MTL]-\d\d) \w+: \w+, \w+, wrong;", COMPARE, re.M)]
    assert len(misses) == 48 - totals()["ai"]["all"]
    for qid in misses:
        assert f"`{qid}`" in part, qid
    audit = json.loads((ROOT / "eval/results/key_check_2026-12-02/audit.json").read_text(encoding="utf-8"))["audits"]
    for a in audit:
        if a["verdict"] == "both_defensible":
            assert f"`{a['id']}`" in part and "two fair readings" in part, a["id"]


# ---- PR #136 review fixes ----

PATH_WORDS = {"many": "many", "two_years": "two years", "level2": "Level 2"}


def ai_log():
    p = ROOT / "eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl"
    return {r["qid"]: r for r in (json.loads(l) for l in open(p, encoding="utf-8"))}


def test_review_2_each_miss_row_gives_the_path_of_the_answer_run():
    part = section(read("docs/EVALUATION.md"), "Hidden natural-wording set")
    log = ai_log()
    rows = {m.group(1): m.group(2) for m in re.finditer(r"^\| `(N-[MTL]-\d\d)` \| ([^|]+) \|", part, re.M)}
    assert len(rows) == 48 - totals()["ai"]["all"]
    for qid, cell in rows.items():
        assert cell.strip().startswith(PATH_WORDS[log[qid]["path"]]), (qid, cell)
    n_m_05 = next(l for l in part.splitlines() if l.startswith("| `N-M-05`"))
    assert "all 20 were searched" not in n_m_05 and "Ford's and Tesla's filings" in n_m_05
    assert sorted(log["N-M-05"]["accessions"]) and len(log["N-M-05"]["accessions"]) == 2


def test_review_3_the_two_readings_claim_is_exact():
    part = section(read("docs/EVALUATION.md"), "Hidden natural-wording set")
    assert "so the scores are the same under either reading" not in part
    assert "If either reading were accepted, no score would change" in part
    assert "`N-M-16`" in part and "26 of 48" in part


def test_review_1_and_4_status_names_what_is_left_and_the_m6_record():
    m5 = next(l for l in read("docs/STATUS.md").splitlines() if l.startswith("Milestone 5"))
    assert "Left: making the AI router the default" not in m5
    # Since the sixth release (D72), nothing is left; the M6 record stays named.
    assert "AGENTS.md rule 12" in m5


def test_review_5_the_readme_notes_the_ai_routers_question_cost():
    log = ai_log()
    mean = sum(r["cost_usd"] for r in log.values()) / len(log)
    # In docs/LIVE_DEMO.md since 5 Dec 2026, which the README's cost line links.
    cost = read("docs/LIVE_DEMO.md")
    assert f"about USD {mean:.3f} a question" in cost and "USD 0.006 to 0.010" in cost
    assert "docs/LIVE_DEMO.md" in section(README, "In one minute")


def test_review_6_the_readme_says_when_the_live_demo_switches():
    visitors = section(README, "For visitors: try the live demo")
    # The sixth release (D72) put the AI router on the live demo, so the note is gone.
    assert "until its next release" not in visitors


def test_review_7_no_stale_default_remains():
    graph = read("src/procrisk/agent/graph.py")
    assert "the default until\n    # the AI router is measured" not in graph and "(the default until" not in graph
    wiring = read("src/procrisk/agent/wiring.py")
    assert '"keyword" (the default)' not in wiring
    api_src = read("src/procrisk/api.py")
    assert 'router_name: str = "keyword"):' not in api_src


def test_review_8_agentic_rag_needs_the_ai_router_as_default(monkeypatch):
    # Spec story P2: "agentic RAG" in the README only while the AI router is the default.
    import sys
    sys.path.insert(0, str(ROOT / "src"))
    from procrisk import api
    monkeypatch.delenv("LEVEL3_ROUTER", raising=False)
    if "agentic RAG" in README:
        assert api.level3_router() == "ai"
    s = ROUTING["summary"]
    assert f"right route for {s['correct']} of {s['n']} questions" in read("docs/EVALUATION.md")


def test_limits_and_status_are_updated():
    limits = read("docs/LIMITS.md")
    line = next(l for l in limits.splitlines() if "AI router" in l and "M5" in l)
    assert "43 of 48" in line and "many companies across two years" in line
    status = read("docs/STATUS.md")
    m5 = next(l for l in status.splitlines() if l.startswith("Milestone 5"))
    for part in ("SC-001", "SC-002", "SC-003", "SC-005", "D70", "release"):
        assert part in m5, part
