"""Spending meter for a run and call caps for a question (specs/001, research R6 and R8).

A paid run has a cap (USD 3 by the owner's decision). Every model call goes through
reserve():

    with run_budget.reserve(model, worst_input, worst_output) as r:
        reply = call_model(...)
        r.record(reply_input_tokens, reply_output_tokens)

reserve() refuses a call whose worst case does not fit in the cap minus what is spent and
what other calls have reserved, and holds that worst case while the call runs. On exit
the real cost is added and the reservation released. A real cost above the worst case
is still counted and raises WorstCaseExceeded. If record() is never called, the worst
case is counted (fails closed). Money is kept in whole micro-dollars, rounded up, so
sums do not drift. (Review of PR #8, 25 Nov 2026.)

Each question has a call cap by route path: the Level 2 path makes 1 call, the two-year
path at most 4, the many-companies path at most 30.

The AI router (M5) makes one more call per Level 3 question. It has its own counter
(`CallCounter("route")`, cap 1), apart from the path's cap, so it never takes the Level 2
path's one call (specs/004-ai-router research R5). Its cost goes through the same budget.
"""
import json
import math
from contextlib import contextmanager
from pathlib import Path

# The repository root: this file is src/procrisk/agent/budget.py. The project is run from
# a checkout, not installed as a package.
PRICES_FILE = Path(__file__).resolve().parents[3] / "config" / "prices.json"
CALL_CAPS = {"level2": 1, "two_years": 4, "many": 30}
ROUTER_CALL_CAP = 1   # the AI router's one call per question, counted apart from CALL_CAPS


class CapReached(Exception):
    """A call would pass the run's spending cap or the question's call cap."""


class RunCapReached(CapReached):
    """A call could pass the run's spending cap. The run stops."""


class WorstCaseExceeded(Exception):
    """A call cost more than the worst case it reserved."""


def load_prices(path: Path = PRICES_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["models"]


class _Reservation:
    def __init__(self):
        self.tokens = None

    def record(self, input_tokens: int, output_tokens: int) -> None:
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("token counts cannot be negative")
        self.tokens = (input_tokens, output_tokens)


class RunBudget:
    def __init__(self, cap_usd: float, prices: dict | None = None):
        self.prices = prices if prices is not None else load_prices()
        self._cap = round(cap_usd * 1_000_000)
        self._spent = 0
        self._reserved = 0

    @property
    def spent_usd(self) -> float:
        return self._spent / 1_000_000

    @property
    def reserved_usd(self) -> float:
        return self._reserved / 1_000_000

    def cost_micro(self, model: str, input_tokens: int, output_tokens: int) -> int:
        """Cost in whole micro-dollars, rounded up. Prices are USD per million tokens, so
        tokens x price is micro-dollars. KeyError for a model without a recorded price."""
        p = self.prices[model]
        return math.ceil(input_tokens * p["input_per_million"] + output_tokens * p["output_per_million"])

    @contextmanager
    def reserve(self, model: str, worst_input: int, worst_output: int):
        worst = self.cost_micro(model, worst_input, worst_output)
        if self._spent + self._reserved + worst > self._cap:
            raise RunCapReached(f"a {model} call could pass the run cap of USD {self._cap / 1e6:.2f} "
                             f"(spent USD {self.spent_usd:.6f}, reserved USD {self.reserved_usd:.6f})")
        self._reserved += worst
        r = _Reservation()
        try:
            yield r
        finally:
            self._reserved -= worst
            real = worst if r.tokens is None else self.cost_micro(model, *r.tokens)
            self._spent += real
        if real > worst:
            raise WorstCaseExceeded(f"{model} call cost {real} micro-dollars, worst case was {worst}")


class CallCounter:
    def __init__(self, path: str):
        self.cap = ROUTER_CALL_CAP if path == "route" else CALL_CAPS[path]  # KeyError for an unknown path
        self.used = 0

    @property
    def left(self) -> int:
        return self.cap - self.used

    def take(self) -> None:
        if self.used >= self.cap:
            raise CapReached(f"call cap of {self.cap} reached for this question")
        self.used += 1
