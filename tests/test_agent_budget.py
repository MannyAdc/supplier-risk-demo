"""Run-level spending meter and per-question call caps (M2, T004; specs/001 R6, R8)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from procrisk.agent import budget  # noqa: E402

PRICES = {"m": {"input_per_million": 1.0, "output_per_million": 2.0}}   # 1 token in = 1 micro-dollar


def test_the_run_cap_has_its_own_error_type():
    b = budget.RunBudget(0.000001, PRICES)
    with pytest.raises(budget.RunCapReached) as e:
        with b.reserve("m", 10, 10):
            pass
    assert isinstance(e.value, budget.CapReached)
    with pytest.raises(budget.CapReached) as e:
        c = budget.CallCounter("level2")
        c.take()
        c.take()
    assert not isinstance(e.value, budget.RunCapReached)


def test_prices_file_has_source_and_read_date_for_every_model():
    data = json.loads((ROOT / "config" / "prices.json").read_text(encoding="utf-8"))
    assert {"deepseek.v3.2", "amazon.titan-embed-text-v2:0"} <= set(data["models"])
    for m in data["models"].values():
        assert m["input_per_million"] > 0 and m["source"] and m["read"]
    assert data["models"]["deepseek.v3.2"]["input_per_million"] == 0.6386     # D12
    assert data["models"]["deepseek.v3.2"]["output_per_million"] == 1.9055


def test_default_prices_load():
    b = budget.RunBudget(cap_usd=3.0)
    assert b.cost_micro("deepseek.v3.2", 1_000_000, 0) == 638_600


def test_cost_in_whole_micro_dollars_rounded_up():
    b = budget.RunBudget(cap_usd=3.0, prices=PRICES)
    assert b.cost_micro("m", 1_000_000, 500_000) == 2_000_000
    assert budget.RunBudget(cap_usd=1, prices={"p": {"input_per_million": 0.5, "output_per_million": 0}}).cost_micro("p", 3, 0) == 2


def test_a_reservation_holds_room_until_it_is_recorded():
    b = budget.RunBudget(cap_usd=3.0, prices=PRICES)
    with b.reserve("m", worst_input=2_000_000, worst_output=0) as r:
        with pytest.raises(budget.CapReached):            # the room is taken by the first call
            with b.reserve("m", worst_input=1_500_000, worst_output=0):
                pass
        r.record(1_000_000, 0)
    assert b.spent_usd == pytest.approx(1.0) and b.reserved_usd == 0


def test_a_call_exactly_at_the_cap_is_allowed_and_one_more_micro_dollar_is_not():
    b = budget.RunBudget(cap_usd=3.0, prices=PRICES)
    for _ in range(30):
        with b.reserve("m", 100_000, 0) as r:             # USD 0.10 each
            r.record(100_000, 0)
    assert b.spent_usd == 3.0                                 # no float drift
    with pytest.raises(budget.CapReached):
        with b.reserve("m", 1, 0):
            pass


def test_real_cost_above_the_worst_case_is_recorded_and_raises():
    b = budget.RunBudget(cap_usd=3.0, prices=PRICES)
    with pytest.raises(budget.WorstCaseExceeded):
        with b.reserve("m", 100, 0) as r:
            r.record(500, 0)
    assert b.spent_usd == pytest.approx(500 / 1e6)            # the real spend is still counted


def test_negative_tokens_are_refused():
    b = budget.RunBudget(cap_usd=3.0, prices=PRICES)
    with pytest.raises(ValueError):
        with b.reserve("m", 100, 0) as r:
            r.record(-5, 0)


def test_forgetting_to_record_counts_the_worst_case():
    b = budget.RunBudget(cap_usd=3.0, prices=PRICES)
    with b.reserve("m", 1_000, 10):
        pass
    assert b.spent_usd == pytest.approx(1_020 / 1e6)


def test_unknown_models_are_refused():
    b = budget.RunBudget(cap_usd=3.0, prices=PRICES)
    with pytest.raises(KeyError):
        b.cost_micro("unknown-model", 1, 1)


def test_call_caps_by_path():
    assert budget.CALL_CAPS == {"level2": 1, "two_years": 4, "many": 30}
    c = budget.CallCounter("two_years")
    for _ in range(4):
        c.take()
    assert c.used == 4 and c.left == 0
    with pytest.raises(budget.CapReached):
        c.take()
    with pytest.raises(KeyError):
        budget.CallCounter("single")
