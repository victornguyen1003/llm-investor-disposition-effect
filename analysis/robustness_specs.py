"""Robustness of the main results across 13 specifications, with path clustering as the main one.

    python analysis/robustness_specs.py

Outputs (analysis/output/):
  robustness_long.csv          estimate, SE, p and Holm p for every specification x term
  robustness_table.md          sign and significance of each main result across specifications
  robustness_joint_tests.csv   joint Wald tests (all d_k = 0; f_log = f_reflect = 0) per spec

Regression (decision-level linear probability model):
  sold = a + b*gain + sum_k c_k attr_k + sum_k d_k (gain x attr_k) + sum_m e_m mem_m
         + sum_m f_m (gain x mem_m) + ret + holding_period + drawdown + e
d_k is the effect of attribute k on DE (PGR - PLR); f_m is the effect of memory arm m vs none.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import ATTRS, DK, FM, OUT, design_matrix, fit, holm, label, lincom, load_data, stars

B_WILD = 9999
MAIN = "S1"


# ----------------------------------------------------------------------------- helpers
def rows_from_fit(spec: str, f, terms: list[str]) -> list[dict]:
    lo, hi = f.ci()
    p = f.pvalues()
    out = []
    for t in terms:
        if t not in f.names:
            continue
        i = f.names.index(t)
        out.append({"spec": spec, "term": t, "coef": f.beta[i], "se": f.se[i], "p": p[i],
                    "ci_lo": lo[i], "ci_hi": hi[i], "clusters": f.g_min, "n": f.n})
    return out


def joint(spec: str, f) -> dict:
    dk = [t for t in DK if t in f.names]
    fm = [t for t in FM if t in f.names]
    return {"spec": spec, "clusters": f.g_min, "n": f.n,
            "RQ1_F": f.wald(dk)["F"], "RQ1_p": f.wald(dk)["p"],
            "RQ3_F": f.wald(fm)["F"], "RQ3_p": f.wald(fm)["p"]}


def wild_cluster_p(d: pd.DataFrame, terms: list[str], cluster: str = "scenario",
                   B: int = B_WILD, seed: int = 1) -> dict[str, float]:
    """Wild cluster restricted bootstrap p-values (Cameron, Gelbach & Miller 2008; Webb
    six-point weights). With only 20 clusters the t approximation of the cluster-robust t-test
    can be too optimistic; this is a more conservative check.

    For each coefficient j: fit the model restricted by H0: beta_j = 0, draw y* by multiplying
    the restricted residuals by one random weight per cluster, re-estimate t*, and report
    P(|t*| >= |t|). Fully vectorised: beta* = beta0 + W C, and the cluster scores are built
    from per-cluster cross-products, so no regression is re-run inside the loop."""
    X, names = design_matrix(d)
    y = d["sold"].to_numpy(float)
    n, k = X.shape
    _, g = np.unique(d[cluster].to_numpy(), return_inverse=True)
    G = g.max() + 1
    XtXi = np.linalg.pinv(X.T @ X)
    adj = G / (G - 1) * (n - 1) / (n - k)
    Hg = np.zeros((G, k, k))
    for c in range(G):
        Xc = X[g == c]
        Hg[c] = Xc.T @ Xc
    rng = np.random.default_rng(seed)
    webb = np.array([-np.sqrt(1.5), -1, -np.sqrt(0.5), np.sqrt(0.5), 1, np.sqrt(1.5)])
    W = webb[rng.integers(0, 6, (B, G))]

    def t_stats(yhat_r, u_r, j):
        beta0 = XtXi @ (X.T @ yhat_r)
        s = np.zeros((G, k))
        a = np.zeros((G, k))
        np.add.at(s, g, X * u_r[:, None])
        np.add.at(a, g, X * yhat_r[:, None])
        C = s @ XtXi.T                       # G x k: each cluster's contribution to beta*
        beta = beta0[None, :] + W @ C        # B x k
        r = XtXi[j]
        ra, rs = a @ r, s @ r                # G
        M = np.einsum("k,gkl->gl", r, Hg)    # G x k
        tg = ra[None, :] + W * rs[None, :] - beta @ M.T   # B x G
        se = np.sqrt(adj * (tg ** 2).sum(1))
        return beta[:, j] / se

    beta_hat = XtXi @ (X.T @ y)
    u_hat = y - X @ beta_hat
    S = np.zeros((G, k))
    np.add.at(S, g, X * u_hat[:, None])
    V = adj * XtXi @ S.T @ S @ XtXi
    out = {}
    for t in terms:
        j = names.index(t)
        t_obs = beta_hat[j] / np.sqrt(V[j, j])
        keep = [i for i in range(k) if i != j]
        Xr = X[:, keep]
        br = np.linalg.lstsq(Xr, y, rcond=None)[0]
        yhat_r = Xr @ br
        t_b = t_stats(yhat_r, y - yhat_r, j)
        out[t] = float((np.abs(t_b) >= abs(t_obs)).mean())
    return out


def interaction_design(d: pd.DataFrame):
    """Main model + attr x mem + gain x attr x mem (attribute effects may differ by memory)."""
    X, names = design_matrix(d)
    gain = d["gain"].to_numpy(float)
    cols, extra = [], []
    for m in ("log", "reflect"):
        mm = (d["architecture"] == m).to_numpy(float)
        for a in ATTRS:
            av = d[a].to_numpy(float)
            cols += [av * mm, gain * av * mm]
            extra += [f"{a}:mem_{m}", f"gain:{a}:mem_{m}"]
    return np.column_stack([X] + cols), names + extra


# ----------------------------------------------------------------------------- main
def main():
    runs, dec, d = load_data()
    d = d.copy()
    d["cell"] = d["persona"] + "|" + d["scenario"].astype(str)   # matched set: persona x path
    print(f"Regression sample: {len(d):,} rows (positions on sale days), "
          f"{d['persona'].nunique()} personas, {d['scenario'].nunique()} paths, "
          f"{d['cell'].nunique()} persona x path cells")
    print(f"corr(ret, gain) = {d[['ret', 'gain']].corr().iloc[0, 1]:.3f}")

    terms = ["gain"] + DK + FM
    rows, joints = [], []
    specs = {}

    def add(code, lab, f, tm=terms):
        specs[code] = lab
        rows.extend(rows_from_fit(code, f, tm))
        joints.append(joint(code, f) | {"label": lab})
        return f

    f1 = add("S1", "Main: clustered by path", fit(d, ["scenario"]))
    add("S2", "Two-way clustered by path and persona", fit(d, ["scenario", "persona"]))
    add("S3", "Matched-set clustering (persona x path)", fit(d, ["cell"]))
    add("S4", "Without ret", fit(d, ["scenario"], drop=("ret",)))
    d15 = d[d["period"] < 15]
    add("S5", "Excluding period 15", fit(d15, ["scenario"]))
    add("S6", "Without ret and excluding period 15", fit(d15, ["scenario"], drop=("ret",)))
    add("S7", "Excluding duplicate persona P39", fit(d[d["persona"] != "P39"], ["scenario"]))

    # S8: logit; effect on DE = average marginal interaction effect (Ai & Norton 2003)
    from llm_investors.analysis import models as M
    from llm_investors.analysis.study1 import CONTROLS, MEMS
    X, names = design_matrix(d)
    lf, ok = M.logit(d["sold"].to_numpy(float), X, names, [d["scenario"].to_numpy()])
    me = M.marginal_effects([M.ModelFit("logit", "path", lf, ok)], d,
                            lambda dd: design_matrix(dd)[0], ATTRS, MEMS, CONTROLS)
    me = me[me["effect"] == "effect on DE"]
    specs["S8"] = "Logit (average marginal interaction effect), clustered by path"
    for _, r in me.iterrows():
        rows.append({"spec": "S8", "term": "gain:" + r["variable"], "coef": r["estimate"],
                     "se": r["se"], "p": r["p"], "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"],
                     "clusters": lf.g_min, "n": lf.n})
    gme = M.marginal_effects([M.ModelFit("logit", "path", lf, ok)], d,
                             lambda dd: design_matrix(dd)[0], [], [], [])
    g0 = gme[gme["variable"] == "gain"].iloc[0]
    rows.append({"spec": "S8", "term": "gain", "coef": g0["estimate"], "se": g0["se"],
                 "p": g0["p"], "ci_lo": g0["ci_lo"], "ci_hi": g0["ci_hi"],
                 "clusters": lf.g_min, "n": lf.n})
    joints.append(joint("S8", lf) | {"label": specs["S8"], "converged": ok})

    # S9: S1 coefficients, p-values from the wild cluster restricted bootstrap
    print(f"Wild cluster bootstrap (B = {B_WILD}) ...")
    wp = wild_cluster_p(d, terms)
    specs["S9"] = f"S1 with wild cluster bootstrap p-values (Webb, B = {B_WILD})"
    for r in rows_from_fit("S1", f1, terms):
        rows.append(r | {"spec": "S9", "p": wp[r["term"]], "ci_lo": np.nan, "ci_hi": np.nan})

    # S10-S13: attribute x memory interactions
    Xi, ni = interaction_design(d)
    fi = fit(d, ["scenario"], X=Xi, names=ni)
    prof_mean = d.groupby("persona")[ATTRS].first().mean()
    for code, arm in (("S10", "none"), ("S11", "log"), ("S12", "reflect"), ("S13", "avg")):
        specs[code] = {"none": "Interaction model: d_k in the no-memory arm",
                       "log": "Interaction model: d_k in the trade-log arm",
                       "reflect": "Interaction model: d_k in the reflection arm",
                       "avg": "Interaction model: d_k averaged over the three arms"}[arm]
        for a in ATTRS:
            w = {f"gain:{a}": 1.0}
            if arm in ("log", "reflect"):
                w[f"gain:{a}:mem_{arm}"] = 1.0
            if arm == "avg":
                w |= {f"gain:{a}:mem_log": 1 / 3, f"gain:{a}:mem_reflect": 1 / 3}
            rows.append({"spec": code, "term": f"gain:{a}", **lincom(fi, w),
                         "clusters": fi.g_min, "n": fi.n})
        if arm == "avg":   # memory effects evaluated at the mean attributes of the 40 personas
            for m in ("log", "reflect"):
                w = {f"gain:mem_{m}": 1.0} | {f"gain:{a}:mem_{m}": float(prof_mean[a])
                                               for a in ATTRS}
                rows.append({"spec": code, "term": f"gain:mem_{m}", **lincom(fi, w),
                             "clusters": fi.g_min, "n": fi.n})
    trip = [n for n in ni if n.count(":") == 2]
    het_log = fi.wald([t for t in trip if t.endswith("mem_log")])
    het_ref = fi.wald([t for t in trip if t.endswith("mem_reflect")])
    het_all = fi.wald(trip)

    long = pd.DataFrame(rows)
    long["p_holm"] = np.nan
    for _, g in long[long["term"].isin(DK)].groupby("spec"):
        long.loc[g.index, "p_holm"] = holm(g["p"].to_numpy())
    long["label"] = long["spec"].map(specs)
    long["term_label"] = long["term"].map(label)
    long.to_csv(OUT / "robustness_long.csv", index=False)
    jt = pd.DataFrame(joints)
    jt.to_csv(OUT / "robustness_joint_tests.csv", index=False)

    # ------------------------------------------------------------------ sign / significance table
    order = list(specs)
    main = long[long["spec"] == MAIN].set_index("term")

    def cell(r):
        sig_p = r["p_holm"] if r["term"] in DK else r["p"]
        return f"{r['coef']:+.2f}{stars(r['p'])}{'✓' if sig_p < 0.05 else ''}"

    tab = long.assign(txt=long.apply(cell, axis=1)).pivot(index="term", columns="spec",
                                                          values="txt")
    tab = tab.reindex(index=terms, columns=order)

    def robust_count(t):
        g = long[long["term"] == t]
        s0 = np.sign(main.loc[t, "coef"])
        sig = g["p_holm"].where(g["term"].isin(DK), g["p"]) < 0.05
        same = np.sign(g["coef"]) == s0
        return int(same.sum()), int((same & sig).sum()), len(g)

    lines = ["# Sign and significance of the main results across specifications", "",
             "Data: `results/study1_v3_gpt-6-luna/decisions.csv` (40 personas x 3 memory arms x "
             f"20 price paths; regression sample {len(d):,} rows). Model: LPM; each coefficient "
             "is an effect on DE (PGR - PLR).", "",
             "Cells: coefficient + stars for the unadjusted p-value (* <0.05, ** <0.01, "
             "*** <0.001); **✓** = for attribute terms, Holm-adjusted p < 0.05 across the 11 "
             "d_k; for b and the memory terms, unadjusted p < 0.05.", "",
             "## Specifications", ""]
    lines += [f"- **{c}** {specs[c]}" for c in order]
    lines += ["", "## Results", "",
              "| Term | " + " | ".join(order) + " | Same sign / same sign and significant |",
              "|" + "---|" * (len(order) + 2)]
    for t in terms:
        same, both, tot = robust_count(t)
        lines.append(f"| {label(t)} | " + " | ".join(tab.loc[t].fillna("—")) +
                     f" | {same}/{tot}, {both}/{tot} |")
    lines += ["", "## Joint tests (F; denominator df = clusters - 1)", "",
              "| Specification | Clusters | RQ1: all 11 d_k = 0, p | "
              "RQ3: f_log = f_reflect = 0, p |", "|---|---|---|---|"]
    for _, r in jt.iterrows():
        lines.append(f"| {r['spec']} {r['label']} | {r['clusters']} | {r['RQ1_p']:.1e} | "
                     f"{r['RQ3_p']:.1e} |")
    lines += ["", "## Do attribute effects differ by memory arm? (interaction model)", "",
              f"- d_k equal in the trade-log and no-memory arms (11 restrictions): "
              f"F = {het_log['F']:.2f}, p = {het_log['p']:.2g}",
              f"- d_k equal in the reflection and no-memory arms (11 restrictions): "
              f"F = {het_ref['F']:.2f}, p = {het_ref['p']:.2g}",
              "- All 22 restrictions jointly are not testable: with 20 path clusters the "
              "clustered covariance matrix has rank at most 19, so a Wald test of more than 19 "
              f"restrictions is not defined (the computed F = {het_all['F']:.3g} is an artefact)."]
    (OUT / "robustness_table.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
