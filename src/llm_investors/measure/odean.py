"""PGR / PLR / disposition effect (plan §8.1).

Each observation is one position held before that period's trades:
    {"period", "price", "avg_cost", "sold"}   (+ identifiers)
A sold position at a gain is RG, at a loss RL; an unsold one PG or PL; a position at exactly
its cost is skipped. Odean (1998) counting uses only months in which the agent sold something
(sale_months_only=True, the headline); Barber et al. (2007) counting uses all months with a
position. PGR is undefined when RG + PG = 0 and PLR when RL + PL = 0; DE is then missing,
never 0.
"""
from __future__ import annotations

from collections import Counter


def counts(obs: list[dict], sale_months_only: bool = True) -> Counter:
    c = Counter(RG=0, RL=0, PG=0, PL=0)
    sale_months = {o["period"] for o in obs if o["sold"]}
    for o in obs:
        if sale_months_only and o["period"] not in sale_months:
            continue
        if o["price"] == o["avg_cost"]:
            continue
        c[("R" if o["sold"] else "P") + ("G" if o["price"] > o["avg_cost"] else "L")] += 1
    return c


def ratios(c) -> dict:
    rg, rl, pg, pl = (int(c[k]) for k in ("RG", "RL", "PG", "PL"))
    pgr = rg / (rg + pg) if rg + pg else None
    plr = rl / (rl + pl) if rl + pl else None
    return {"RG": rg, "RL": rl, "PG": pg, "PL": pl, "PGR": pgr, "PLR": plr,
            "DE": pgr - plr if pgr is not None and plr is not None else None,
            "Ratio": pgr / plr if pgr is not None and plr else None}


def disposition(obs: list[dict], sale_months_only: bool = True) -> dict:
    return ratios(counts(obs, sale_months_only))
