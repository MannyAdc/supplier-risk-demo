"""M7 task 3: the one-filing judge note and the LEVEL4_JUDGE setting (specs/006-judge-fix/plan.md,
section 3 item 1; the note as tested in D89).

With "m7", Level 4's judge gets the question plus the note. The router's prompt and the Level 2 answer
never do. LEVEL4_JUDGE picks the judge for an evaluation run. M7 passed (D125, D127), so the default is
"m7" since specs/009-m7-judge-default, and "m6" stays selectable by name. The API reads no setting and
follows the default, so the live demo moves to "m7" at the owner's next release. No database, no paid call.
"""
import inspect
import re
import dataclasses
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import test_graph4 as l4t  # noqa: E402
import test_wiring4 as w4t  # noqa: E402
from procrisk.agent import graph4, wiring4  # noqa: E402
from procrisk.agent.budget import RunBudget  # noqa: E402

NOTE = ("You see one filing only. Decide only whether this filing mentions what the question is about. "
        "Do not judge conditions about other years, other filings or other companies: the tool checks "
        "those itself.")


def test_the_note_is_the_one_the_d89_probe_sent():
    """The probe's NOTE, joined with a blank line (D89's quote left out the last clause, D93)."""
    assert graph4.JUDGE_NOTE == NOTE


def test_only_m7_adds_the_note_to_the_judge_s_question():
    assert graph4.judge_question("Which companies?", "m6") == "Which companies?"
    assert graph4.judge_question("Which companies?", "m7") == "Which companies?\n\n" + NOTE
    with pytest.raises(ValueError):
        graph4.judge_question("Which companies?", "m8")


def _run(reply, question, judge):
    fk = l4t.Fakes(reply)
    r = graph4.run_graph4(question, dataclasses.replace(fk.deps(), judge=judge))
    return fk, r


_INTC_YEARS = sorted(f["fiscal_year"] for f in l4t.FILINGS if f["ticker"] == "INTC")


@pytest.mark.parametrize("reply, question", [
    (l4t.many(), "Which companies discuss drought?"),
    ({"path": "two_years", "tickers": ["INTC"], "fiscal_years": _INTC_YEARS, "relation": None, "terms": ["14A"]},
     f"Did Intel mention 14A in fiscal {_INTC_YEARS[0]} and fiscal {_INTC_YEARS[1]}?"),
    (l4t.two_year_reply([l4t.OLD, l4t.NEW]), f"Which companies mention drought in both fiscal {l4t.OLD} and fiscal {l4t.NEW}?"),
], ids=["many", "two_years", "many_two_years"])
def test_every_judge_prompt_holds_the_note_with_m7_and_none_with_m6(reply, question):
    fk, r = _run(reply, question, "m7")
    assert fk.prompts and all(NOTE in p for _, _, p in fk.prompts)
    assert r["steps"][0]["outputs"]["judge"] == "m7"
    fk, r = _run(reply, question, "m6")
    assert fk.prompts and not any(NOTE in p for _, _, p in fk.prompts)
    assert r["steps"][0]["outputs"]["judge"] == "m6"


class Recording(l4t.Fakes):
    """PR #163 review finding 1: records the text the router, the meaning search and its search function get."""

    def __init__(self, reply):
        super().__init__(reply)
        self.routed, self.search_made, self.searched = [], [], []

    def route(self, question_text):
        self.routed.append(question_text)
        return super().route(question_text)

    def make_search(self, question_text):
        self.search_made.append(question_text)
        base = super().make_search(question_text)

        def search(text, accession):
            self.searched.append(text)
            return base(text, accession)
        return search


@pytest.mark.parametrize("reply", [l4t.many(), l4t.two_year_reply([l4t.OLD, l4t.NEW])], ids=["many", "many_two_years"])
def test_under_m7_only_the_judge_gets_the_note(reply):
    q = "Which companies discuss drought?"
    fk = Recording(reply)
    graph4.run_graph4(q, dataclasses.replace(fk.deps(), judge="m7"))
    assert fk.routed == [q] and fk.search_made == [q]
    assert fk.searched and set(fk.searched) == {q}
    assert all(NOTE in p for _, _, p in fk.prompts)


def test_under_m7_the_checked_no_gets_the_plain_question(monkeypatch):
    seen = []
    real = graph4.checked_no

    def spy(question_text, *args, **kwargs):
        seen.append(question_text)
        return real(question_text, *args, **kwargs)

    monkeypatch.setattr(graph4, "checked_no", spy)
    fk = Recording({"path": "level2", "tickers": ["AAPL"], "fiscal_years": [2025], "relation": None,
                    "terms": ["drought"]})
    q = "Did Apple mention drought in fiscal 2025?"
    graph4.run_graph4(q, dataclasses.replace(fk.deps(), judge="m7"))
    assert seen == [q] and fk.routed == [q]


def test_a_failed_router_call_still_records_the_judge():
    class Failing(l4t.Fakes):
        def route(self, question_text):
            raise RuntimeError("ThrottlingException")

    fk = Failing(l4t.many())
    with pytest.raises(RuntimeError) as e:
        graph4.run_graph4("Which companies discuss drought?", dataclasses.replace(fk.deps(), judge="m7"))
    assert graph4.judge_of(e.value.trace) == "m7"


def test_a_failed_log_line_records_the_judge():
    lines = []

    def call_fn(q, deps):
        err = RuntimeError("ThrottlingException")
        err.trace = []
        raise err

    deps = dataclasses.replace(l4t.Fakes(l4t.many()).deps(), judge="m7")
    wiring4.run_questions4([{"qid": "Q1", "qtype": "many", "question": "q"}], deps, 51, 1000,
                           lines.append, "m", 1024, 8, call_fn=call_fn)
    import json
    assert json.loads(lines[0])["judge"] == "m7"


def test_the_level2_path_gets_no_note():
    seen = []

    class L2(l4t.Fakes):
        def level2_answer(self, question_text, counter):
            seen.append(question_text)
            return super().level2_answer(question_text, counter)

    fk = L2({"path": "level2", "tickers": ["AAPL"], "fiscal_years": [2025], "relation": None, "terms": []})
    graph4.run_graph4("How many employees did Apple have?", dataclasses.replace(fk.deps(), judge="m7"))
    assert seen == ["How many employees did Apple have?"]


@pytest.mark.parametrize("value, judge", [(None, "m7"), ("", "m7"), ("  ", "m7"), ("m6", "m6"), (" m6 ", "m6"),
                                          ("m7", "m7"), (" m7 ", "m7")])
def test_the_setting_defaults_to_m7_and_still_takes_m6(value, judge):
    """specs/009-m7-judge-default FR-001 and FR-004."""
    env = {} if value is None else {"LEVEL4_JUDGE": value}
    assert wiring4.level4_judge(env) == judge


def test_any_other_setting_stops():
    with pytest.raises(ValueError, match="LEVEL4_JUDGE"):
        wiring4.level4_judge({"LEVEL4_JUDGE": "m8"})


def test_build_deps4_passes_the_judge_and_defaults_to_m7():
    """specs/009-m7-judge-default FR-002 and FR-004: the builder's default and the parts' default are both "m7"."""
    args = (w4t.Conn(), lambda text: "[0]", 1024, 8, w4t.ALIASES, w4t.FILINGS, {}, w4t.Runtime(w4t.reply()), "m",
            RunBudget(1.0, prices=w4t.PRICES))
    assert wiring4.build_deps4(*args).judge == "m7"
    assert wiring4.build_deps4(*args, judge="m6").judge == "m6"
    assert wiring4.build_deps4(*args, judge="m7").judge == "m7"


def test_the_run_log_records_the_judge(monkeypatch):
    fk, r = _run(l4t.many(), "Which companies discuss drought?", "m7")
    assert graph4.judge_of(r["steps"]) == "m7"
    assert graph4.judge_of([]) == "m6"          # a log line from before M7 holds no judge

    class Call:
        result = r

    monkeypatch.setattr(wiring4.wiring, "level3_record", lambda *a: {"qid": "Q"})
    assert wiring4.level4_record(Call(), "m", 1024, 8, 1.0)["judge"] == "m7"


@pytest.mark.parametrize("setting, judge", [("m7", "m7"), ("m6", "m6"), (None, "m7")])
def test_run_level4_passes_the_setting_to_the_deps_it_runs_with(monkeypatch, capsys, setting, judge):
    """PR #163 review finding 4: the real main, with a fake database and a stubbed run loop, so the
    setting is shown to reach build_deps4. Without the setting, the run uses "m7" (specs/009-m7-judge-default
    SC-001). No model call, no database, no log file written."""
    import io
    import types

    sys.path.insert(0, str(ROOT / "scripts"))
    import run_level4
    import test_run_level4 as rl4t

    rl4t.needs_vectors()
    rl4t.fake_env(monkeypatch, [])
    session = types.SimpleNamespace(client=lambda *a, **k: object())
    monkeypatch.setitem(sys.modules, "boto3", types.SimpleNamespace(Session=lambda **k: session))
    seen = []

    def run(questions, deps, route_cap, max_calls, write, model_id, dims, k):
        seen.append(deps().judge)
        return 0, 0, ""

    monkeypatch.setattr(wiring4, "run_questions4", run)
    monkeypatch.setattr(run_level4, "open", lambda *a, **k: io.StringIO(), raising=False)  # no log file
    if setting is None:
        monkeypatch.delenv("LEVEL4_JUDGE", raising=False)
    else:
        monkeypatch.setenv("LEVEL4_JUDGE", setting)
    assert run_level4.main(["--confirm-cost", "--only", "^D-tsmc$"]) == 0
    assert seen == [judge] and f"Level 4 judge: {judge}" in capsys.readouterr().out


def test_the_api_names_no_judge_so_the_live_demo_follows_the_m7_default():
    """specs/009-m7-judge-default FR-003: the question page reads no setting and passes no judge, so it gets
    build_deps4's default, which is "m7". The server's environment cannot pick the judge (D93)."""
    src = (ROOT / "src" / "procrisk" / "api.py").read_text(encoding="utf-8")
    assert "LEVEL4_JUDGE" not in src and "judge=" not in src and "level4_judge" not in src
    assert "wiring4.build_deps4(" in src
    assert inspect.signature(wiring4.build_deps4).parameters["judge"].default == "m7"


def test_the_tools_behind_recorded_results_name_their_judge():
    """specs/009-m7-judge-default FR-005: a change of default changes neither M8's level runs (the M6 judge)
    nor M7's runs (each setup's own judge)."""
    m8 = (ROOT / "scripts" / "m8_levels.py").read_text(encoding="utf-8")
    call = re.search(r"wiring4\.build_deps4\((.*?)\)\)\.result", m8, re.S)
    assert call and 'judge="m6"' in call.group(1)
    m7 = (ROOT / "scripts" / "m7_runs.py").read_text(encoding="utf-8")
    call = re.search(r"wiring4\.build_deps4\((.*?)\)\n", m7, re.S)
    assert call and 'judge=variant.removeprefix("L4-")' in call.group(1)


def test_the_probe_behind_the_note_is_committed_with_a_relative_root():
    """PR #163 review finding 3: D89's probe and its output are tracked, and the script holds no local path."""
    folder = ROOT / "eval" / "results" / "judge_probe_2026-12-03"
    script = (folder / "judge_probe.py").read_text(encoding="utf-8")
    assert "Path(__file__).resolve().parents[3]" in script and "C:\\" not in script and "Users" not in script
    assert "eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl" in script
    import json
    rows = json.loads((folder / "judge_probe_result.json").read_text(encoding="utf-8"))
    assert [r["B"]["verdict"] for r in rows if r["group"] == "lost"] == ["yes"] * 6
    assert [r["B"]["verdict"] for r in rows if r["group"] == "control"] == ["no"] * 3
    assert graph4.JUDGE_NOTE in script


def test_the_freeze_chain_records_task_3():
    from freeze_records import m7_changes, m7_problems
    changes = m7_changes()
    for path in ("src/procrisk/agent/graph4.py", "src/procrisk/agent/wiring4.py", "scripts/run_level4.py"):
        assert any(s["task"] == "3" for s in changes.get(path, [])), path
    assert m7_problems() == []
