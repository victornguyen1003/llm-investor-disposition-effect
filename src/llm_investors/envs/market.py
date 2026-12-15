"""Market and account (plan §5.1-§5.2): calibrated price paths by regime, a cash + 5-stock
brokerage account, and the state block shown to the agent."""
from __future__ import annotations

import functools
import json
from dataclasses import dataclass, field

import numpy as np

from llm_investors.paths import ROOT

LABELS = ["A", "B", "C", "D", "E"]
REGIMES = ("base", "bull", "bear", "sideways", "high_vol")


# --------------------------------------------------------------------------- paths
@functools.lru_cache(maxsize=4)
def load_calibration(path: str = "results/calibration/prices.json") -> dict:
    p = ROOT / path
    if not p.exists():
        raise FileNotFoundError(f"{p} not found: run `calibrate` first (every price parameter "
                                "is derived from the TEJ data)")
    return json.loads(p.read_text())


def regime_params(cal: dict, regime: str) -> tuple[float, np.ndarray, float]:
    """(mu_r, sigma pool, df) for a regime, all read from the calibration file."""
    df = float(cal["student_t"]["df"])
    if regime == "base":
        return 0.0, np.asarray(cal["sigma_monthly"], float), df
    r = cal["regimes"]["classes"][regime]
    pool = cal["sigma_monthly"] if r["sigma_pool"] == "base" else r["sigma_pool"]
    return float(r["mu"]), np.asarray(pool, float), df


def simulate_log_returns(rng: np.random.Generator, sigma_pool, df: float, n_stocks: int,
                         periods: int, mu: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """mu + sigma_i * eps_t, shape (periods, n_stocks); each stock draws its sigma from the pool,
    eps is Student-t(df) scaled to unit variance."""
    sig = rng.choice(np.asarray(sigma_pool, dtype=float), size=n_stocks, replace=True)
    eps = rng.standard_t(df, size=(periods, n_stocks)) * np.sqrt((df - 2) / df)
    return mu + eps * sig, sig


def price_path(k: int, regime: str, market_seed: int, periods: int = 15, n_stocks: int = 5,
               start: float = 100.0, cal: dict | None = None) -> tuple[np.ndarray, dict]:
    """Prices (periods + 1, n_stocks), rounded to 2 decimals, and the path's metadata. Path k
    always uses the RNG seed market_seed + k."""
    cal = cal or load_calibration()
    mu, pool, df = regime_params(cal, regime)
    rng = np.random.default_rng(market_seed + k)
    r, sig = simulate_log_returns(rng, pool, df, n_stocks, periods, mu)
    prices = np.round(start * np.exp(np.vstack([np.zeros(n_stocks), np.cumsum(r, axis=0)])), 2)
    return prices, {"path": k, "seed": market_seed + k, "regime": regime, "mu": mu,
                    "sigmas": [round(float(x), 6) for x in sig], "df": df}


# --------------------------------------------------------------------------- account
@dataclass
class Position:
    shares: int
    avg_cost: float
    opened: int


@dataclass
class Account:
    cash: float
    pos: dict[str, Position] = field(default_factory=dict)

    @classmethod
    def initial(cls, cash: float = 50_000.0, shares: int = 100, price: float = 100.0):
        return cls(cash, {s: Position(shares, price, 0) for s in LABELS})

    def value(self, px: dict) -> float:
        return self.cash + sum(p.shares * px[s] for s, p in self.pos.items())

    def execute(self, orders: list[dict], px: dict, t: int):
        """Sells first (their cash funds buys), then buys, all at today's price. A sell above the
        shares held is clipped to the shares held. If the buys together cost more than the cash
        after the sells, every buy is scaled by cash / total cost and rounded down, so no stock
        is favoured by its label. Returns (trades, rejected); every clipped order is in
        `rejected`."""
        trades, rejected = [], []
        for o in orders:
            if o["action"] != "sell" or o["quantity"] <= 0:
                continue
            s, q, pos = o["stock"], o["quantity"], self.pos[o["stock"]]
            qe = min(q, pos.shares)
            if qe < q:
                rejected.append({"stock": s, "action": "sell", "requested": q, "executed": qe,
                                 "reason": "sell exceeds shares held"})
            if qe:
                trades.append({"stock": s, "action": "sell", "quantity": qe, "price": px[s],
                               "avg_cost": pos.avg_cost})
                self.cash += qe * px[s]
                pos.shares -= qe
        buys = [o for o in orders if o["action"] == "buy" and o["quantity"] > 0]
        total = sum(o["quantity"] * px[o["stock"]] for o in buys)
        scale = min(1.0, self.cash / total) if total > 0 else 1.0
        for o in buys:
            s, q, pos = o["stock"], o["quantity"], self.pos[o["stock"]]
            qe = q if scale >= 1.0 else int(np.floor(q * scale + 1e-9))
            if qe < q:
                rejected.append({"stock": s, "action": "buy", "requested": q, "executed": qe,
                                 "reason": "buys exceed available cash (scaled)"})
            if qe == 0:
                continue
            p = px[s]
            before = pos.avg_cost
            if pos.shares == 0:
                pos.avg_cost, pos.opened = p, t
            else:
                pos.avg_cost = (pos.shares * pos.avg_cost + qe * p) / (pos.shares + qe)
            pos.shares += qe
            self.cash -= qe * p
            trades.append({"stock": s, "action": "buy", "quantity": qe, "price": p,
                           "avg_cost": before})
        if self.cash < 0:          # floating-point dust only; a real overdraft is a bug
            assert self.cash > -1e-6, self.cash
            self.cash = 0.0
        return trades, rejected


# --------------------------------------------------------------------------- state block
def state_block(t: int, T: int, acct: Account, prices: np.ndarray) -> str:
    """prices: the whole path (T + 1, 5); the agent sees months 0 .. t-1 and today (t)."""
    px = {s: float(prices[t, i]) for i, s in enumerate(LABELS)}
    rows = ["stock | shares | average cost | price today | gain/loss vs average cost"]
    for s, pos in acct.pos.items():
        p = px[s]
        if pos.shares > 0:
            rows.append(f"Stock {s} | {pos.shares:,} | {pos.avg_cost:,.2f} | {p:,.2f} | "
                        f"{(p / pos.avg_cost - 1) * 100:+.1f}%")
        else:
            rows.append(f"Stock {s} | 0 | - | {p:,.2f} | -")
    out = (f"Period {t} of {T}.\nCash: {acct.cash:,.2f}\n" + "\n".join(rows)
           + f"\nAccount value: {acct.value(px):,.2f}")
    hist = ["Price history:",
            "stock | " + " | ".join([f"month {k}" for k in range(t)] + ["today"])]
    for i, s in enumerate(LABELS):
        hist.append(f"Stock {s} | " + " | ".join(f"{prices[k, i]:,.2f}" for k in range(t + 1)))
    return out + "\n\n" + "\n".join(hist)


def observations(t: int, before: dict, px: dict, sold: set, drawdown: float) -> list[dict]:
    """Position observations (plan §5.1): one row per position held before this period's
    trades."""
    out = []
    for s, (sh, c, op) in before.items():
        out.append({"period": t, "stock": s, "shares": sh, "avg_cost": round(c, 6),
                    "price": px[s], "ret": px[s] / c - 1,
                    "gain": None if px[s] == c else int(px[s] > c), "sold": int(s in sold),
                    "holding_period": t - op, "drawdown": drawdown,
                    "sale_month": int(bool(sold))})
    return out
