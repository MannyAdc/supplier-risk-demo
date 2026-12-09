"""M6 task T6a: the Level 4 run script (scripts/run_level4.py, D79). No model call, no database.

Level 3's run script changes only with a record in the freeze file. AGENTS.md rule 6 names this script
as a paid command.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import run_level4  # noqa: E402


def test_a_real_run_needs_confirm_cost():
    with pytest.raises(SystemExit):
        run_level4.main([])


def test_the_log_name_says_level_4():
    assert run_level4.log_name("20261202_1500", "deepseek.v3.2", False) == "20261202_1500_level4_deepseek.v3.2.jsonl"
    assert run_level4.log_name("20261202_1500", "m", "m5").endswith("_level4_m_m5.jsonl")


def test_every_question_counts_at_the_worst_case_before_it_starts():
    # PR #149 review, finding 4d: the largest cap of any path, plus the router's one call.
    from procrisk.agent import budget, router4
    assert run_level4.ROUTE_CAP == max(max(budget.CALL_CAPS.values()), router4.CALL_CAP_MANY_TWO_YEARS) \
        + budget.ROUTER_CALL_CAP


def test_the_default_max_calls_fits_a_set_of_48():
    # Finding 5: 48 questions at 51 calls each.
    assert run_level4.build_parser().parse_args([]).max_calls >= 48 * run_level4.ROUTE_CAP


class NoBoto:
    def __getattr__(self, name):
        raise AssertionError("a Bedrock client was built")


def fake_env(monkeypatch, problems):
    from procrisk import db
    from procrisk.agent import router, wiring

    class Conn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, *a, **k):
            return self

        def fetchall(self):
            return []
    monkeypatch.setattr(db, "connect", lambda info: Conn())
    monkeypatch.setattr(router, "load_filings", lambda conn: [{"accession": "A", "ticker": "X", "fiscal_year": 2025}])
    monkeypatch.setattr(wiring, "check_filings", lambda live, listed: problems)
    monkeypatch.setitem(sys.modules, "boto3", NoBoto())


def needs_vectors():
    if not (ROOT / "data/processed/question_vectors.json").exists():
        pytest.skip("the question vectors are git-ignored and not in this checkout")


def test_a_filings_mismatch_stops_before_any_client(monkeypatch):
    # Finding 4c.
    needs_vectors()
    fake_env(monkeypatch, ["filing count differs"])
    assert run_level4.main(["--confirm-cost", "--only", "^D-tsmc$"]) == 1


def test_the_dry_run_builds_no_client(monkeypatch):
    needs_vectors()
    fake_env(monkeypatch, [])
    from procrisk.agent import wiring4
    monkeypatch.setattr(wiring4, "estimate4", lambda *a, **k: {
        "path": "level4_range", "first_calls": 2, "max_calls": 51, "first_input_tokens": 1,
        "max_input_tokens": 1, "first_output_tokens": 1, "max_output_tokens": 1})
    assert run_level4.main(["--dry-run", "--only", "^D-tsmc$"]) == 0     # NoBoto raises if a client is built


def test_the_printout_names_the_question_limit_and_the_ends(capsys):
    # Findings 1 and 3: the high end is the worst case before the question limit, and the low end is
    # not a floor.
    rows = [{"path": "level4_range", "questions": 2, "first_calls": 4, "max_calls": 102,
             "usd_first": 0.01, "usd_max": 0.70}]
    total = {"path": "total", "questions": 2, "first_calls": 4, "max_calls": 102, "usd_first": 0.01, "usd_max": 0.70}
    run_level4.print_estimate((rows, total), {"input_per_million": 0.6386, "output_per_million": 1.9055}, "m", 2500)
    out = capsys.readouterr().out
    assert "not a floor" in out and "USD 0.25" in out
    assert "at most USD 0.5000" in out                       # 2 questions at USD 0.25 each, below the high end


def test_rule_6_names_the_script_as_paid():
    rule = next(l for l in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines() if l.startswith("6. **Money.**"))
    assert "`scripts/run_level4.py --confirm-cost`" in rule and "`run_level4.py --dry-run` is free" in rule


def test_the_level_3_run_script_changes_only_with_a_record():
    # Its frozen hash holds, or a whole chain in the freeze record explains the change (tests/freeze_records.py).
    from freeze_records import all_frozen, lf_sha256, recorded
    path = "scripts/run_answers.py"
    assert lf_sha256(path) == all_frozen()[path] or recorded(path, all_frozen()[path])
