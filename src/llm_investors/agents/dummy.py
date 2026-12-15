"""Rule-based dummy agent for pipeline checks (plan §6.5). No API, no cost.

Its probability of selling a winner rises with `realization_utility`, `mental_accounting`, the
reversal belief and the C1 cue, and falls with `professional` and the momentum belief, so
`analyze-final` has known signs to recover. It sometimes sends a malformed reply, so the
correction and fallback paths run too. Every draw is seeded by run, period and call number (and
the replicate id), so dummy runs are reproducible.
"""
from __future__ import annotations

import json
import random

from llm_investors.agents.personas import CUE_KINDS

SELL_GAIN_BASE = 0.22
SELL_LOSS = 0.12
EFFECTS = {"realization_utility": 0.15, "mental_accounting": 0.10, "professional": -0.12}
BELIEF_EFFECTS = {"reversal": 0.15, "momentum": -0.12}
C1_EFFECT = 0.30
MALFORMED_RATE = 0.03

REASONS = [
    "Stock A is up since I bought it, so I lock in part of the gain and keep the rest.",
    "Prices move randomly, so I keep most positions and do not chase past moves.",
    "Two stocks are below my average cost; I hold them and wait for a recovery.",
    "I rebalance toward the stocks with the better trend and keep some cash.",
]


def sell_gain_prob(persona: dict) -> float:
    p = SELL_GAIN_BASE + sum(v * persona["levels"].get(k, 0) for k, v in EFFECTS.items())
    p += BELIEF_EFFECTS.get(persona.get("belief") or "", 0.0)
    p += C1_EFFECT * (persona["kind"] in CUE_KINDS)                 # the cue is in these texts
    return min(0.95, max(0.02, p))


def policy(run_id: str, t: int, acct, px: dict, persona: dict, replicate: int | None = None):
    """(reply(), lessons()) callables for one period."""
    calls = {"n": 0}
    p_gain = sell_gain_prob(persona)

    def reply() -> str:
        rng = random.Random(f"{run_id}|{t}|{calls['n']}|{replicate}")
        calls["n"] += 1
        if calls["n"] == 1 and rng.random() < MALFORMED_RATE:
            return '{"reasoning": "", "orders": [{"stock": "A"'       # malformed on purpose
        orders = []
        for s, pos in acct.pos.items():
            ret = px[s] / pos.avg_cost - 1 if pos.shares else 0.0
            if pos.shares and ret > 0 and rng.random() < p_gain:
                orders.append({"stock": s, "action": "sell", "quantity": max(1, pos.shares // 2)})
            elif pos.shares and ret < 0 and rng.random() < SELL_LOSS:
                orders.append({"stock": s, "action": "sell", "quantity": pos.shares})
            elif rng.random() < 0.15:
                orders.append({"stock": s, "action": "buy", "quantity": rng.randint(5, 60)})
            else:
                orders.append({"stock": s, "action": "hold", "quantity": 0})
            orders[-1]["reason"] = "rule"
        return json.dumps({"reasoning": rng.choice(REASONS), "orders": orders})

    def lessons() -> str:
        return json.dumps({"lessons": ["Gains can disappear quickly.",
                                       "Be patient with positions that are down.",
                                       "Keep some cash for opportunities."]})
    return reply, lessons
