"""Figures of the final analysis (plan §8.5): one colour-blind-safe style (analysis/style.py)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from llm_investors.agents.personas import BACKGROUNDS, FACTOR_KEYS

from . import style


def _save(fig, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path)
    import matplotlib.pyplot as plt
    plt.close(fig)


def make_all(out, combined: dict, tests: dict, dss: dict):
    import matplotlib.pyplot as plt
    style.apply()
    fd = out / "figures"
    names = {r: d.name for r, d in dss.items()}
    cells = combined.get("cells")
    # 1. cell DE by arm
    if cells is not None and "A" in names:
        c = cells[(cells["dataset"] == names["A"]) & (cells["method"] == "odean")
                  & (cells["arm"] != "all")]
        if not c.empty:
            fig, ax = plt.subplots(figsize=(7.5, 3.6))
            groups = list(dict.fromkeys(c["group"]))
            arms = list(dict.fromkeys(c["arm"]))
            w = 0.8 / len(arms)
            for i, arm in enumerate(arms):
                s = c[c["arm"] == arm].set_index("group").reindex(groups)
                x = np.arange(len(groups)) + i * w
                ax.bar(x, s["DE"], w, color=style.ARCH_COLORS.get(arm), label=arm, zorder=2)
                ax.errorbar(x, s["DE"], yerr=[s["DE"] - s["DE_lo"], s["DE_hi"] - s["DE"]],
                            fmt="none", ecolor=style.INK_2, lw=1, zorder=3)
            ax.set_xticks(np.arange(len(groups)) + w * (len(arms) - 1) / 2, groups)
            ax.axhline(0, color=style.INK_2, lw=1)
            ax.set_ylabel("DE = PGR − PLR (Odean)")
            ax.set_title("Disposition effect by group and memory arm (Batch A)", loc="left")
            ax.legend()
            _save(fig, fd / "cells_by_arm.png")
    fe = combined.get("factor_effects")
    if fe is not None:
        f = fe[(fe["arm"] == "none") & (fe["method"] == "odean")]
        # 2. forest plot, A and B side by side
        sets = [(r, f[f["dataset"] == names[r]].set_index("factor").reindex(FACTOR_KEYS))
                for r in ("A", "B") if r in names and (f["dataset"] == names[r]).any()]
        if sets:
            fig, ax = plt.subplots(figsize=(7.5, 7))
            y = np.arange(len(FACTOR_KEYS))[::-1]
            ax.axvspan(-0.03, 0.03, color=style.GRID, alpha=0.6, zorder=0, label="±0.03")
            for i, (r, s) in enumerate(sets):
                yy = y + (0.18 if i == 0 else -0.18)
                col = style.SERIES[i]
                ax.errorbar(s["dDE_raw"], yy, xerr=[s["dDE_raw"] - s["dDE_lo"],
                                                   s["dDE_hi"] - s["dDE_raw"]],
                            fmt="o", color=col, ms=4, lw=1, label=f"Batch {r}")
                if "p_holm" in s:
                    sig = s["p_holm"] < 0.05
                    ax.plot(s["dDE_raw"][sig], yy[sig.to_numpy()], "*", color=col, ms=10)
            ax.axvline(0, color=style.INK_2, lw=1)
            ax.set_yticks(y, FACTOR_KEYS)
            ax.set_xlabel("ΔDE (level 1 − level 0), none arm, Odean; * Holm p < 0.05")
            ax.set_title("Factor effects on the disposition effect", loc="left")
            ax.legend(loc="lower right")
            _save(fig, fd / "forest_factors.png")
        # 4. A vs B scatter
        if len(sets) == 2:
            a, b = sets[0][1]["dDE_raw"], sets[1][1]["dDE_raw"]
            fig, ax = plt.subplots(figsize=(4.6, 4.4))
            ax.scatter(a, b, color=style.SERIES[0], zorder=2)
            lim = np.nanmax(np.abs(np.r_[a, b])) * 1.1 or 0.1
            ax.plot([-lim, lim], [-lim, lim], color=style.INK_2, lw=1, ls="--")
            ax.set_xlabel("ΔDE Batch A")
            ax.set_ylabel("ΔDE Batch B")
            ax.set_title("Factor ΔDE: A vs B (none arm)", loc="left")
            _save(fig, fd / "a_vs_b.png")
    # 3. wording pairs
    wt = combined.get("wording_test")
    if wt is not None and "A" in names:
        w = wt[(wt["dataset"] == names["A"]) & (wt["arm"] == "none") & (wt["method"] == "odean")]
        if not w.empty:
            fig, ax = plt.subplots(figsize=(6.5, 3.4))
            x = np.arange(len(w))
            for i, (col, lab) in enumerate((("original", "original"), ("feelings", "feelings only"))):
                v = w[f"dDE_{col}"].to_numpy()
                ax.bar(x + i * 0.38, v, 0.38, color=style.SERIES[i], label=lab, zorder=2)
                ax.errorbar(x + i * 0.38, v, yerr=[v - w[f"{col}_lo"], w[f"{col}_hi"] - v],
                            fmt="none", ecolor=style.INK_2, lw=1)
            ax.set_xticks(x + 0.19, w["preference"])
            ax.axhline(0, color=style.INK_2, lw=1)
            ax.set_ylabel("ΔDE")
            ax.set_title("Original vs feelings-only wording (none arm)", loc="left")
            ax.legend()
            _save(fig, fd / "wording_pairs.png")
    # 5. beliefs vs C0
    bl = combined.get("beliefs")
    for bg in BACKGROUNDS:
        if bl is None or "A" not in names:
            break
        b = bl[(bl["dataset"] == names["A"]) & (bl["method"] == "odean") & (bl["arm"] != "all")
               & (bl["background"] == bg)]
        if not b.empty:
            fig, ax = plt.subplots(figsize=(7, 3.6))
            beliefs = list(dict.fromkeys(b["belief"]))
            arms = list(dict.fromkeys(b["arm"]))
            wdt = 0.8 / len(arms)
            for i, arm in enumerate(arms):
                s = b[b["arm"] == arm].set_index("belief").reindex(beliefs)
                x = np.arange(len(beliefs)) + i * wdt
                ax.bar(x, s["dDE"], wdt, color=style.ARCH_COLORS.get(arm), label=arm, zorder=2)
                ax.errorbar(x, s["dDE"], yerr=[s["dDE"] - s["dDE_lo"], s["dDE_hi"] - s["dDE"]],
                            fmt="none", ecolor=style.INK_2, lw=1)
            ax.set_xticks(np.arange(len(beliefs)) + wdt * (len(arms) - 1) / 2, beliefs,
                          rotation=15)
            ax.axhline(0, color=style.INK_2, lw=1)
            ax.set_ylabel(f"DE(belief) − DE({bg})")
            ax.set_title(f"Belief group vs {bg}, paired over paths (Batch A)", loc="left")
            ax.legend()
            _save(fig, fd / f"beliefs_vs_{bg.lower()}.png")
    # 6. predicted vs observed (Batch B)
    oos = (tests.get("rq3_out_of_sample") or {}).get("odean")
    if oos:
        ids = list(oos["predicted"])
        p = np.array([oos["predicted"][i] for i in ids])
        o = np.array([oos["observed"][i] for i in ids])
        fig, ax = plt.subplots(figsize=(4.6, 4.4))
        ax.scatter(p, o, color=style.SERIES[0], zorder=2)
        lo, hi = np.nanmin(np.r_[p, o]), np.nanmax(np.r_[p, o])
        ax.plot([lo, hi], [lo, hi], color=style.INK_2, lw=1, ls="--")
        ax.set_xlabel("predicted DE (Batch A model)")
        ax.set_ylabel("observed DE (Batch B)")
        ax.set_title(f"Out of sample: slope {oos['slope']:.2f}, R² {oos['r2']:.2f}", loc="left")
        _save(fig, fd / "predicted_vs_observed_B.png")
    # 7. DE by regime
    rc_path = out / "regimes_cells.csv"
    if rc_path.exists():
        rc = pd.read_csv(rc_path)
        rc = rc[rc["method"] == "odean"]
        if rc["regime"].nunique() > 1:
            fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
            regs = list(dict.fromkeys(rc["regime"]))
            for ax, m in zip(axes, ("DE", "PGR", "PLR")):
                for i, g in enumerate(("C0", "C1", "N0", "N1", "balanced")):
                    s = rc[rc["group"] == g].set_index("regime").reindex(regs)
                    if s[m].isna().all():
                        continue
                    ax.errorbar(np.arange(len(regs)) + (i - 2) * 0.12, s[m],
                                yerr=[s[m] - s[f"{m}_lo"], s[f"{m}_hi"] - s[m]], fmt="o",
                                color=style.SERIES[i], label=g, ms=4, lw=1)
                ax.set_xticks(range(len(regs)), regs, rotation=20)
                ax.set_title(m, loc="left")
            axes[0].legend()
            _save(fig, fd / "de_by_regime.png")
    # 8. replicate scatter
    icc_path = out / "replicate_icc.json"
    if icc_path.exists():
        icc = json.loads(icc_path.read_text())["odean"]
        x = np.array(icc["per_persona"]["original"], float)
        y = np.array(icc["per_persona"]["replicate"], float)
        fig, ax = plt.subplots(figsize=(4.6, 4.4))
        ax.scatter(x, y, color=style.SERIES[0], s=14, zorder=2)
        lo, hi = np.nanmin(np.r_[x, y]), np.nanmax(np.r_[x, y])
        ax.plot([lo, hi], [lo, hi], color=style.INK_2, lw=1, ls="--")
        ax.set_xlabel("DE original (none arm)")
        ax.set_ylabel("DE replicate")
        ax.set_title(f"Replicate: ICC(2,1) {icc['icc21']:.2f}", loc="left")
        _save(fig, fd / "replicate_scatter.png")
    # 9. Sol vs Luna
    cm = (tests.get("rq2_cross_model") or {}).get("odean")
    if cm:
        ids = cm["personas"]
        x = np.array([cm["luna_DE"][i] if cm["luna_DE"][i] is not None else np.nan for i in ids])
        y = np.array([cm["sol_DE"][i] if cm["sol_DE"][i] is not None else np.nan for i in ids])
        fig, ax = plt.subplots(figsize=(4.6, 4.4))
        ax.scatter(x, y, color=style.SERIES[1], zorder=2)
        for i, t in enumerate(ids):
            ax.annotate(t, (x[i], y[i]), fontsize=7, color=style.INK_2)
        ax.set_xlabel("DE gpt-6-luna")
        ax.set_ylabel("DE gpt-6.2-sol")
        ax.set_title(f"Cross-model: Spearman {cm['spearman']:.2f}", loc="left")
        _save(fig, fd / "sol_vs_luna.png")
