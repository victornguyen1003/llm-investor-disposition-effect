"""Linear probability models on position observations (plan §8.2) and the 13 robustness
specifications.

Factor model (64 balanced personas):
    sold = a + b gain + sum_k c_k attr_k + sum_k d_k gain*attr_k + sum_m e_m arm_m
           + sum_m f_m gain*arm_m + ret + holding_period + drawdown
Belief model (C0 and BL1-BL5, C0 the reference): attr_k replaced by belief_j (g_j, h_j).
d_k / h_j: effect on the gain-loss selling gap. SEs clustered by path; Holm within the 19 d_k
and within the 5 h_j. With fewer than 20 path clusters the Holm adjustment uses the wild
cluster bootstrap p-values (Webb weights).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from llm_investors.agents.personas import BELIEF_KEY, BELIEF_IDS, FACTOR_KEYS

from . import stats as S

BELIEF_KEYS = [BELIEF_KEY[b] for b in BELIEF_IDS]
CONTROLS = ["ret", "holding_period", "drawdown"]
BASE_ARMS = ["none", "log", "reflect"]
# persona kinds in each model; the reference persona of a belief model is its background
from llm_investors.agents.personas import BELIEF_KIND

# one belief model per background (C0, C1, N0, N1), named after its belief kind
MODEL_KINDS = {"factor": ["balanced"],
               **{kind: [bg, kind] for bg, kind in BELIEF_KIND.items()}}

SPECS = {
    "S1": "Main: LPM, the three 7.1 arms pooled, SEs clustered by path",
    "S2": "SEs clustered by persona",
    "S3": "SEs two-way clustered by path and persona",
    "S4": "SEs clustered by matched set (persona x path)",
    "S5": "Wild cluster bootstrap by path (Webb weights, 9,999 draws) for every p-value",
    "S6": "Drop the ret control",
    "S7": "Drop period 15",
    "S8": "Drop ret and period 15",
    "S9": "Add period fixed effects",
    "S10": "Logit instead of LPM (odds ratios, average marginal effects of gain x factor)",
    "S11": "none arm only",
    "S12": "log arm only",
    "S13": "reflect arm only",
}


def rows_for(pos: pd.DataFrame, method: str) -> pd.DataFrame:
    """Odean rows: sale months only; Barber rows: all months with a position. Positions at
    exactly their cost (gain missing) are dropped."""
    p = pos[pos["gain"].notna()]
    if method == "odean":
        p = p[p["sale_month"] == 1]
    return p


def design(p: pd.DataFrame, model: str, controls=CONTROLS, period_fe: bool = False):
    """(y, X, names, interest) for the factor or belief model."""
    gain = p["gain"].to_numpy(float)
    cols, names = [np.ones(len(p)), gain], ["const", "gain"]
    if model == "factor":
        keys = FACTOR_KEYS
        lv = {k: p[f"attr_{k}"].to_numpy(float) for k in keys}
    else:
        keys = BELIEF_KEYS
        lv = {k: (p["belief"] == k).to_numpy(float) for k in keys}
    for k in keys:
        cols.append(lv[k])
        names.append(k)
    interest = []
    for k in keys:
        cols.append(gain * lv[k])
        names.append(f"gain:{k}")
        interest.append(f"gain:{k}")
    arms = sorted(set(p["arm"]))
    ref = "none" if "none" in arms else arms[0]
    for a in arms:
        if a == ref:
            continue
        d = (p["arm"] == a).to_numpy(float)
        cols += [d, gain * d]
        names += [f"arm:{a}", f"gain:arm:{a}"]
    for c in controls:
        cols.append(p[c].to_numpy(float))
        names.append(c)
    if period_fe:
        for t in sorted(set(p["period"]))[1:]:
            cols.append((p["period"] == t).to_numpy(float))
            names.append(f"period:{t}")
    X = np.column_stack(cols)
    keep = np.isfinite(X).all(1)
    return p["sold"].to_numpy(float)[keep], X[keep], names, interest, keep


def _cluster_arrays(p: pd.DataFrame, keep, how: str):
    path = p["path"].to_numpy()[keep]
    persona = p["persona"].to_numpy()[keep]
    if how == "path":
        return [path]
    if how == "persona":
        return [persona]
    if how == "twoway":
        return [path, persona]
    if how == "matched":
        return [np.char.add(np.char.add(persona.astype(str), "|"), path.astype(str))]
    raise ValueError(how)


def fit(p: pd.DataFrame, model: str, cluster: str = "path", controls=CONTROLS,
        period_fe: bool = False, wild: bool = False, wild_draws: int = 9999,
        seed: int = 0) -> dict:
    """Fit one LPM; return coefficient table of the gain-interaction terms + joint Wald."""
    y, X, names, interest, keep = design(p, model, controls, period_fe)
    if len(y) == 0 or np.linalg.matrix_rank(X) < X.shape[1]:
        # drop all-zero / collinear columns (e.g. an arm not present)
        ok = np.abs(X).sum(0) > 0
        X = X[:, ok]
        names = [n for n, o in zip(names, ok) if o]
        interest = [n for n in interest if n in names]
    b, u, XtXi = S.ols_fit(y, X)
    cl = _cluster_arrays(p, keep, cluster)
    V, G = S.cluster_vcov(X, u, XtXi, cl)
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    dof = G - 1
    rows = []
    for n in interest:
        j = names.index(n)
        r = {"term": n.removeprefix("gain:"), "est": float(b[j]), "se": float(se[j]),
             "p": S.t_p(b[j], se[j], dof)}
        if wild:
            c = np.zeros(len(names))
            c[j] = 1
            r["p_wild"] = S.wild_cluster_p(y, X, cl[0], c, wild_draws, seed)
        rows.append(r)
    tab = pd.DataFrame(rows)
    use = "p_wild" if wild else "p"
    tab["p_holm"] = S.holm(tab[use].to_numpy()) if len(tab) else []
    tab["holm_basis"] = use
    idx = [names.index(n) for n in interest]
    bb, VV = b[idx], V[np.ix_(idx, idx)]
    w = float(bb @ np.linalg.pinv(VV) @ bb) if len(idx) else np.nan
    from scipy import stats as st
    q = len(idx)
    wald = {"chi2": w, "q": q, "F": w / q if q else np.nan, "df_denom": dof,
            "p": float(st.f.sf(w / q, q, max(1, dof))) if q else np.nan}
    return {"table": tab, "wald": wald, "n": int(len(y)), "clusters": int(G),
            "beta": b, "names": names, "vcov": V}


def fit_logit(p: pd.DataFrame, model: str) -> dict:
    """S10: logit with path-clustered SEs; odds ratios and the average marginal effect of each
    gain x factor term on the selling gap (difference-in-differences of predicted
    probabilities, averaged over the sample)."""
    import statsmodels.api as sm
    y, X, names, interest, keep = design(p, model)
    ok = np.abs(X).sum(0) > 0
    X = X[:, ok]
    names = [n for n, o in zip(names, ok) if o]
    interest = [n for n in interest if n in names]
    groups = pd.factorize(p["path"].to_numpy()[keep])[0]
    res = sm.Logit(y, X).fit(disp=0, maxiter=200, cov_type="cluster",
                             cov_kwds={"groups": groups})
    b, se, pv = res.params, res.bse, res.pvalues
    gi = names.index("gain")
    rows = []
    for n in interest:
        j = names.index(n)
        k = n.removeprefix("gain:")
        lj = names.index(k)

        def prob(g, l_):
            Z = X.copy()
            Z[:, gi] = g
            Z[:, lj] = l_
            Z[:, j] = g * l_
            return 1 / (1 + np.exp(-(Z @ b)))
        ame = float(np.mean((prob(1, 1) - prob(0, 1)) - (prob(1, 0) - prob(0, 0))))
        rows.append({"term": k, "est": float(b[j]), "se": float(se[j]), "p": float(pv[j]),
                     "odds_ratio": float(np.exp(b[j])), "ame": ame})
    tab = pd.DataFrame(rows)
    tab["p_holm"] = S.holm(tab["p"].to_numpy())
    tab["holm_basis"] = "p"
    return {"table": tab, "wald": {}, "n": int(len(y)), "clusters": int(groups.max() + 1)}


def run_spec(pos: pd.DataFrame, model: str, spec: str, wild_draws: int, seed: int) -> dict | None:
    p = rows_for(pos, "odean")
    p = p[p["arm"].isin(BASE_ARMS)]
    kinds = MODEL_KINDS[model]
    p = p[p["kind"].isin(kinds)]
    if spec in ("S2", "S3") and model != "factor":
        return None                                    # six personas: not estimable
    kw: dict = {}
    if spec == "S2":
        kw["cluster"] = "persona"
    elif spec == "S3":
        kw["cluster"] = "twoway"
    elif spec == "S4":
        kw["cluster"] = "matched"
    elif spec == "S5":
        kw.update(wild=True, wild_draws=wild_draws, seed=seed)
    elif spec == "S6":
        kw["controls"] = ["holding_period", "drawdown"]
    elif spec == "S7":
        p = p[p["period"] != 15]
    elif spec == "S8":
        p = p[p["period"] != 15]
        kw["controls"] = ["holding_period", "drawdown"]
    elif spec == "S9":
        kw["period_fe"] = True
    elif spec == "S10":
        return fit_logit(p, model)
    elif spec in ("S11", "S12", "S13"):
        arm = {"S11": "none", "S12": "log", "S13": "reflect"}[spec]
        p = p[p["arm"] == arm]
    if p.empty or p["arm"].nunique() == 0:
        return None
    return fit(p, model, **kw)


def robustness(pos: pd.DataFrame, model: str, specs: list[str], wild_draws: int,
               seed: int) -> pd.DataFrame:
    out = []
    for s in specs:
        r = run_spec(pos, model, s, wild_draws, seed)
        if r is None:
            out.append(pd.DataFrame({"spec": [s], "model": [model], "term": [None],
                                     "status": ["n/a"]}))
            continue
        t = r["table"].copy()
        t.insert(0, "spec", s)
        t.insert(1, "model", model)
        t["status"] = "ok"
        t["n"] = r["n"]
        t["clusters"] = r["clusters"]
        t["wald_p"] = r["wald"].get("p", np.nan)
        out.append(t)
    return pd.concat(out, ignore_index=True)


def robustness_summary(specs: pd.DataFrame) -> pd.DataFrame:
    rows = []
    ok = specs[specs["status"] == "ok"].copy()
    # S10 is a logit: its range uses the average marginal effect (LPM scale), its sign the
    # coefficient (same sign as the AME).
    ok["eff"] = ok["est"]
    if "ame" in ok:
        ok.loc[ok["spec"] == "S10", "eff"] = ok.loc[ok["spec"] == "S10", "ame"]
    for (model, term), g in ok.groupby(["model", "term"]):
        s1 = g[g["spec"] == "S1"]
        if s1.empty:
            continue
        sign = np.sign(s1["est"].iloc[0])
        same = (np.sign(g["est"]) == sign) & (g["p_holm"] < 0.05)
        rows.append({"model": model, "term": term, "S1_est": float(s1["est"].iloc[0]),
                     "specs_same_sign_and_holm_sig": int(same.sum()),
                     "specs_estimable": int(g["spec"].nunique()),
                     "specs_total": int(specs[(specs["model"] == model)]["spec"].nunique()
                                        - (specs[(specs["model"] == model)]["status"] == "n/a")
                                        .sum()),
                     "est_min": float(g["eff"].min()), "est_max": float(g["eff"].max())})
    return pd.DataFrame(rows)
