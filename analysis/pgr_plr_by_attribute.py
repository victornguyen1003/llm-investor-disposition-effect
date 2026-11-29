"""PGR, PLR and DE at each level of each persona attribute, with the raw and controlled change
in DE.

    python analysis/pgr_plr_by_attribute.py     (run robustness_specs.py first: it reads d_k)

Outputs (analysis/output/):
  pgr_plr_table.csv / .md   per attribute, level 0 and level 1: PGR, PLR, DE (path-bootstrap
                            95% CI); raw change in DE (CI); controlled change in DE = d_k (CI)
  pgr_plr_figure.png        three panels: PGR, PLR, change in DE (raw vs controlled)

Method
- PGR and PLR use Odean's counts on sale days only: RG/RL/PG/PL are summed over all persona
  runs in a group before taking ratios (pooled), memory arms combined.
- 95% CIs: cluster bootstrap over price paths (B = 2000). Each draw resamples the 20 paths
  once and recomputes level 0, level 1 and their difference from the same draw, so the CI of
  the difference reflects that both levels share the same paths.
- Controlled change in DE = d_k from the main specification (S1, clustered by path): the
  effect of switching attribute k from 0 to 1 on P(sell | gain) - P(sell | loss), holding the
  other attributes, the memory arm and the controls fixed.
"""
from __future__ import annotations

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import ATTRIBUTE_KEYS, CAT, CATS, LABEL, OUT, load_data

matplotlib.rcParams["font.family"] = ["Helvetica Neue", "Arial", "DejaVu Sans"]
matplotlib.rcParams["axes.unicode_minus"] = False

B = 2000
SEED = 0
CNT = ["RG", "RL", "PG", "PL"]

# Factual description of where the change in DE comes from (taken from the numbers in the table)
NOTE = {
    "loss_sensitivity": "PLR rises (0.04 to 0.12); DE falls.",
    "mental_accounting": "PGR rises (0.47 to 0.66) and PLR falls (0.11 to 0.05); largest d_k.",
    "regret_aversion": "PGR rises (0.47 to 0.61) and PLR falls (0.12 to 0.05).",
    "realization_utility": "Raw difference about 0; controlled effect +0.22.",
    "financial_literacy": "PGR falls (0.62 to 0.49) and PLR rises (0.06 to 0.10).",
    "experience": "Raw difference +0.10; controlled effect about 0.",
    "professional": "PGR falls (0.59 to 0.50) and PLR rises (0.06 to 0.10).",
    "age": "Small negative effect; not Holm-significant.",
    "gender": "No material difference.",
    "market_knowledge": "PLR falls (0.14 to 0.02); DE rises.",
    "trading_activity": "PGR rises (0.47 to 0.57); DE rises slightly.",
}


def path_counts(g: pd.DataFrame, scen: np.ndarray) -> np.ndarray:
    return g.groupby("scenario")[CNT].sum().reindex(scen, fill_value=0).to_numpy(float)


def ratios(c: np.ndarray):
    """c: (..., 4) array of RG, RL, PG, PL -> PGR, PLR, DE."""
    with np.errstate(invalid="ignore", divide="ignore"):
        pgr = c[..., 0] / (c[..., 0] + c[..., 2])
        plr = c[..., 1] / (c[..., 1] + c[..., 3])
    return pgr, plr, pgr - plr


def ci(x: np.ndarray) -> tuple[float, float]:
    x = x[np.isfinite(x)]
    return tuple(np.percentile(x, [2.5, 97.5])) if len(x) else (np.nan, np.nan)


def main():
    runs, _, _ = load_data()
    prof = runs[runs["persona_kind"] == "profile"]
    scen = np.sort(runs["scenario"].unique())
    idx = np.random.default_rng(SEED).integers(0, len(scen), (B, len(scen)))
    dk = pd.read_csv(OUT / "robustness_long.csv")
    dk_main = dk[dk["spec"] == "S1"].set_index("term")

    def level_stats(g):
        per = path_counts(g, scen)
        return ratios(per.sum(0)), ratios(per[idx].sum(1))

    rows = []
    for k in sorted(ATTRIBUTE_KEYS, key=lambda k: CATS.index(CAT[k])):
        a = f"attr_{k}"
        e0, b0 = level_stats(prof[prof[a] == 0])
        e1, b1 = level_stats(prof[prof[a] == 1])
        r = {"category": CAT[k], "attribute": LABEL[k], "key": k,
             "personas_L0": prof.loc[prof[a] == 0, "persona"].nunique(),
             "personas_L1": prof.loc[prof[a] == 1, "persona"].nunique()}
        for lv, e, b in (("L0", e0, b0), ("L1", e1, b1)):
            for name, i in (("PGR", 0), ("PLR", 1), ("DE", 2)):
                lo, hi = ci(b[i])
                r |= {f"{name}_{lv}": e[i], f"{name}_{lv}_lo": lo, f"{name}_{lv}_hi": hi}
        lo, hi = ci(b1[2] - b0[2])
        m = dk_main.loc[f"gain:{a}"]
        r |= {"raw_dDE": e1[2] - e0[2], "raw_dDE_lo": lo, "raw_dDE_hi": hi,
              "dk": m["coef"], "dk_lo": m["ci_lo"], "dk_hi": m["ci_hi"],
              "dk_p_holm": m["p_holm"], "note": NOTE[k]}
        rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "pgr_plr_table.csv", index=False)

    # reference rows: C0, C1, pooled personas, and the three memory arms
    ref = []
    for lab, g in (("C0 control persona", runs[runs["persona"] == "C0"]),
                   ("C1 bias-cue persona (manipulation check)", runs[runs["persona"] == "C1"]),
                   ("40 personas pooled", prof),
                   ("Personas, no memory", prof[prof["architecture"] == "none"]),
                   ("Personas, trade log", prof[prof["architecture"] == "log"]),
                   ("Personas, reflection", prof[prof["architecture"] == "reflect"])):
        e, b = level_stats(g)
        ref.append((lab, e, b))
    pd.DataFrame([{"group": lab, "PGR": e[0], "PLR": e[1], "DE": e[2],
                   "DE_lo": ci(b[2])[0], "DE_hi": ci(b[2])[1]} for lab, e, b in ref]
                 ).to_csv(OUT / "pgr_plr_reference.csv", index=False)

    # ------------------------------------------------------------- markdown table
    f = lambda x: f"{x:.2f}"                                    # noqa: E731
    fs = lambda x: f"{x:+.2f}"                                  # noqa: E731
    fci = lambda e, lo, hi: f"{fs(e)} ({fs(lo)}, {fs(hi)})"    # noqa: E731
    L = ["# PGR, PLR and disposition effect (DE) by persona attribute", "",
         "40 random personas x 3 memory arms x 20 price paths (2,400 runs); sale days only "
         "(Odean 1998). DE = PGR - PLR; parentheses: 95% cluster-bootstrap CI over price paths "
         "(B = 2,000).",
         "Controlled change in DE = d_k from the linear probability model (other attributes, "
         "memory arm and controls held fixed), SEs clustered by path; † = Holm-adjusted "
         "p < 0.05 across the 11 attributes.", "",
         "| Category | Attribute | Level 0: PGR | PLR | DE | Level 1: PGR | PLR | DE | "
         "Raw change in DE | Controlled change in DE | Note |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in t.iterrows():
        L.append(f"| {r['category']} | {r['attribute']} | {f(r['PGR_L0'])} | {f(r['PLR_L0'])} | "
                 f"{fci(r['DE_L0'], r['DE_L0_lo'], r['DE_L0_hi'])} | {f(r['PGR_L1'])} | "
                 f"{f(r['PLR_L1'])} | {fci(r['DE_L1'], r['DE_L1_lo'], r['DE_L1_hi'])} | "
                 f"{fci(r['raw_dDE'], r['raw_dDE_lo'], r['raw_dDE_hi'])} | "
                 f"{fci(r['dk'], r['dk_lo'], r['dk_hi'])}"
                 f"{'†' if r['dk_p_holm'] < 0.05 else ''} | {r['note']} |")
    L += ["", "**Reference rows**", "", "| Group | PGR (95% CI) | PLR (95% CI) | DE (95% CI) |",
          "|---|---|---|---|"]
    for lab, e, b in ref:
        L.append(f"| {lab} | {fci(e[0], *ci(b[0]))} | {fci(e[1], *ci(b[1]))} | "
                 f"{fci(e[2], *ci(b[2]))} |")
    L += ["", "Benchmark: Barber et al. (2007), Taiwanese individual investors, PGR 4.39%, "
          "PLR 1.67% (daily data). One period here is a month with a decision every period, so "
          "levels are not comparable; only directions and ratios are.",
          "", "Raw change in DE compares personas with and without the attribute directly. "
          "Attributes were drawn independently, but with 40 personas they are correlated by "
          "chance, so the raw change also picks up other attributes' effects (realization "
          "utility: raw +0.01, controlled +0.22; experience: raw +0.10, controlled 0.00)."]
    (OUT / "pgr_plr_table.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    figure(t)


def figure(t: pd.DataFrame):
    t = t.sort_values("dk").reset_index(drop=True)      # largest controlled effect on top
    y = np.arange(len(t))
    INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
    C0, C1 = "#8f8e88", "#2a78d6"          # level 0: neutral grey; level 1: blue
    RAW, CTRL = "#8f8e88", "#eb6834"       # raw: grey; controlled: orange
    fig, axes = plt.subplots(1, 3, figsize=(13, 6.2), sharey=True,
                             gridspec_kw={"width_ratios": [1, 1, 1.25], "wspace": 0.08})
    fig.patch.set_facecolor("#fcfcfb")
    panels = [("PGR: share of gains realized", "PGR"),
              ("PLR: share of losses realized", "PLR"),
              ("Change in DE from the attribute", None)]
    for ax, (title, var) in zip(axes, panels):
        ax.set_facecolor("#fcfcfb")
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(colors=INK2, length=0)
        ax.set_title(title, loc="left", fontsize=11.5, color=INK, pad=24)
        if var:
            # dumbbell: both levels on one row; the grey bar's length is the difference
            ax.hlines(y, t[f"{var}_L0"], t[f"{var}_L1"], color="#c9c7bf", lw=2.5, zorder=1)
            for lv, col, lab in (("L0", C0, "Without attribute"), ("L1", C1, "With attribute")):
                ax.plot(t[f"{var}_{lv}"], y, "o", ms=7.5, color=col, mec="#fcfcfb", mew=1.5,
                        label=lab, zorder=3)
        else:
            ax.axvline(0, color=INK2, lw=1)
            ax.axvspan(-0.03, 0.03, color="#efeeea", zorder=0)
            for lab, col, est, lo, hi, off, fill in (
                    ("Raw (direct comparison)", RAW, "raw_dDE", "raw_dDE_lo", "raw_dDE_hi", 0.16,
                     False),
                    ("Controlled for other attributes", CTRL, "dk", "dk_lo", "dk_hi", -0.16,
                     True)):
                ax.hlines(y + off, t[lo], t[hi], color=col, lw=2)
                ax.plot(t[est], y + off, "o", ms=7, color=col if fill else "#fcfcfb", mec=col,
                        mew=2, label=lab, zorder=3)
            for i, r in t.iterrows():
                if r["dk_p_holm"] < 0.05:
                    ax.text(r["dk_hi"] + 0.012, i - 0.16, "†", va="center", color=INK2,
                            fontsize=10)
        ax.legend(loc="lower left", bbox_to_anchor=(-0.01, 1.0), ncol=2, frameon=False,
                  fontsize=9, labelcolor=INK2, handletextpad=0.3, columnspacing=1.0)
    axes[0].set_yticks(y, t["attribute"], fontsize=10.5, color=INK)
    axes[0].set_xlim(0.3, 0.75)
    axes[1].set_xlim(0, 0.2)
    fig.suptitle("Persona attributes and the disposition effect of LLM investors", x=0.01,
                 ha="left", fontsize=14, color=INK, y=0.995)
    fig.text(0.01, 0.005, "Data: gpt-6-luna, 40 personas x 3 memory arms x 20 zero-drift price "
             "paths. PGR/PLR pool the memory arms; grey bars join the two levels of an attribute. "
             "Change-in-DE whiskers are 95% CIs (raw: path bootstrap; controlled: LPM clustered "
             "by path).\nShaded band: ±0.03 equivalence band. † Holm-adjusted p < 0.05.",
             fontsize=8.5, color=INK2)
    fig.savefig(OUT / "pgr_plr_figure.png", dpi=200, bbox_inches="tight",
                facecolor=fig.get_facecolor())


if __name__ == "__main__":
    main()
