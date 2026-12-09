"""M8 step 1: the rules for the new questions, written before the questions (specs/007-search-tuning).

The set check, the writer's brief and format, wording, eligibility to track the approved M8 file
after unsealing, and the sealed-set rule in AGENTS.md. These checks make no model calls.
"""
import importlib.util
import json
import os
import random
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "specs" / "007-search-tuning"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def chk():
    return _load("check_m8_set")


def phrase(ticker, i):
    return f"The {ticker} report states plain fact number {i} in these words."


def texts(chk):
    """Two made-up filings for each company, fiscal years 2025 and 2026, with the same sentences."""
    out = {}
    for t in chk.CONFIRM + chk.NEW + chk.TUNE:
        body = "\n".join(phrase(t, i) for i in range(80))+ f"\nGross margin of {t} | 50 | % | 49 | %"
        for year in (2025, 2026):
            out[f"acc-{t}-{year}"] = {"ticker": t, "fiscal_year": year, "text": body}
    return out


def place(t, i, year=2026):
    return {"accession": f"acc-{t}-{year}", "phrase": phrase(t, i)}


def rows(chk, mode):
    out = []
    for prefix, kinds, tickers in chk.GROUPS[mode]:
        n = 0
        for kind, count in kinds.items():
            for _ in range(count):
                n += 1
                t = tickers[(n - 1) % len(tickers)]
                r = {"id": f"M8-{prefix}-{n:02d}", "question": f"What does {chk.NAMES[t][0]} say about point {prefix}{n} in fiscal 2026?",
                     "ticker": t, "fiscal_year": 2026, "answer_kind": kind, "alternatives": [], "key_check": "agreed",
                     "needs": [[place(t, n), place(t, n, 2025)]]}            # the newer and the older filing both give it
                if kind == "number":
                    r["answer"] = 164000
                elif kind == "terms":
                    r["answer"] = ["Deloitte"]
                else:
                    r["answer"] = ["fact one", "fact two"]
                    r["needs"] = r["needs"] + [[place(t, n + 20)]]
                out.append(r)
    return out


def run(chk, records, mode="hidden"):
    return chk.check([json.dumps(r) for r in records], mode, texts(chk))


@pytest.mark.parametrize("mode,total", [("hidden", 52), ("tune", 20)])
def test_a_good_set_passes(chk, mode, total):
    good = rows(chk, mode)
    out, ok = run(chk, good, mode)
    assert len(good) == total and ok, out


def test_a_table_row_and_the_latest_report_are_allowed(chk):
    good = rows(chk, "hidden")
    t = good[0]["ticker"]
    good[0]["needs"] = [[{"accession": f"acc-{t}-2026", "phrase": f"Gross margin of {t} | 50 | % | 49 | %"}]]
    good[1]["question"] = f"What does {chk.NAMES[good[1]['ticker']][0]} say about point two in its latest report?"
    out, ok = run(chk, good)
    assert ok, out


def test_the_companies_are_the_drawn_ones(chk):
    six = ["AMD", "CAT", "COST", "GOOGL", "INTC", "XOM"]
    new = [c["ticker"] for c in json.loads((ROOT / "config" / "m8_new_companies.json").read_text(encoding="utf-8"))["companies"]]
    assert sorted(chk.CONFIRM) == six and sorted(chk.NEW) == sorted(new)
    assert len(chk.TUNE) == 14 and not set(chk.TUNE) & set(chk.CONFIRM)


def first(records, kind):
    return next(r for r in records if r["answer_kind"] == kind)


BREAKS = {
    "an ID is missing": lambda r: r[0].update(id="M8-C-99"),
    "a company outside its group": lambda r: r[0].update(ticker="AAPL"),
    "a passage of another company": lambda r: r[0].update(needs=[[place("CAT" if r[0]["ticker"] != "CAT" else "COST", 1)]]),
    "no passage in the question's own filing": lambda r: r[0].update(needs=[[place(r[0]["ticker"], 1, 2025)]]),
    "a phrase that is not in the filing": lambda r: r[0]["needs"][0][0].update(phrase="This sentence is nowhere in the report text."),
    "a phrase that is too short": lambda r: r[0]["needs"][0][0].update(phrase="fact number 1"),
    "a phrase over two sentences": lambda r: r[0]["needs"][0][0].update(
        phrase=phrase(r[0]["ticker"], 1) + " " + phrase(r[0]["ticker"], 2)),
    "no passage": lambda r: r[0].update(needs=[]),
    "an explanation with one fact": lambda r: first(r, "explain").update(answer=["fact one"], needs=first(r, "explain")["needs"][:1]),
    "facts without passages of their own": lambda r: first(r, "explain").update(needs=first(r, "explain")["needs"][:1]),
    "a repeated question": lambda r: r[1].update(question=r[0]["question"]),
    "a number key written as text": lambda r: first(r, "number").update(answer="164000"),
    "a unit the scorer does not read": lambda r: first(r, "number").update(
        question=first(r, "number")["question"].replace("?", " in million dollars?")),
    "a full-unit key under a unit": lambda r: first(r, "number").update(
        question=first(r, "number")["question"].replace("?", " in millions of dollars?"), answer=9_226_000_000),
    # PR #169 review, finding 7
    "an accepted wording that is too short": lambda r: first(r, "terms").update(answer=["ab"]),
    "an accepted wording that is in the question": lambda r: first(r, "terms").update(
        question=first(r, "terms")["question"].replace("?", " with Deloitte?")),
    "a question that does not name its company": lambda r: r[0].update(question="What is said about this in fiscal 2026?"),
    "a question about another year": lambda r: r[0].update(question=r[0]["question"].replace("fiscal 2026", "fiscal 2019")),
    "the latest report keyed to the older one": lambda r: r[0].update(
        question=r[0]["question"].replace("in fiscal 2026", "in its latest report"), fiscal_year=2025,
        needs=[[place(r[0]["ticker"], 1, 2025)]]),
    "alternatives on an explanation": lambda r: first(r, "explain").update(alternatives=[5]),
    "a phrase that repeats all over the filing": lambda r: r[0]["needs"][0][0].update(phrase="plain fact number"),
}


@pytest.mark.parametrize("name", list(BREAKS))
def test_a_broken_set_fails(chk, name):
    bad = rows(chk, "hidden")
    BREAKS[name](bad)
    out, ok = run(chk, bad)
    assert not ok, name


def test_the_check_prints_the_ids_of_broken_questions_and_no_text(chk):
    bad = rows(chk, "hidden")
    bad[4]["question"] = "SECRETWORD question about " + chk.NAMES[bad[4]["ticker"]][0] + " in fiscal 2026?"
    bad[4]["needs"][0][0]["phrase"] = "SECRETWORD phrase that is not in the filing at all."
    out, ok = run(chk, bad)
    text = "\n".join(out)
    assert not ok and bad[4]["id"] in text and "SECRETWORD" not in text


# ---- the wording check ----

def make_root(tmp_path):
    import test_m7_wording_overlap as m7t
    root = m7t.make_root(tmp_path)
    m7t.m6t.write(root, "specs/007-search-tuning/plan.md", 'It says "a made-up plan phrase about pottery kilns and glazing".')
    m7t.m6t.write(root, "eval/sealed_m8/questions_m8.jsonl", json.dumps({"id": "X", "question": "Which one mentions pottery glazing?"}))
    m7t.m6t.write(root, "eval/questions_m8_tune.jsonl", json.dumps({"id": "M8-T-01", "question": "What does it say about kite strings in fiscal 2026?"}))
    m7t.m6t.git(root, "add", "-A", "-f")
    return m7t, root


def test_the_wording_check_reads_the_plan_and_the_open_questions_but_not_the_sealed_folder(tmp_path):
    from procrisk import wording_m8
    _, root = make_root(tmp_path)
    found = wording_m8.sources(root)
    assert "a made-up plan phrase about pottery kilns and glazing" in found
    assert "What does it say about kite strings in fiscal 2026?" in found      # finding 6
    assert "Which one mentions pottery glazing?" not in found


def test_the_wording_run_prints_ids_only(tmp_path):
    m7t, root = make_root(tmp_path / "repo")
    sealed = tmp_path / "q.jsonl"
    sealed.write_text(json.dumps({"id": "M8-C-01", "question": m7t.SET_LINE["question"][:-1] + " SECRETWORD?"}), encoding="utf-8")
    env = {**os.environ, "M8_OVERLAP_QUESTIONS": str(sealed), "M8_OVERLAP_ROOT": str(root)}
    run_ = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_m8_wording.py")], capture_output=True, text=True,
                          env=env, cwd=ROOT)
    out = run_.stdout + run_.stderr
    assert run_.returncode != 0 and "(fail)" in out and "M8-C-01" in out
    assert "SECRETWORD" not in out and "orchard" not in out


# ---- the draw of the new companies ----

def test_the_draw_can_be_repeated_from_the_saved_list_and_has_search_names():
    r = json.loads((ROOT / "config" / "m8_new_companies.json").read_text(encoding="utf-8"))
    used = {f["cik"] for f in json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))}
    tickers = {f["ticker"] for f in json.loads((ROOT / "data" / "filing_list.json").read_text(encoding="utf-8"))}
    used |= {cik for t, cik in r["ticker_list"] if t in tickers}
    table = {str(i): {"ticker": t, "cik_str": cik, "title": t} for i, (t, cik) in enumerate(r["ticker_list"])}
    m8 = _load("m8_new_companies")
    order = [t for t, _, _ in m8.candidates(table, used, top=r["top"], seed=r["seed"])]
    picked = [c["ticker"] for c in r["companies"]]
    assert [t for t in order if t in picked + [s["ticker"] for s in r["skipped"]]][-4:] == picked
    assert set(order[:len(picked) + len(r["skipped"])]) == set(picked) | {s["ticker"] for s in r["skipped"]}
    assert all(c["aliases"] for c in r["companies"])                            # finding 5


# ---- the writer's files and the rules ----

def test_the_brief_puts_the_message_rule_first_and_limits_what_is_read():
    brief = (SPEC / "writer-brief.md").read_text(encoding="utf-8")
    first_section = brief.split("\n## ")[1]
    assert first_section.startswith("Every message holds only counts and pass or fail")
    for s in ("AGENTS.md", "eval/sealed_m7/", "eval/sealed_m6/", "eval/runs/", "eval/results/", "Save no memory",
              ".env", "scripts/check_m8_set.py", "scripts/check_m8_wording.py", "Make no paid call",
              "data/processed/m8_new/filings.jsonl", "two blind agent teams", "every place", "eval/questions_m8_tune.jsonl"):
        assert s in brief, s
    assert "chunk" not in brief          # the writer must not learn what is tuned, and reads no chunk file


def test_the_format_names_every_field():
    fmt = (SPEC / "writer-format.md").read_text(encoding="utf-8")
    for s in ("`id`", "`question`", "`ticker`", "`fiscal_year`", "`answer_kind`", "`answer`", "`alternatives`", "`needs`",
              "`phrase`", "`key_check`", "`number`", "`terms`", "`explain`", "one sentence or one table row", "both filings"):
        assert s in fmt, s


def test_the_plan_defines_when_a_question_is_found():
    plan = (SPEC / "plan.md").read_text(encoding="utf-8")
    assert "A question counts as found only when a passage for every one of its facts reaches the answer model" in plan


def test_the_approved_m8_question_file_can_be_tracked_and_the_rule_is_in_agents_md():
    seal = json.loads((ROOT / "eval" / "test_set_m8_seal.json").read_text(encoding="utf-8"))
    assert seal["unsealed"] is True
    relative_path = seal["file"]
    assert (ROOT / relative_path).is_file()
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", "--quiet", "--", relative_path],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1, result.stderr or f"{relative_path} is ignored"

    rule = next(l for l in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
                if l.startswith("- **While the M8 test set is sealed**"))
    for s in ("eval/sealed_m8/", "eval/test_set_m8_seal.json", "specs/007-search-tuning/writer-brief.md",
              "scripts/check_m8_set.py", "scripts/check_m8_wording.py", "git grep --no-index", "Glob tool",
              "memory", "owner's own yes", "The owner unseals"):
        assert s in rule, s


def test_agents_md_holds_the_design_check_and_the_standing_yes():
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    method = next(l for l in text.splitlines() if l.startswith("9. **Method.**"))
    for s in ("design check", "before the build", "same questions", "luck", "baseline"):
        assert s in method, s
    review = next(l for l in text.splitlines() if l.startswith("- Every pull request gets a review loop"))
    for s in ('"Yes, always"', "cost, the hours", "basic mistake", "until the owner renews it", "two reviews in a row", "no limit on rounds",
              "continue the loops even after 5 times"):     # the owner, 8 Dec 2026 (specs/013)
        assert s in review, s
    assert "at most 5 rounds" not in review
