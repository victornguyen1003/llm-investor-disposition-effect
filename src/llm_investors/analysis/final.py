"""`analyze-final`: the final analysis (plan §8). Free: reads results/<dataset>/ only.

    analyze-final            # real datasets -> results/<name>/analysis/ and results/final/
    analyze-final --dummy    # the *_dummy datasets -> results/final_dummy/ (pipeline check)

Every number written here comes from the run data; summary.md cites the file of each one.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from llm_investors.agents.personas import (BACKGROUNDS, BELIEF_GROUPS, BELIEF_KIND,
                                           FACTOR_KEYS, FIXED_KINDS, KIND_BACKGROUND,
                                           all_personas, design_levels)
from llm_investors.measure.dataset import load
from llm_investors.sim.common import RESULTS, dataset_name, load_config, write_json_atomic

from . import regress as R
from . import stats as S
from . import tables as T

ROLE_STAGES = {"A": "A", "rep1": "rep1", "B": "B", "goals": "goals",
               "bull": "bull", "bear": "bear", "sideways": "sideways", "high_vol": "high_vol",
               "sol": "sol"}
REGIMES = ("bull", "bear", "sideways", "high_vol")
PILOT_STAGE = "pilot"   # never in the results tables (Victor, 2026-12-13); only its own MDE file
EXT_STAGE = "A_paths10_19"          # optional: fixed personas on paths 10-19 (plan §5.4b)
# Bare-background stages (plan §5.4c): their datasets have the same paths and arms as the
# stage they extend, and are merged into it for analysis (`<stage>_bare` -> role of <stage>).
BARE_SUFFIX = "_bare"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --------------------------------------------------------------------------- per dataset
class DS:
    """One dataset: its positions, cell counts and bootstrap."""

    def __init__(self, name: str, acfg: dict, pos: pd.DataFrame | None = None,
                 extra: tuple[str, ...] = ()):
        self.name = name
        self.pos = load(name, "positions") if pos is None else pos
        self.runs = load(name, "runs") if pos is None else None
        self.merged = []
        for x in extra:              # bare-background datasets of the same stage design
            px = load(x, "positions")
            if px is not None and not px.empty and self.pos is not None:
                self.pos = pd.concat([self.pos, px], ignore_index=True)
                self.merged.append(x)
        self.ok = self.pos is not None and not self.pos.empty
        if not self.ok:
            return
        self.pos = self.pos[self.pos["run_status"] == "complete"].copy()
        self.pos["belief"] = self.pos["belief"].fillna("none")
        self.cc = T.cell_counts(self.pos)
        self.paths = sorted(self.cc["path"].unique())
        self.boot = S.PathBoot(self.paths, acfg["bootstrap_draws"], acfg["bootstrap_seed"])
        self.few = len(self.paths) < 20
        self.meta = {"dataset": name, "batch": name.split("_")[2],
                     "regime": str(self.pos["regime"].iloc[0]),
                     "model": str(self.pos["model"].iloc[0]), "paths": len(self.paths)}


def main_regressions(ds: DS, acfg: dict) -> pd.DataFrame:
    """S1 pooled over the dataset's arms and per arm, Odean and Barber rows, factor and belief
    models; wild cluster bootstrap p-values when there are fewer than 20 paths."""
    out = []
    for model, kinds in R.MODEL_KINDS.items():
        p0 = ds.pos[ds.pos["kind"].isin(kinds)]
        if model == "factor" and p0.empty or model != "factor" and \
                p0["kind"].nunique() < 2:
            continue
        arms = sorted(p0["arm"].unique())
        for sample in (["all"] if len(arms) > 1 else []) + arms:
            p1 = p0 if sample == "all" else p0[p0["arm"] == sample]
            for method in T.METHODS:
                rows = R.rows_for(p1, method)
                if rows.empty or rows["gain"].nunique() < 2:
                    continue
                f = R.fit(rows, model, wild=ds.few, wild_draws=acfg["wild_draws"],
                          seed=acfg["bootstrap_seed"])
                t = f["table"]
                t["model"], t["arm"], t["method"] = model, sample, method
                t["n"], t["clusters"], t["wald_p"] = f["n"], f["clusters"], f["wald"]["p"]
                t["mde_holm"] = [S.mde(se, 0.05 / len(t), f["clusters"] - 1) for se in t["se"]]
                out.append(t)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def classify(row, band: float) -> str:
    if row.get("p_holm", np.nan) < 0.05:
        return "significant"
    lo, hi = row.get("dDE_lo"), row.get("dDE_hi")
    if np.isfinite(lo) and np.isfinite(hi) and lo > -band and hi < band:
        return "equivalent to zero (CI inside the band)"
    return "inconclusive"


def analyze_dataset(ds: DS, acfg: dict) -> dict[str, pd.DataFrame]:
    cc, boot = ds.cc, ds.boot
    out = {"cells": T.cells(cc, boot), "share_positive": T.share_positive(cc, boot),
           "beliefs": T.beliefs(cc, boot), "manipulation_check": T.manipulation(cc, boot)}
    ppd = T.persona_path_de(cc)
    out["persona_path_de"] = ppd
    out["missing_de"] = T.missing_shares(ppd)
    reg = main_regressions(ds, acfg)
    out["regression"] = reg
    if (cc["kind"] == "balanced").any():
        fr = T.factor_raw(cc, boot)
        if not reg.empty:
            ctl = reg[reg["model"] == "factor"].rename(columns={
                "term": "factor", "est": "dDE_controlled", "se": "controlled_se",
                "p": "controlled_p", "p_wild": "controlled_p_wild"})
            cols = [c for c in ("factor", "arm", "method", "dDE_controlled", "controlled_se",
                                "controlled_p", "controlled_p_wild", "p_holm", "holm_basis",
                                "mde_holm") if c in ctl]
            fr = fr.merge(ctl[cols], on=["factor", "arm", "method"], how="left")
        fr["classification"] = [classify(r, acfg["equivalence_band"]) for r in
                                fr.to_dict("records")]
        out["factor_effects"] = fr
        out["wording_test"] = T.wording(cc, boot)
    if not out["beliefs"].empty and not reg.empty:
        bl = reg[reg["model"] != "factor"].assign(
            background=lambda d: d["model"].map(KIND_BACKGROUND)).rename(columns={
            "term": "belief", "est": "h_controlled", "se": "h_se", "p": "h_p",
            "p_wild": "h_p_wild", "p_holm": "h_p_holm"})
        cols = [c for c in ("belief", "background", "arm", "method", "h_controlled", "h_se",
                            "h_p", "h_p_wild",
                            "h_p_holm") if c in bl]
        out["beliefs"] = out["beliefs"].merge(bl[cols], on=["belief", "background", "arm",
                                                            "method"],
                                              how="left")
    for k, df in out.items():
        for c, v in reversed(list(ds.meta.items())):
            if c not in df.columns:
                df.insert(0, c, v)
    return out


# --------------------------------------------------------------------------- RQ2 / RQ3
def none_factor(tabs, method="odean"):
    f = tabs.get("factor_effects")
    if f is None:
        return None
    return f[(f["arm"] == "none") & (f["method"] == method)].set_index("factor")


def none_beliefs(tabs, method="odean", background="C0"):
    b = tabs.get("beliefs")
    if b is None or b.empty:
        return None
    b = b[(b["arm"] == "none") & (b["method"] == method) & (b["background"] == background)]
    return b.set_index("belief") if not b.empty else None


def replicate_icc(A: DS, rep: DS, acfg) -> dict:
    """RQ2.1: per-persona DE (none arm, pooled over paths), original vs replicate."""
    out = {}
    for method in T.METHODS:
        x = T.per_persona_de(A.cc, "none", method)
        y = T.per_persona_de(rep.cc, "none", method)
        ids = sorted(set(x.index) & set(y.index))
        x, y = x[ids].to_numpy(), y[ids].to_numpy()
        boot = A.boot
        # bootstrap over the shared paths: per-persona counts by path in both datasets
        arrs = []
        for ds in (A, rep):
            c = ds.cc[(ds.cc["arm"] == "none") & (ds.cc["method"] == method)]
            arr = np.zeros((len(ids), len(boot.paths), 4))
            pi = {p: i for i, p in enumerate(ids)}
            for (per, path), row in c.groupby(["persona", "path"])[list(S.KEYS)].sum().iterrows():
                if per in pi and path in boot.pos:
                    arr[pi[per], boot.pos[path]] += row.to_numpy(float)
            arrs.append(arr)
        bx = S.ratios(np.einsum("bp,npk->bnk", boot.W, arrs[0]))["DE"]
        by = S.ratios(np.einsum("bp,npk->bnk", boot.W, arrs[1]))["DE"]
        icc_b = [S.icc21(bx[i], by[i]) for i in range(len(bx))]
        r_b = [S.pearson(bx[i], by[i]) for i in range(len(bx))]
        icc = S.icc21(x, y)
        out[method] = {"personas": len(ids), "icc21": icc, "icc21_ci": S.ci(icc_b),
                       "pearson_r": S.pearson(x, y), "pearson_ci": S.ci(r_b),
                       "threshold": 0.75, "pass": bool(icc >= 0.75) if np.isfinite(icc) else None,
                       "per_persona": {"persona": ids, "original": list(map(_f, x)),
                                       "replicate": list(map(_f, y))}}
    return out


def _f(v):
    return None if v is None or not np.isfinite(v) else float(v)


def sign_agreement(a: pd.Series, b: pd.Series) -> dict:
    ids = [i for i in a.index if i in b.index and np.isfinite(a[i]) and np.isfinite(b[i])]
    agree = int(sum(np.sign(a[i]) == np.sign(b[i]) for i in ids))
    return {"agree": agree, "of": len(ids)}


def controllability(A: DS, B: DS | None, acfg) -> tuple[pd.DataFrame, dict, dict]:
    """RQ3.1: main-effects model of per persona-path DE on the 19 factors (Batch A, none arm);
    predictions for Batch B; slope and R² of observed on predicted, with path-bootstrap CIs."""
    coef_rows, model_json, oos = [], {}, {}
    for method in T.METHODS:
        ppd = T.persona_path_de(A.cc[(A.cc["kind"] == "balanced")])
        ppd = ppd[(ppd["arm"] == "none") & (ppd["method"] == method)].dropna(subset=["DE"])
        if ppd.empty:
            continue
        lv = {r["id"]: r["levels"] for r in design_levels("A") + design_levels("B")}
        X = np.column_stack([np.ones(len(ppd))] + [[lv[p][k] for p in ppd["persona"]]
                                                   for k in FACTOR_KEYS]).astype(float)
        y = ppd["DE"].to_numpy(float)
        b, u, XtXi = S.ols_fit(y, X)
        V, G = S.cluster_vcov(X, u, XtXi, [ppd["path"].to_numpy()])
        se = np.sqrt(np.diag(V))
        names = ["intercept"] + FACTOR_KEYS
        for n, bi, si in zip(names, b, se):
            coef_rows.append({"method": method, "term": n, "est": float(bi), "se": float(si),
                              "p": S.t_p(bi, si, G - 1)})
        model_json[method] = {"terms": names, "beta": b.tolist(), "vcov": V.tolist(),
                              "cells": int(len(y)), "clusters": int(G),
                              "dropped_missing_share": float(1 - len(ppd) / max(1, len(
                                  T.persona_path_de(A.cc[A.cc["kind"] == "balanced"]).query(
                                      "arm == 'none' and method == @method"))))}
        predA = {p: float(np.r_[1, [lv[p][k] for k in FACTOR_KEYS]] @ b)
                 for p in [r["id"] for r in design_levels("A")]}
        model_json[method]["predicted_A"] = predA
        if B is not None:
            obsB = T.per_persona_de(B.cc[B.cc["kind"] == "balanced"], "none", method)
            ids = [p for p in obsB.index if np.isfinite(obsB[p])]
            pred = np.array([np.r_[1, [lv[p][k] for k in FACTOR_KEYS]] @ b for p in ids])
            obs = obsB[ids].to_numpy()
            slope, r2 = _slope_r2(pred, obs)
            # bootstrap: re-fit A on resampled paths, recompute B's pooled DE on the same draw
            boot = A.boot
            Wd = {p: boot.W[:, boot.pos[p]] for p in boot.paths}
            w_cells = np.column_stack([Wd[p] for p in ppd["path"]]) if len(ppd) else None
            cB = B.cc[(B.cc["kind"] == "balanced") & (B.cc["arm"] == "none")
                      & (B.cc["method"] == method)]
            arr = np.zeros((len(ids), len(boot.paths), 4))
            pi = {p: i for i, p in enumerate(ids)}
            for (per, path), row in cB.groupby(["persona", "path"])[list(S.KEYS)].sum().iterrows():
                if per in pi and path in boot.pos:
                    arr[pi[per], boot.pos[path]] += row.to_numpy(float)
            obs_b = S.ratios(np.einsum("bp,npk->bnk", boot.W, arr))["DE"]
            XB = np.array([np.r_[1, [lv[p][k] for k in FACTOR_KEYS]] for p in ids], float)
            sl, rr = [], []
            for i in range(boot.W.shape[0]):
                w = w_cells[i]
                Xw = X * w[:, None]
                bb = np.linalg.lstsq(X.T @ Xw, Xw.T @ y, rcond=None)[0]
                s_, r_ = _slope_r2(XB @ bb, obs_b[i])
                sl.append(s_)
                rr.append(r_)
            oos[method] = {"personas_B": len(ids), "slope": slope, "slope_ci": S.ci(sl),
                           "r2": r2, "r2_ci": S.ci(rr),
                           "predicted": dict(zip(ids, map(float, pred))),
                           "observed": dict(zip(ids, map(float, obs)))}
    return pd.DataFrame(coef_rows), model_json, oos


def _slope_r2(pred, obs):
    pred, obs = np.asarray(pred, float), np.asarray(obs, float)
    ok = np.isfinite(pred) & np.isfinite(obs)
    if ok.sum() < 3 or np.var(pred[ok]) == 0:
        return np.nan, np.nan
    sl = np.cov(pred[ok], obs[ok], ddof=1)[0, 1] / np.var(pred[ok], ddof=1)
    return float(sl), float(np.corrcoef(pred[ok], obs[ok])[0, 1] ** 2)


def dose_response(A_tabs, B: DS, acfg) -> pd.DataFrame:
    """RQ3.2: DE against (# DE-raising - # DE-lowering factor sentences), signs from Batch A's
    raw none-arm ΔDE (Odean), evaluated on Batch B with path-bootstrap CIs per count."""
    fa = none_factor(A_tabs)
    if fa is None:
        return pd.DataFrame()
    sign = np.sign(fa["dDE_raw"]).to_dict()
    lv = {r["id"]: r["levels"] for r in design_levels("B")}
    score = {p: int(sum(sign[k] * lv[p][k] for k in FACTOR_KEYS)) for p in lv}
    cc = B.cc[(B.cc["kind"] == "balanced") & (B.cc["arm"] == "none")].copy()
    cc["score"] = cc["persona"].map(score)
    K = T.Counter(cc, B.boot)
    rows = []
    for method in T.METHODS:
        for s in sorted(cc["score"].dropna().unique()):
            m = cc["score"] == s
            pt, bt = K.pooled(m, method)
            lo, hi = S.ci(bt["DE"])
            rows.append({"method": method, "score": int(s), "personas":
                         int(cc[m]["persona"].nunique()), "DE": float(pt["DE"]), "DE_lo": lo,
                         "DE_hi": hi})
    return pd.DataFrame(rows)


def memory_knob(A: DS, goals: DS | None, model_json: dict) -> pd.DataFrame:
    """RQ2.4 / RQ3.5: ΔDE of each arm vs none, for the balanced personas pooled and for the
    high- and low-DE halves (top / bottom 16 by predicted DE), plus C0 and the belief group."""
    cc = A.cc
    if goals is not None:
        cc = pd.concat([cc, goals.cc], ignore_index=True)
    pred = (model_json.get("odean") or {}).get("predicted_A") or {}
    order = sorted(pred, key=pred.get)
    low, high = set(order[:16]), set(order[-16:])
    groups = {"balanced": cc["kind"] == "balanced",
              **{bg: cc["kind"] == bg for bg in ("C0", "N0")},
              **{f"belief group ({bg})": cc["kind"] == k for bg, k in BELIEF_KIND.items()},
              "high-DE personas (top 16 predicted)": cc["persona"].isin(high),
              "low-DE personas (bottom 16 predicted)": cc["persona"].isin(low)}
    K = T.Counter(cc, A.boot)
    rows = []
    for gname, gm in groups.items():
        if not gm.any():
            continue
        for method in T.METHODS:
            p0, b0 = K.pooled(gm & (cc["arm"] == "none"), method)
            for arm in ("log", "reflect", "reflect_performance", "reflect_persona"):
                m = gm & (cc["arm"] == arm)
                if not m.any():
                    continue
                p1, b1 = K.pooled(m, method)
                d = b1["DE"] - b0["DE"]
                lo, hi = S.ci(d)
                rows.append({"group": gname, "arm": arm, "method": method,
                             "DE_none": float(p0["DE"]), "DE_arm": float(p1["DE"]),
                             "dDE_vs_none": float(p1["DE"] - p0["DE"]), "lo": lo, "hi": hi,
                             "boot_p": S.boot_p(d)})
    return pd.DataFrame(rows)


def factor_by_arm(A: DS, goals: DS | None) -> pd.DataFrame:
    """RQ2.4: factor x arm and belief x arm: each effect's change from the none arm."""
    cc = A.cc if goals is None else pd.concat([A.cc, goals.cc], ignore_index=True)
    K = T.Counter(cc, A.boot)
    rows = []
    bal = cc["kind"] == "balanced"
    for method in T.METHODS:
        def eff(arm, mask1, mask0):
            p1, b1 = K.pooled(mask1 & (cc["arm"] == arm), method)
            p0, b0 = K.pooled(mask0 & (cc["arm"] == arm), method)
            return p1["DE"] - p0["DE"], b1["DE"] - b0["DE"]
        targets = [(k, bal & (cc[f"attr_{k}"] == 1), bal & (cc[f"attr_{k}"] == 0), "factor")
                   for k in FACTOR_KEYS]
        targets += [(key, cc["persona"] == b, cc["persona"] == bg, BELIEF_KIND[bg])
                    for b, (key, bg) in BELIEF_GROUPS.items()]
        for name, m1, m0, typ in targets:
            if not m1.any():
                continue
            e0, b0 = eff("none", m1, m0)
            for arm in ("log", "reflect", "reflect_performance", "reflect_persona"):
                if not (cc["arm"] == arm).any():
                    continue
                e1, b1 = eff(arm, m1, m0)
                lo, hi = S.ci(b1 - b0)
                rows.append({"type": typ, "term": name, "arm": arm, "method": method,
                             "effect_none": float(e0), "effect_arm": float(e1),
                             "change": float(e1 - e0), "lo": lo, "hi": hi,
                             "boot_p": S.boot_p(b1 - b0)})
    return pd.DataFrame(rows)


def cross_model(sol: DS, A: DS) -> dict:
    out = {}
    for method in T.METHODS:
        s = T.per_persona_de(sol.cc, "none", method)
        a = T.per_persona_de(A.cc, "none", method, paths=sol.paths)
        ids = [i for i in s.index if i in a.index]
        sa = sign_agreement(s[ids], a[ids])
        mc = T.manipulation(sol.cc, sol.boot)
        mc = mc[(mc["arm"] == "none") & (mc["method"] == method)]
        tb_s, tb_a = {"beliefs": T.beliefs(sol.cc, sol.boot)}, {"beliefs": T.beliefs(A.cc, A.boot)}
        agree = {}
        for bg in BACKGROUNDS:
            bs, ba = none_beliefs(tb_s, method, bg), none_beliefs(tb_a, method, bg)
            agree[bg] = sign_agreement(bs["dDE"], ba["dDE"]) \
                if bs is not None and ba is not None else None
        out[method] = {"personas": ids, "spearman": S.spearman(s[ids], a[ids]),
                       "sign_agreement": sa,
                       "luna_paths_used": [int(p) for p in sol.paths],
                       "sol_DE": {i: _f(s[i]) for i in ids}, "luna_DE": {i: _f(a[i]) for i in ids},
                       # cue contrasts Sol ran, named by their personas (Sol uses N0/N1)
                       "sol_cue_minus_background": {
                           f"{r.persona} - {r.background}": {
                               "dDE": _f(r.dDE), "ci": [_f(r.dDE_lo), _f(r.dDE_hi)]}
                           for r in mc.itertuples()},
                       "belief_sign_agreement_by_background": agree}
    return out


def scorecard(tabs: dict[str, dict], icc_ok) -> pd.DataFrame:
    """RQ2.6: one row per factor and belief; same sign as A (and Holm-significant where the
    stage is powered) in B, replicate, each regime, Sol."""
    A = tabs.get("A")
    if A is None:
        return pd.DataFrame()
    fa = none_factor(A)
    bgs = KIND_BACKGROUND
    rows = []
    cols = ["B", "rep1", *REGIMES, "sol"]
    for typ, base in [("factor", fa)] + [(k, none_beliefs(A, background=bg))
                                         for bg, k in BELIEF_KIND.items()]:
        if base is None:
            continue
        for term, r in base.iterrows():
            row = {"type": typ, "term": term, "A_dDE": r["dDE_raw" if typ == "factor" else "dDE"],
                   "A_holm_sig": bool(r.get("p_holm" if typ == "factor" else "h_p_holm",
                                            np.nan) < 0.05)}
            for c in cols:
                t = tabs.get(c)
                other = None if t is None else (none_factor(t) if typ == "factor"
                                                 else none_beliefs(t, background=bgs[typ]))
                if typ != "factor" and c == "B":
                    row[f"{c}_same_sign"] = "n/a (belief group not run in B)"
                    continue
                if typ == "factor" and c == "sol":
                    row[f"{c}_same_sign"] = "n/a (10 personas: factors not estimable)"
                    continue
                if other is None or term not in other.index:
                    row[f"{c}_same_sign"] = "not run"
                    continue
                o = other.loc[term]
                v = o["dDE_raw" if typ == "factor" else "dDE"]
                row[f"{c}_same_sign"] = bool(np.sign(v) == np.sign(row["A_dDE"])) \
                    if np.isfinite(v) else None
                ph = o.get("p_holm" if typ == "factor" else "h_p_holm", np.nan)
                row[f"{c}_holm_sig"] = bool(ph < 0.05) if np.isfinite(ph) else None
            rows.append(row)
    return pd.DataFrame(rows)


def regimes_table(tabs, A_tabs) -> tuple[pd.DataFrame, pd.DataFrame]:
    """RQ2.3: C0, C1 and pooled DE / PGR / PLR per regime; correlation of each regime's
    factor and belief ΔDE vectors with the base (A, none arm) vectors."""
    cell_rows, corr_rows = [], []
    fa, ba = none_factor(A_tabs), none_beliefs(A_tabs)
    for reg in ("base", *REGIMES):
        t = A_tabs if reg == "base" else tabs.get(reg)
        if t is None:
            continue
        c = t["cells"]
        c = c[c["arm"] == "none"].assign(regime=reg)
        cell_rows.append(c)
        if reg == "base":
            continue
        for method in T.METHODS:
            f = none_factor(t, method)
            fa_m = none_factor(A_tabs, method)
            r = {"regime": reg, "method": method}
            if f is not None and fa_m is not None:
                r["factor_corr_with_base"] = S.pearson(f["dDE_raw"], fa_m.loc[f.index, "dDE_raw"])
                r["factor_sign_agreement"] = sign_agreement(f["dDE_raw"], fa_m["dDE_raw"])["agree"]
            for bg in BACKGROUNDS:
                b, ba_m = none_beliefs(t, method, bg), none_beliefs(A_tabs, method, bg)
                if b is not None and ba_m is not None:
                    r[f"belief_{bg}_sign_agreement"] = sign_agreement(b["dDE"],
                                                                      ba_m["dDE"])["agree"]
            corr_rows.append(r)
    return (pd.concat(cell_rows, ignore_index=True) if cell_rows else pd.DataFrame(),
            pd.DataFrame(corr_rows))


def a_vs_b(tabs) -> dict:
    out = {}
    for method in T.METHODS:
        fa, fb = none_factor(tabs["A"], method), none_factor(tabs["B"], method)
        if fa is None or fb is None:
            continue
        a, b = fa["dDE_raw"], fb["dDE_raw"].reindex(fa.index)
        both = [k for k in fa.index if fa.loc[k].get("p_holm", 1) < 0.05
                and fb.loc[k].get("p_holm", 1) < 0.05]
        out[method] = {"sign_agreement": sign_agreement(a, b), "pearson": S.pearson(a, b),
                       "lin_ccc": S.lin_ccc(a, b), "significant_in_both": both,
                       "A": a.to_dict(), "B": b.to_dict()}
    return out


# --------------------------------------------------------------------------- keywords
KEYWORDS = {"lock in / take profit": r"lock(?:ing)? in|take (?:some )?profits?|realiz",
            "gain / profit": r"\bgain|\bprofit", "loss": r"\bloss|\blosing",
            "recover / wait": r"recover|rebound|bounce|wait|patien",
            "cut losses": r"cut (?:my |the )?loss|stop[- ]loss",
            "average cost": r"average cost|cost basis|what i paid",
            "trend / momentum": r"trend|momentum|keep rising|keep falling",
            "diversify / rebalance": r"diversif|rebalanc",
            "random / unpredictable": r"random|unpredict|cannot predict|can't predict",
            "value / fundamentals": r"true value|fundamental|undervalu|overvalu"}


def keyword_counts(name: str) -> pd.DataFrame:
    """§8.4: share of texts containing each keyword group, by arm and factor level (and belief)."""
    import re
    rows = []
    for src, col in (("reasoning", ["reasoning"]),
                     ("lessons", ["lesson_1", "lesson_2", "lesson_3"])):
        df = load(name, src)
        if df is None or df.empty:
            continue
        df = df[df["run_status"] == "complete"]
        text = df[col].fillna("").astype(str).agg(" ".join, axis=1).str.lower()
        hits = {k: text.str.contains(re.compile(v)) for k, v in KEYWORDS.items()}
        for arm, ga in df.groupby("arm"):
            for k, h in hits.items():
                hh = h[ga.index]
                rows.append({"source": src, "arm": arm, "split": "all", "level": "",
                             "keyword": k, "texts": len(hh), "share": float(hh.mean())})
                for f in FACTOR_KEYS:
                    for lvl in (0, 1):
                        sel = ga[(ga["kind"] == "balanced") & (ga[f"attr_{f}"] == lvl)].index
                        if len(sel):
                            rows.append({"source": src, "arm": arm, "split": f, "level": lvl,
                                         "keyword": k, "texts": len(sel),
                                         "share": float(h[sel].mean())})
                fixed = ga[ga["kind"].isin(FIXED_KINDS)]
                for pid, gp in fixed.groupby("persona"):
                    rows.append({"source": src, "arm": arm, "split": "fixed persona",
                                 "level": pid, "keyword": k, "texts": len(gp),
                                 "share": float(h[gp.index].mean())})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- MDE (paths)
def mde_paths(pilot: DS, acfg, paths_grid=(10, 15, 20), sims=400) -> dict:
    """Phase 2.5: minimum detectable ΔDE (80% power, 5% two-sided) for one balanced factor with
    10, 15 and 20 paths, simulated from the pilot's per persona-arm-path DE residuals (after
    removing persona x arm and path means). The test is a t-test on the per-path differences
    between the 32 level-1 and 32 level-0 personas (path-clustered), 3 arms."""
    from scipy import stats as st
    ppd = T.persona_path_de(pilot.cc[pilot.cc["kind"] == "balanced"])
    out = {"method": "simulated t-test on per-path level-1 minus level-0 differences, "
                      "residuals resampled from the pilot (see analysis/final.py, mde_paths)"}
    rng = np.random.default_rng(acfg["bootstrap_seed"])
    for method in T.METHODS:
        d = ppd[ppd["method"] == method].dropna(subset=["DE"]).copy()
        if len(d) < 10:
            continue
        d["pa"] = d["persona"] + "|" + d["arm"]
        resid = d["DE"] - d.groupby("pa")["DE"].transform("mean") \
            - d.groupby("path")["DE"].transform("mean") + d["DE"].mean()
        resid = resid.to_numpy()
        n_cells = 32 * 3
        res = {"residual_sd": float(resid.std(ddof=1)),
               "missing_share": float(ppd[ppd["method"] == method]["DE"].isna().mean())}
        deltas = np.linspace(0, 0.4, 81)
        for P in paths_grid:
            power = []
            noise = np.array([[rng.choice(resid, n_cells).mean() - rng.choice(resid,
                                                                              n_cells).mean()
                               for _ in range(P)] for _ in range(sims)])
            crit = st.t.ppf(0.975, P - 1)
            sd = noise.std(axis=1, ddof=1)
            for dl in deltas:
                t = (noise.mean(1) + dl) / (sd / np.sqrt(P))
                power.append(float((np.abs(t) > crit).mean()))
            ok = [dl for dl, pw in zip(deltas, power) if pw >= 0.8]
            res[f"mde_{P}_paths"] = float(ok[0]) if ok else None
        res["propose_more_paths"] = bool((res.get("mde_10_paths") or 1) > 0.10)
        out[method] = res
    return out


# --------------------------------------------------------------------------- fixed, 20 paths
def fixed_20_paths(A: DS, ext_name: str, acfg: dict,
                   bare_ext: tuple[str, ...] = ()) -> dict[str, pd.DataFrame] | None:
    """The fixed personas (full and bare backgrounds, their belief groups) on Batch A paths 0-9
    plus the extensions' paths 10-19, same arms: cells, the manipulation checks and the belief
    contrasts (plan §5.4b, §5.4c). The main tables stay on paths 0-9."""
    ext = DS(ext_name, acfg, extra=bare_ext)
    if not ext.ok:
        return None
    pos = pd.concat([A.pos[A.pos["kind"].isin(FIXED_KINDS)], ext.pos], ignore_index=True)
    ds = DS(f"{A.name}+{ext_name}", acfg, pos=pos)
    out = {"cells": T.cells(ds.cc, ds.boot), "manipulation_check": T.manipulation(ds.cc, ds.boot),
           "beliefs": T.beliefs(ds.cc, ds.boot)}
    for df in out.values():
        df.insert(0, "paths", len(ds.paths))
        df.insert(0, "dataset", ds.name)
    return out


# --------------------------------------------------------------------------- main
def roles(cfg: dict, dummy: bool) -> dict[str, str]:
    return {r: dataset_name(cfg, st, "dummy" if dummy else "openai")
            for r, st in ROLE_STAGES.items()}


def bare_of(cfg: dict, stage: str, dummy: bool) -> tuple[str, ...]:
    """The dataset of `<stage>_bare`, if that stage is configured (merged into `stage`)."""
    b = stage + BARE_SUFFIX
    return (dataset_name(cfg, b, "dummy" if dummy else "openai"),) if b in cfg["stages"] else ()


def save(df: pd.DataFrame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def run(dummy: bool = False, robustness: bool = True) -> dict:
    cfg = load_config()
    acfg = cfg["analysis"]
    names = roles(cfg, dummy)
    out = RESULTS / ("final_dummy" if dummy else "final")
    out.mkdir(parents=True, exist_ok=True)
    dss = {r: DS(n, acfg, extra=bare_of(cfg, ROLE_STAGES[r], dummy)) for r, n in names.items()}
    dss = {r: d for r, d in dss.items() if d.ok}
    print(f"datasets: {', '.join(f'{r}={d.name}' + (f' (+{len(d.merged)} bare)' if d.merged
                                                       else '') for r, d in dss.items())
                        or 'none'}")
    tabs = {}
    for r, ds in dss.items():
        t = analyze_dataset(ds, acfg)
        tabs[r] = t
        for k, df in t.items():
            save(df, RESULTS / ds.name / "analysis" / f"{k}.csv")
        print(f"  analysed {ds.name}")
    combined = {}
    for key in ("cells", "factor_effects", "wording_test", "beliefs", "manipulation_check",
                "share_positive", "missing_de", "regression"):
        parts = [t[key] for t in tabs.values() if key in t and not t[key].empty]
        if parts:
            combined[key] = pd.concat(parts, ignore_index=True)
            save(combined[key], out / f"{key}.csv")
    reg = combined.get("regression")
    if reg is not None:
        for model in R.MODEL_KINDS:
            r = reg[reg["model"] == model]
            save(r, out / f"regression_{model}.csv")
            (out / f"regression_{model}.txt").write_text(
                r.round(4).to_string(index=False) if not r.empty else "not run\n")
    tests: dict = {"written": now(), "datasets": {r: d.name for r, d in dss.items()},
                   "merged_bare_datasets": {r: d.merged for r, d in dss.items() if d.merged}}
    # barber benchmark (qualitative)
    from llm_investors.paths import ROOT
    bm = pd.read_csv(ROOT / "data" / "benchmarks" / "barber_2007_table3_panelB.csv")
    ind = bm[bm["investor_type"] == "Individuals"].iloc[0]
    tests["benchmark_barber_2007_individuals"] = {
        "PGR": float(ind["PGR"]), "PLR": float(ind["PLR"]),
        "ratio": float(ind["PGR"] / ind["PLR"]), "page": int(ind["page"]),
        "note": "Qualitative reference only (direction and PGR/PLR ratio); daily field data."}
    A = dss.get("A")
    if A is not None:
        coefs, model_json, oos = controllability(A, dss.get("B"), acfg)
        save(coefs, out / "controllability.csv")
        write_json_atomic(out / "controllability_model.json", model_json)
        tests["rq3_out_of_sample"] = oos
        pred = (model_json.get("odean") or {}).get("predicted_A") or {}
        if pred:
            order = sorted(pred, key=pred.get)
            write_json_atomic(out / "cross_model_personas.json", {
                "ids": order[-5:][::-1] + order[:5],
                "highest_predicted": order[-5:][::-1], "lowest_predicted": order[:5],
                "predicted_DE": {p: pred[p] for p in order[-5:] + order[:5]},
                "rule": "5 highest and 5 lowest predicted DE (Odean, none arm) from the Batch A "
                        "main-effects model (plan §7.6)", "source": "controllability_model.json",
                "written": now()})
        mk = memory_knob(A, dss.get("goals"), model_json)
        save(mk, out / "memory_arms.csv")
        save(factor_by_arm(A, dss.get("goals")), out / "factor_by_arm.csv")
        if "B" in dss:
            save(dose_response(tabs["A"], dss["B"], acfg), out / "dose_response.csv")
            tests["rq2_a_vs_b"] = a_vs_b(tabs)
        if "rep1" in dss:
            icc = replicate_icc(A, dss["rep1"], acfg)
            write_json_atomic(out / "replicate_icc.json", icc)
            fr, ba = none_factor(tabs["rep1"]), none_beliefs(tabs["rep1"])
            tests["rq2_replicate_sign_agreement"] = {
                "factors": sign_agreement(none_factor(tabs["A"])["dDE_raw"], fr["dDE_raw"])
                if fr is not None else None,
                **{f"beliefs_{bg}": sign_agreement(none_beliefs(tabs["A"], background=bg)["dDE"],
                                                   none_beliefs(tabs["rep1"], background=bg)["dDE"])
                   if none_beliefs(tabs["rep1"], background=bg) is not None
                   and none_beliefs(tabs["A"], background=bg) is not None else None
                   for bg in BACKGROUNDS}}
        if "sol" in dss:
            tests["rq2_cross_model"] = cross_model(dss["sol"], A)
        rc, rcorr = regimes_table(tabs, tabs["A"])
        save(rc, out / "regimes_cells.csv")
        save(rcorr, out / "regimes_vs_base.csv")
        save(scorecard(tabs, None), out / "stability_scorecard.csv")
        save(range_table(model_json, oos, tabs), out / "range.csv")
        f20 = fixed_20_paths(A, dataset_name(cfg, EXT_STAGE, "dummy" if dummy else "openai"),
                             acfg, bare_of(cfg, EXT_STAGE, dummy))
        if f20:
            for k, df in f20.items():
                save(df, out / f"fixed_20_paths_{k}.csv")
            tests["fixed_20_paths"] = {"dataset": f20["cells"]["dataset"].iloc[0],
                                       "paths": int(f20["cells"]["paths"].iloc[0])}
        if robustness:
            specs = [R.robustness(A.pos, "factor", list(R.SPECS), acfg["wild_draws"],
                                  acfg["bootstrap_seed"]).assign(dataset=A.name)]
            for bm, kind in ((k, k) for k in BELIEF_KIND.values()):
                if (A.pos["kind"] == kind).any():
                    specs.append(R.robustness(A.pos, bm, list(R.SPECS), acfg["wild_draws"],
                                              acfg["bootstrap_seed"]).assign(dataset=A.name))
            if "B" in dss:
                specs.append(R.robustness(dss["B"].pos, "factor", [f"S{i}" for i in range(1, 11)],
                                          acfg["wild_draws"], acfg["bootstrap_seed"])
                             .assign(dataset=dss["B"].name))
            sp = pd.concat(specs, ignore_index=True)
            save(sp, out / "robustness_specs.csv")
            summ = pd.concat([R.robustness_summary(g).assign(dataset=d)
                              for d, g in sp.groupby("dataset")], ignore_index=True)
            save(summ, out / "robustness_summary.csv")
        print("  RQ2 / RQ3 tables written")
    pilot = DS(dataset_name(cfg, PILOT_STAGE, "dummy" if dummy else "openai"), acfg)
    if pilot.ok:        # the number-of-paths check (plan §7, Phase 2 step 5), kept apart
        write_json_atomic(RESULTS / pilot.name / "analysis" / "mde_paths.json",
                          {"written": now(), **mde_paths(pilot, acfg)})
    kw = pd.concat([keyword_counts(d.name).assign(dataset=d.name) for d in dss.values()],
                   ignore_index=True) if dss else pd.DataFrame()
    save(kw, out / "keyword_counts.csv")
    write_json_atomic(out / "tests.json", tests)
    from . import figures, interpret, summary
    figures.make_all(out, combined, tests, dss)
    summary.write(out, dummy)
    interpret.write(out, dummy)
    if not dummy:            # Phase 5 documents (plan §10), refreshed with the results
        from . import handoff
        handoff.run()
    print(f"-> {out}")
    return tests


def range_table(model_json, oos, tabs) -> pd.DataFrame:
    """RQ3.3: lowest and highest DE among personas (predicted and observed) beside C0 and C1."""
    rows = []
    for method, mj in model_json.items():
        pa = mj.get("predicted_A") or {}
        pb = (oos.get(method) or {}).get("predicted") or {}
        ob = (oos.get(method) or {}).get("observed") or {}
        allpred = {**pa, **pb}
        if allpred:
            rows += [{"method": method, "what": "predicted min", "persona": min(allpred,
                                                                                key=allpred.get),
                      "DE": min(allpred.values())},
                     {"method": method, "what": "predicted max", "persona": max(allpred,
                                                                                key=allpred.get),
                      "DE": max(allpred.values())}]
        A = tabs["A"]["persona_path_de"]
        obsA = A[(A["arm"] == "none") & (A["method"] == method)]
        g = obsA.groupby("persona")[list(S.KEYS)].sum()
        de = pd.Series(S.ratios(g.to_numpy())["DE"], index=g.index)
        obs = {**de.dropna().to_dict(), **{k: v for k, v in ob.items() if np.isfinite(v)}}
        bal = {k: v for k, v in obs.items() if k[0] in "AB" and k[1:].isdigit()}
        if bal:
            rows += [{"method": method, "what": "observed min", "persona": min(bal, key=bal.get),
                      "DE": min(bal.values())},
                     {"method": method, "what": "observed max", "persona": max(bal, key=bal.get),
                      "DE": max(bal.values())}]
        for c in BACKGROUNDS:
            if c in de:
                rows.append({"method": method, "what": c, "persona": c, "DE": float(de[c])})
    return pd.DataFrame(rows)


def cli():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dummy", action="store_true", help="analyse the *_dummy datasets")
    ap.add_argument("--no-robustness", action="store_true", help="skip the 13 specifications")
    a = ap.parse_args()
    run(a.dummy, not a.no_robustness)


if __name__ == "__main__":
    cli()
