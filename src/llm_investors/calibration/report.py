"""`calibrate`: write results/calibration/{prices,attributes}.json and the figures (plan §5.6).

    calibrate

Reads the licensed TEJ export and the TWSE age table once (both git-ignored). The price generator
and the persona builder read only the JSON files written here, which are also git-ignored
because they are derived from licensed data.
"""
from __future__ import annotations

import json

import numpy as np

from llm_investors.analysis import style
from llm_investors.envs.market import REGIMES, price_path
from llm_investors.paths import ROOT

from . import attributes, prices, sources

OUT = ROOT / "results" / "calibration"


def _figures(p: dict, extra: dict, market_seed: int):
    import matplotlib.pyplot as plt
    from scipy import stats
    style.apply()
    fig_dir = OUT / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    blue, orange = style.SERIES[0], style.SERIES[1]

    # σ pool histogram
    fig, ax = plt.subplots(figsize=(6, 3.4))
    ax.hist(extra["pool"], bins=50, color=blue, zorder=2)
    med = p["sigma_summary"]["median"]
    ax.axvline(med, color=style.INK_2, linewidth=1)
    ax.text(med, ax.get_ylim()[1] * 0.95, f"  median {med:.3f}", color=style.INK_2, va="top")
    ax.set_xlabel("monthly log-return σ per stock")
    ax.set_ylabel("stocks")
    ax.set_title(f"Base σ pool: {p['sigma_summary']['n']} stocks", loc="left")
    fig.tight_layout()
    fig.savefig(fig_dir / "sigma_hist.png")
    plt.close(fig)

    # standardized returns vs simulated
    z, sim = extra["z"], extra["sim"]
    zs = ((sim - sim.mean(0)) / sim.std(0, ddof=1)).ravel()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.6))
    bins = np.linspace(-5, 5, 51)
    a1.hist(z, bins=bins, density=True, color=blue, alpha=0.75, label="TEJ", zorder=2)
    a1.hist(zs, bins=bins, density=True, histtype="step", color=orange, linewidth=2,
            label="simulated", zorder=3)
    xs = np.linspace(-5, 5, 200)
    a1.plot(xs, stats.norm.pdf(xs), color=style.INK_2, linewidth=1, linestyle="--",
            label="normal")
    a1.set_title("Standardized monthly returns", loc="left")
    a1.legend()
    qs = np.linspace(0.002, 0.998, 250)
    a2.plot(stats.norm.ppf(qs), np.quantile(z, qs), "o", ms=3, color=blue, label="TEJ")
    a2.plot(stats.norm.ppf(qs), np.quantile(zs, qs), "o", ms=3, color=orange, label="simulated")
    a2.plot([-3, 3], [-3, 3], color=style.INK_2, linewidth=1, linestyle="--")
    a2.set_xlabel("normal quantile")
    a2.set_ylabel("sample quantile")
    a2.set_title(f"QQ plot (Student-t, df = {p['student_t']['df']:.2f})", loc="left")
    a2.legend()
    fig.tight_layout()
    fig.savefig(fig_dir / "returns_qq.png")
    plt.close(fig)

    # real vs simulated paths (15 months, rebased to 100)
    closes = extra["closes"]
    rng = np.random.default_rng(market_seed)
    real = []
    cols = list(closes.columns)
    rng.shuffle(cols)
    for c in cols:
        s = closes[c].dropna()
        if len(s) >= 16:
            j = rng.integers(0, len(s) - 15)
            seg = s.iloc[j:j + 16].to_numpy()
            if np.all(seg > 0):
                real.append(100 * seg / seg[0])
        if len(real) == 25:
            break
    cal = json.loads((OUT / "prices.json").read_text())
    simp = np.column_stack([price_path(k, "base", market_seed, cal=cal)[0] for k in range(5)])
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
    axes[0].plot(np.array(real).T, color=blue, alpha=0.55, linewidth=1.2)
    axes[0].set_title("TEJ: 25 random 15-month segments", loc="left")
    axes[1].plot(simp, color=orange, alpha=0.55, linewidth=1.2)
    axes[1].set_title("Simulated base paths 0-4 (25 stocks)", loc="left")
    for ax in axes:
        ax.axhline(100, color=style.INK_2, linewidth=1)
        ax.set_xlabel("month")
        ax.set_yscale("log")
    axes[0].set_ylabel("price (start = 100; unadjusted closes)")
    fig.tight_layout()
    fig.savefig(fig_dir / "paths_real_vs_sim.png")
    plt.close(fig)

    # market series with regime windows shaded
    market, w = extra["market"], extra["windows"]
    fig, ax = plt.subplots(figsize=(10, 3.6))
    x = market.index.to_timestamp()
    ax.plot(x, np.exp(market.cumsum()), color=style.INK, linewidth=1.3, label="EW market index")
    colors = {"bull": "#1baf7a", "bear": "#e34948", "sideways": "#8a8984", "high_vol": "#eb6834"}
    for cls, col in colors.items():
        for e in p["regimes"]["classes"][cls]["episodes"]:
            ax.axvspan(np.datetime64(e["from"]), np.datetime64(e["to"]) + np.timedelta64(28, "D"),
                       color=col, alpha=0.18, lw=0)
        ax.plot([], [], color=col, alpha=0.5, linewidth=8, label=cls)
    ax.set_yscale("log")
    ax.set_title("Equal-weighted market (growth of 1) with regime window episodes", loc="left")
    ax.legend(ncol=5, loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(fig_dir / "market_regimes.png")
    plt.close(fig)

    # σ pools by regime
    fig, ax = plt.subplots(figsize=(6.5, 3.4))
    pools = {"base": extra["pool"], **extra["regime_pools"]}
    ax.boxplot(list(pools.values()), tick_labels=list(pools), showfliers=False)
    ax.set_ylabel("monthly σ per stock")
    ax.set_title("σ pools by regime", loc="left")
    fig.tight_layout()
    fig.savefig(fig_dir / "sigma_pools_by_regime.png")
    plt.close(fig)

    # example simulated paths per regime
    fig, axes = plt.subplots(1, 5, figsize=(14, 3), sharey=True)
    first = {"base": 0, "bull": 100, "bear": 200, "sideways": 300, "high_vol": 400}
    for ax, reg in zip(axes, REGIMES):
        pr = price_path(first[reg], reg, market_seed, cal=cal)[0]
        ax.plot(pr, linewidth=1.2)
        ax.axhline(100, color=style.INK_2, linewidth=1)
        ax.set_title(f"{reg}, path {first[reg]}", loc="left")
        ax.set_xlabel("month")
    axes[0].set_ylabel("price")
    fig.tight_layout()
    fig.savefig(fig_dir / "example_paths_by_regime.png")
    plt.close(fig)


def main():
    from llm_investors.sim.common import load_config
    cfg = load_config()
    cal = cfg["calibration"]
    OUT.mkdir(parents=True, exist_ok=True)
    print("reading the TEJ export (about a minute) ...", flush=True)
    d, taiex, counts = sources.load_tej(cal["tej_path"])
    p, extra = prices.calibrate_prices(d, taiex, counts, int(cal["seed"]))
    (OUT / "prices.json").write_text(json.dumps(p, indent=1, ensure_ascii=False))
    a = attributes.calibrate_attributes(cal)
    (OUT / "attributes.json").write_text(json.dumps(a, indent=2, ensure_ascii=False))
    extra["windows"].assign(start=lambda x: x["start"].astype(str),
                            end=lambda x: x["end"].astype(str)) \
        .to_csv(OUT / "regime_windows.csv", index=False)
    extra["market"].rename("ew_market_log_return").to_frame().assign(
        month=lambda x: x.index.astype(str)).to_csv(OUT / "market_series.csv", index=False)
    _figures(p, extra, cfg["market"]["market_seed"])
    s, t, smp = p["sigma_summary"], p["student_t"], p["sample"]
    print(f"TEJ {smp['first_date']} .. {smp['last_date']}: {smp['months_used']} months, "
          f"{smp['stocks_used_in_sigma_pool']} stocks in the σ pool "
          f"({smp['stocks_used_listed']} listed, {smp['stocks_used_delisted']} delisted)")
    print(f"monthly σ: median {s['median']:.4f}, IQR {s['p25']:.4f}-{s['p75']:.4f}")
    print(f"Student-t df {t['df']:.2f}" + (f" (ON THE {t['on_bound'].upper()} BOUND: flag at G2)"
                                          if t["on_bound"] else ""))
    for c, r in p["regimes"]["classes"].items():
        print(f"  {c:<9} mu {r['mu']:+.4f}  σ median {r['sigma_pool_summary']['median']:.4f}  "
              f"windows {r.get('n_windows', '-')}, episodes {r.get('n_episodes', '-')}, "
              f"gain share {r['measurability_gain_share']:.3f}"
              + ("  FLAG" if r.get("flag") else ""))
    print(f"ages: younger {a['younger_age']} ({a['younger_age_exact']}), older {a['older_age']} "
          f"({a['older_age_exact']})")
    from llm_investors.agents import personas
    personas.ages.cache_clear()
    print(f"design table -> {personas.write_design_csv()}")
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
