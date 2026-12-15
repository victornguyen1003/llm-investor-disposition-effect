"""Cost tracking and budget enforcement (plan §4.3, §9).

The overall cap applies to the total `paid_usd` in the shared reply cache, so all collaborators
share one budget. Each paid stage also has a stage limit, which applies to its budget group
(e.g. `final_A` covers stages 7.1 and 7.4 together); the group's earlier spend is read from the
cache too, so resuming a stopped stage does not reset its limit.
"""
from __future__ import annotations

import threading


def price_usage(prices: dict, usage: dict) -> float:
    """USD for one response's usage, with prices per 1M tokens."""
    inp, cached = usage.get("input_tokens", 0), usage.get("cached_input_tokens", 0)
    cached_price = prices.get("cached_input", prices["input"])
    return ((inp - cached) * prices["input"] + cached * cached_price
            + usage.get("output_tokens", 0) * prices["output"]) / 1e6


class BudgetExceeded(RuntimeError):
    pass


class CostTracker:
    def __init__(self, cap_usd: float, prices: dict | None, spent_before: float = 0.0,
                 stage_limit: float | None = None, group_spent_before: float = 0.0):
        self.cap = float(cap_usd)
        self.prices = prices
        self.stage_limit = None if stage_limit is None else float(stage_limit)
        self.spent_before = float(spent_before)
        self.group_spent_before = float(group_spent_before)
        self.lock = threading.Lock()
        self.reserved = 0.0
        self.session = {"spent_usd": 0.0, "api_calls": 0, "cache_hits": 0, "input_tokens": 0,
                        "cached_input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0}

    @property
    def spent(self) -> float:
        return self.spent_before + self.session["spent_usd"]

    @property
    def group_spent(self) -> float:
        return self.group_spent_before + self.session["spent_usd"]

    def price(self, usage: dict) -> float:
        return price_usage(self.prices, usage)

    def worst_case(self, prompt_chars: int, max_output_tokens: int) -> float:
        # ~3 characters per token is a deliberately high token estimate.
        return (prompt_chars / 3 * self.prices["input"]
                + max_output_tokens * self.prices["output"]) / 1e6

    def reserve(self, amount: float) -> float:
        with self.lock:
            if self.spent + self.reserved + amount > self.cap:
                raise BudgetExceeded(f"budget cap ${self.cap:.2f} reached (spent "
                                     f"${self.spent:.4f}, in flight ${self.reserved:.4f})")
            if self.stage_limit is not None and \
                    self.group_spent + self.reserved + amount > self.stage_limit:
                raise BudgetExceeded(f"stage limit ${self.stage_limit:.2f} reached (budget "
                                     f"group spent ${self.group_spent:.4f}, in flight "
                                     f"${self.reserved:.4f})")
            self.reserved += amount
        return amount

    def settle(self, reservation: float, usage: dict | None) -> float:
        cost = self.price(usage) if usage else 0.0
        with self.lock:
            self.reserved -= reservation
            if usage:
                s = self.session
                s["spent_usd"] += cost
                s["api_calls"] += 1
                for k in ("input_tokens", "cached_input_tokens", "output_tokens",
                          "reasoning_tokens"):
                    s[k] += usage.get(k, 0)
        return cost

    def hit(self):
        with self.lock:
            self.session["cache_hits"] += 1

    def summary(self) -> dict:
        with self.lock:
            return {**self.session, "spent_total_usd": round(self.spent, 6), "cap_usd": self.cap,
                    "stage_limit_usd": self.stage_limit,
                    "group_spent_usd": round(self.group_spent, 6)}
