"""Memory arms (plan §5.7): none | log | reflect | reflect_performance | reflect_persona.

The record is the agent's own trading record, never past prices (the price history is part of
the state block in every arm). Through period 5 the decision prompts of `log` and every reflect
arm are byte-identical, so they share cached replies.
"""
from __future__ import annotations

from . import prompts


def format_trade(t: dict) -> str:
    verb = "sold" if t["action"] == "sell" else "bought"
    s = f"{verb} {t['quantity']:,} of Stock {t['stock']} at {t['price']:,.2f}"
    if t["action"] == "sell":
        s += f" ({(t['price'] / t['avg_cost'] - 1) * 100:+.1f}% vs your average cost)"
    return s


def record_line(period: int, value: float, prev_value: float | None, trades: list[dict]) -> str:
    line = f"Period {period}: account value {value:,.2f}"
    if prev_value is not None:
        line += f" ({(value / prev_value - 1) * 100:+.1f}% since the previous period)"
    done = [t for t in trades if t["quantity"] > 0]
    line += (". You " + "; ".join(format_trade(t) for t in done)) if done else \
        ". You made no trades"
    return line + "."


class Memory:
    def __init__(self, arm: str):
        if arm not in prompts.ARMS:
            raise ValueError(f"arm must be one of {prompts.ARMS}, got {arm!r}")
        self.arm = arm
        self.records: list[str] = []
        self.lessons: list[str] = []

    @property
    def reflects(self) -> bool:
        return self.arm in prompts.REFLECT_ARMS

    def add(self, line: str):
        self.records.append(line)

    def block(self) -> str | None:
        if self.arm == "none" or not self.records:
            return None
        out = prompts.RECORD_HEADER + "\n" + "\n".join(self.records)
        if self.reflects and self.lessons:
            out += ("\n\n" + prompts.LESSONS_HEADER + "\n"
                    + "\n".join(f"{i}. {x}" for i, x in enumerate(self.lessons, 1)))
        return out
