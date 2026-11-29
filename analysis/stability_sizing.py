"""Sizing for a replicate (stability) run, from the existing main-run data ($0, no API calls).

    python analysis/stability_sizing.py

Answers three design questions:
  1. What does a fresh run cost? (actual costs in runs.csv, converted to the cost of a
     non-cached call)
  2. How much noise do the price paths alone add to persona-level DE measured on K paths?
     -> split-half: two disjoint sets of K paths, correlation and ICC of the 42 personas' DE.
        A replicate reuses the same paths, so this is a reference level for replicate agreement.
  3. With the no-memory arm and K paths only, what share of the main attribute effects keep
     their sign and Holm significance? This is the benchmark a replicate subset must be
     compared with.
Outputs (analysis/output/): stability_cost_options.csv, stability_split_half.csv,
stability_subset_dk.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import DK, OUT, fit, holm, load_data

RNG = np.random.default_rng(42)
CNT = ["RG", "RL", "PG", "PL"]
STRONG = ["gain:attr_mental_accounting", "gain:attr_realization_utility",
          "gain:attr_market_knowledge", "gain:attr_professional", "gain:attr_regret_aversion",
          "gain:attr_financial_literacy", "gain:attr_trading_activity"]
CALLS = {"none": 15, "log": 15, "reflect": 17}     # decision (+ reflection) calls per run
NO_MEM = ("mem_log", "mem_reflect", "gain:mem_log", "gain:mem_reflect")


def de(c):
    with np.errstate(invalid="ignore", divide="ignore"):
        return c[..., 0] / (c[..., 0] + c[..., 2]) - c[..., 1] / (c[..., 1] + c[..., 3])


def icc_2_1(Y: np.ndarray) -> float:
    """ICC(2,1), absolute agreement (McGraw & Wong 1996); Y: n personas x k measurements."""
    Y = Y[np.isfinite(Y).all(1)]
    n, k = Y.shape
    gm = Y.mean()
    msr = k * ((Y.mean(1) - gm) ** 2).sum() / (n - 1)
    msc = n * ((Y.mean(0) - gm) ** 2).sum() / (k - 1)
    sse = ((Y - Y.mean(1, keepdims=True) - Y.mean(0, keepdims=True) + gm) ** 2).sum()
    mse = sse / ((n - 1) * (k - 1))
    return (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)


def main():
    runs, _, d = load_data()

    # ---------------------------------------------------------------- 1. cost
    r = runs.copy()
    r["fresh_calls"] = r["llm_calls"] - r["cache_hits"]
    r["usd_per_call"] = r["cost_usd"] / r["fresh_calls"]
    pc = r.groupby("architecture")["usd_per_call"].agg(["mean", lambda x: x.quantile(0.95)])
    pc.columns = ["mean", "p95"]
    print("USD per fresh call\n", pc.round(6))
    run_cost = {a: (pc.loc[a, "mean"] * CALLS[a], pc.loc[a, "p95"] * CALLS[a]) for a in CALLS}

    options = []
    for name, personas, arms, K in (
            ("A-8: 42 personas x no memory x 8 paths", 42, ["none"], 8),
            ("A-10: 42 personas x no memory x 10 paths", 42, ["none"], 10),
            ("A-12: 42 personas x no memory x 12 paths", 42, ["none"], 12),
            ("B: 42 personas x 3 memory arms x 4 paths", 42, ["none", "log", "reflect"], 4),
            ("C: 20 personas x 3 memory arms x 6 paths", 20, ["none", "log", "reflect"], 6)):
        options.append({"design": name, "runs": personas * len(arms) * K,
                        "usd_mean": sum(personas * K * run_cost[a][0] for a in arms),
                        "usd_p95": sum(personas * K * run_cost[a][1] for a in arms)})
    opt = pd.DataFrame(options)
    opt.to_csv(OUT / "stability_cost_options.csv", index=False)
    print(opt.round(3).to_string(index=False))

    # ---------------------------------------------------------------- 2. split-half
    none = runs[runs["architecture"] == "none"]
    personas = sorted(none["persona"].unique())
    scen = np.sort(none["scenario"].unique())
    cube = (none.groupby(["persona", "scenario"])[CNT].sum()
            .reindex(pd.MultiIndex.from_product([personas, scen]), fill_value=0)
            .to_numpy().reshape(len(personas), len(scen), 4))
    sh = []
    for K in (5, 6, 8, 10):
        rs, iccs = [], []
        for _ in range(500):
            p = RNG.permutation(len(scen))
            a, b = de(cube[:, p[:K]].sum(1)), de(cube[:, p[K:2 * K]].sum(1))
            ok = np.isfinite(a) & np.isfinite(b)
            rs.append(np.corrcoef(a[ok], b[ok])[0, 1])
            iccs.append(icc_2_1(np.column_stack([a, b])))
        sh.append({"paths_K": K, "corr_median": np.median(rs), "corr_p05": np.percentile(rs, 5),
                   "corr_p95": np.percentile(rs, 95), "icc21_median": np.median(iccs)})
    sh = pd.DataFrame(sh)
    sh.to_csv(OUT / "stability_split_half.csv", index=False)
    print("\nSplit-half (no-memory arm, 42 personas, disjoint path sets)\n",
          sh.round(3).to_string(index=False))

    # ---------------------------------------------------------------- 3. subset d_k retention
    dn = d[d["architecture"] == "none"]
    full = fit(dn, ["scenario"], drop=NO_MEM)
    full_sign = {t: np.sign(full.beta[full.names.index(t)]) for t in DK}
    sub = []
    for K in (8, 10, 12):
        keep = []
        for _ in range(200):
            S = RNG.choice(scen, K, replace=False)
            f = fit(dn[dn["scenario"].isin(S)], ["scenario"], drop=NO_MEM)
            p = f.pvalues()
            ph = holm(np.array([p[f.names.index(t)] for t in DK]))
            ok = [np.sign(f.beta[f.names.index(t)]) == full_sign[t] and ph[DK.index(t)] < 0.05
                  for t in STRONG]
            keep.append(np.mean(ok))
        sub.append({"paths_K": K, "share_retained_mean": np.mean(keep),
                    "share_retained_p10": np.percentile(keep, 10)})
    sub = pd.DataFrame(sub)
    sub.to_csv(OUT / "stability_subset_dk.csv", index=False)
    print("\nNo-memory subsets: share of 7 main attributes keeping sign and Holm significance\n",
          sub.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
