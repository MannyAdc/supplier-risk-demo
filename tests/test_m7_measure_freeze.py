"""The m7_measure section of eval/level3_freeze.json (specs/006-judge-fix/measurement-rules.md, section 7): every file on M7's
measured path, the tuned search and every tool that decides a result, frozen before the first run of section 2."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def mf():
    spec = importlib.util.spec_from_file_location("m7_freeze", ROOT / "scripts" / "m7_freeze.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def section(mf):
    return json.loads((ROOT / "eval" / "level3_freeze.json").read_text(encoding="utf-8"))[mf.SECTION]


def test_the_list_holds_every_file_the_rules_name(mf):
    named = ["scripts/m7_runs.py", "scripts/run_level4.py", "src/procrisk/agent/wiring.py", "src/procrisk/agent/graph4.py",
             "src/procrisk/agent/wiring4.py", "src/procrisk/agent/router4.py", "src/procrisk/agent/nodes.py", "src/procrisk/agent/assemble.py",
             "src/procrisk/agent/assemble4.py", "src/procrisk/quotecheck.py", "src/procrisk/termsearch.py", "src/procrisk/agent/__init__.py",
             "src/procrisk/retrieve.py", "src/procrisk/search_text.py", "src/procrisk/embed.py", "src/procrisk/config.py", "src/procrisk/answer.py",
             "src/procrisk/chunking.py", "scripts/score_answers.py", "scripts/grade_choices.py", "scripts/compare_levels.py",
             "scripts/compare_m7_runs.py", "src/procrisk/testset.py", "scripts/check_m7_set.py", "tests/test_answer.py"]
    assert set(named) <= set(mf.FILES)
    # Round 1 review: the checks a paid run makes before any call are frozen too.
    assert {"scripts/m7_freeze.py", "scripts/m8_hidden.py"} <= set(mf.FILES)
    # Round 2 review: SC-B's allowance compares with this saved run and its grades.
    assert {"eval/runs/20261203_0629_level4_deepseek.v3.2_m6.jsonl", "eval/runs/20261203_0629_level4_deepseek.v3.2_m6.grades.json"} <= set(mf.FILES)
    assert all((ROOT / f).exists() for f in mf.FILES)


def test_no_frozen_file_or_prompt_changed_without_a_step(mf, section):
    assert set(section["files"]) == set(mf.FILES)
    assert mf.file_problems(section) == []
    assert section["database"] and section["task"] == "6"


def test_the_freeze_holds_the_tools_the_rules_name_and_their_helpers(mf):
    """Round 4 review: SC-B's tool is harm_check_m6.py, and Level 0 to 2 quotes use run_answers.quote_filings."""
    assert {"scripts/harm_check_m6.py", "scripts/run_answers.py"} <= set(mf.FILES)
    # Round 5 review: the saved Level 3 logs that give SC-B's group sizes decide the allowance too.
    assert {"eval/runs/20261201_2208_level3_deepseek.v3.2_ai_m5.jsonl", "eval/runs/20261125_2316_level3_deepseek.v3.2_test.jsonl"} <= set(mf.FILES)


def test_the_database_hash_is_a_sha256_of_the_chunk_data(mf):
    """Rules, section 7: a SHA-256 of the chunk IDs, texts and vectors, in chunk ID order."""
    import hashlib

    class Cursor:
        def __init__(self, rows):
            self.rows, self.sql = rows, ""

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql):
            self.sql = sql

        def __iter__(self):
            return iter(self.rows)

    class Conn:
        def __init__(self, rows):
            self.cur = Cursor(rows)

        def cursor(self, name=None):
            return self.cur
    rows = [("a:1", "text one", "[0.1,0.2]"), ("a:2", "text two", "[0.3,0.4]")]
    conn = Conn(rows)
    got = mf.database_hash(conn)
    assert got == hashlib.sha256(b"".join(mf.chunk_line(*r) for r in rows)).hexdigest()
    assert "chunk_id, text, emb_1024" in conn.cur.sql and "ORDER BY chunk_id" in conn.cur.sql
    assert mf.database_hash(Conn([rows[0], ("a:2", "text two", "[0.3,0.5]")])) != got


def test_the_freeze_is_not_written_again_after_the_first_answer(mf, tmp_path):
    """Round 3 review: writing the section again would hide any change. After the first answer only a step may record one."""
    assert mf.rewrite_problem({}, tmp_path) is None
    assert mf.rewrite_problem({mf.SECTION: {"changed": {}}}, tmp_path) is None              # before any run
    (tmp_path / "L0_m6.jsonl").write_text("{}\n")
    assert "the freeze stands" in mf.rewrite_problem({mf.SECTION: {"changed": {}}}, tmp_path)
    assert "changes recorded" in mf.rewrite_problem({mf.SECTION: {"changed": {"x": [1]}}}, tmp_path / "none")


def test_a_change_needs_a_whole_chain_step(mf, section):
    f = "scripts/m7_runs.py"
    record = {**section, "files": {f: "0" * 64}, "changed": {}}
    assert mf.file_problems(record)[0] == f"{f}: changed"
    step = {"from": "0" * 64, "to": mf.lf_sha256(f), "task": "6", "reason": "a test"}
    assert mf.file_problems({**record, "changed": {f: [step]}}) == []
    assert "broken" in mf.file_problems({**record, "changed": {f: [{**step, "reason": ""}]}})[0]
    assert "broken" in mf.file_problems({**record, "changed": {f: [{**step, "from": "1" * 64}]}})[0]
