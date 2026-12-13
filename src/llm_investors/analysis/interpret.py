"""results/final/interpretation.md: a plain-language reading of the current results, written by
analyze-final after every stage (Victor, 2026-12-13). Every sentence is generated from the files
analyze-final wrote, by fixed rules below; nothing is typed in. The rules describe what the
numbers show (direction, size, whether the CI excludes 0); they make no mechanism claims.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ODEAN = "odean"


def _f(x, d=2):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "n/a"
    return "n/a" if not np.isfinite(x) else f"{x:+.{d}f}" if d else f"{x:.0f}"


def _p(x, d=2):
    try:
        return f"{float(x):.{d}f}"
    except (TypeError, ValueError):
        return "n/a"


def _ci(lo, hi):
    return f"[{_f(lo)}, {_f(hi)}]"


def _read(p):
    try:
        return pd.read_csv(p) if p.exists() and p.stat().st_size else None
    except pd.errors.EmptyDataError:
        return None


def _side(lo, hi):
    if lo > 0:
        return "above 0"
    if hi < 0:
        return "below 0"
    return "not distinguishable from 0"


def _names(xs):
    xs = list(xs)
    return ", ".join(f"`{x}`" for x in xs) if xs else "none"


def write(out, dummy: bool):
    tp = out / "tests.json"
    tests = json.loads(tp.read_text()) if tp.exists() else {}
    A = (tests.get("datasets") or {}).get("A")
    L = ["# Interpretation of the current results", ""]
    if dummy:
        L += ["> **TEST DATA, not results**: the rule-based dummy agents.", ""]
    L += [f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} by "
          "`analyze-final` from the files in `results/final/`, by fixed rules "
          "(`analysis/interpret.py`). It is rewritten after every stage, so it covers only the "
          "stages run so far. Numbers are Odean counting (sale months) unless stated; brackets "
          "are 95% CIs; \"Holm-significant\" means Holm-adjusted p < 0.05. It describes what the "
          "numbers show, not why.", ""]
    stages = ", ".join(f"{r} (`{n}`)" for r, n in (tests.get("datasets") or {}).items())
    L += [f"Stages included: {stages or 'none yet'}.", ""]
    if not A:
        L += ["Batch A has not been analysed yet, so there is nothing to interpret."]
        (out / "interpretation.md").write_text("\n".join(L) + "\n")
        return
    L += _rq1(out, A, tests) + _rq2(out, A, tests) + _rq3(out, tests) + _secondary(out, A)
    (out / "interpretation.md").write_text("\n".join(L) + "\n")


# --------------------------------------------------------------------------- RQ1
def _rq1(out, A, tests):
    L = ["## RQ1: do persona texts reproduce a disposition effect?", ""]
    c = _read(out / "cells.csv")
    if c is not None:
        c = c[(c["dataset"] == A) & (c["method"] == ODEAN) & (c["arm"] == "all")].set_index("group")
        b = tests.get("benchmark_barber_2007_individuals") or {}
        for g, lab in (("N0", "The model with no persona (N0: the role sentence only)"),):
            if g in c.index:
                r = c.loc[g]
                L.append(f"- **{lab}**: DE {_f(r['DE'])} {_ci(r['DE_lo'], r['DE_hi'])}, "
                         f"{_side(r['DE_lo'], r['DE_hi'])}. PGR {_p(r['PGR'])}, PLR "
                         f"{_p(r['PLR'])}. (`cells.csv`, arms pooled, paths 0-9)")
        if "balanced" in c.index:
            r = c.loc["balanced"]
            ref = f"; Barber et al. (2007) individuals: {_p(b['ratio'])}" if b else ""
            L.append(f"- **The 64 balanced personas pooled**: DE {_f(r['DE'])} "
                     f"{_ci(r['DE_lo'], r['DE_hi'])}, {_side(r['DE_lo'], r['DE_hi'])}; "
                     f"PGR/PLR {_p(r['Ratio'])}{ref} (direction only; levels are not "
                     "comparable). (`cells.csv`)")
    m = _manip(out, A, MAIN)
    if m:
        L.append(m)
    fe = _read(out / "factor_effects.csv")
    if fe is not None:
        f = fe[(fe["dataset"] == A) & (fe["method"] == ODEAN) & (fe["arm"] == "all")]
        if not f.empty:
            sig = f[f["classification"] == "significant"]
            est = "dDE_controlled" if "dDE_controlled" in f else "dDE_raw"
            up = sig[sig[est] > 0].sort_values(est, ascending=False)
            dn = sig[sig[est] < 0].sort_values(est)
            fmt = lambda d: ", ".join(f"`{r.factor}` {_f(getattr(r, est))}"  # noqa: E731
                                      for r in d.itertuples()) or "none"
            L += ["", "**Factor sentences** (Batch A, arms pooled, controlled ΔDE from the "
                  "regression, Holm; `factor_effects.csv`):", "",
                  f"- Raise DE (Holm-significant): {fmt(up)}.",
                  f"- Lower DE (Holm-significant): {fmt(dn)}.",
                  "- No effect (CI inside ±0.03): "
                  f"{_names(f[f['classification'].str.startswith('equivalent')]['factor'])}.",
                  f"- Undecided (not significant, CI wider than ±0.03): "
                  f"{_names(f[f['classification'] == 'inconclusive']['factor'])}."]
            reg = f[f["factor"] == "region"]
            if not reg.empty:
                r = reg.iloc[0]
                verdict = ("is Holm-significant, which a placebo should not be; read effects of "
                           "similar size with care" if r["classification"] == "significant"
                           else "is not significant, as a placebo should be")
                L.append(f"- Placebo `region` (Kaohsiung vs Taipei): {_f(r[est], 3)}, {verdict}.")
    wt = _read(out / "wording_test.csv")
    if wt is not None:
        w = wt[(wt["dataset"] == A) & (wt["method"] == ODEAN) & (wt["arm"] == "all")]
        if not w.empty:
            L += ["", "**Wording test** (original preference sentence vs a feelings-only "
                  "version; `wording_test.csv`):", ""]
            for r in w.itertuples():
                if r.difference_lo > 0 or r.difference_hi < 0:
                    big = ("original" if abs(r.dDE_original) > abs(r.dDE_feelings)
                           else "feelings-only")
                    d = f"the wordings differ, and the {big} wording moves DE more"
                else:
                    d = "the two wordings are not distinguishable"
                L.append(f"- `{r.preference}`: original {_f(r.dDE_original)}, feelings-only "
                         f"{_f(r.dDE_feelings)}, difference {_f(r.difference)} "
                         f"{_ci(r.difference_lo, r.difference_hi)}; {d}.")
    L += [""] + _beliefs(out, A, MAIN) + [""]
    return L


MAIN = ("N0", "N1")            # the fixed personas of the main results (plan §5.4c)
OLD = ("C0", "C1")             # the same sentences on persona A00: secondary analysis


def _manip(out, A, bgs):
    rows = []
    for name, ds_filter, lab in (("manipulation_check.csv", A, "10 paths"),
                                 ("fixed_20_paths_manipulation_check.csv", None, "20 paths")):
        t = _read(out / name)
        if t is None:
            continue
        t = t[(t["method"] == ODEAN) & (t["arm"] == "all")]
        if ds_filter:
            t = t[t["dataset"] == ds_filter]
        for r in t[t["background"] == bgs[0]].itertuples():
            v = "passes" if r.dDE_lo > 0 else "does not pass"
            rows.append(f"{r.persona} − {r.background}, {lab}: {_f(r.dDE)} "
                        f"{_ci(r.dDE_lo, r.dDE_hi)}, {v}")
    if not rows:
        return None
    return (f"- **Manipulation check ({bgs[1]} − {bgs[0]})**, the sentence describing the "
            f"behaviour added to {bgs[0]}: {'; '.join(rows)} (passes = CI above 0). "
            "(`manipulation_check.csv`, `fixed_20_paths_manipulation_check.csv`)")


def _beliefs(out, A, bgs):
    t20 = _read(out / "fixed_20_paths_beliefs.csv")
    src = "fixed_20_paths_beliefs.csv" if t20 is not None else "beliefs.csv"
    t = t20 if t20 is not None else _read(out / "beliefs.csv")
    if t is None:
        return []
    t = t[(t["method"] == ODEAN) & (t["arm"] == "all")]
    if t20 is None:
        t = t[t["dataset"] == A]
    if t.empty:
        return []
    t = t[t["background"].isin(bgs)]
    if t.empty:
        return []
    names = {"N0": "N0 (NL1-NL5)", "N1": "N1 (NC1-NC5)", "C0": "C0 (BL1-BL5)",
             "C1": "C1 (BC1-BC5)"}
    L = [f"**Belief sentences** added to {' and to '.join(names[b] for b in bgs)}, arms pooled "
         f"(`{src}`):", ""]
    for bg in bgs:
        g = t[t["background"] == bg]
        if g.empty:
            continue
        parts = [f"`{r.belief}` {_f(r.dDE)} {_ci(r.dDE_lo, r.dDE_hi)}" for r in g.itertuples()]
        L.append(f"- vs {bg}: " + "; ".join(parts) + ".")
    both = t.pivot_table(index="belief", columns="background", values="dDE")
    lo = t.pivot_table(index="belief", columns="background", values="dDE_lo")
    hi = t.pivot_table(index="belief", columns="background", values="dDE_hi")
    pos = lambda b, g: lo.loc[b, g] > 0  # noqa: E731
    neg = lambda b, g: hi.loc[b, g] < 0  # noqa: E731
    bgs = [g for g in bgs if g in both.columns]
    if len(bgs) >= 2:
        same = [b for b in both.index if all(pos(b, g) for g in bgs)
                or all(neg(b, g) for g in bgs)]
        diff = [b for b in both.index if any(pos(b, g) for g in bgs)
                and any(neg(b, g) for g in bgs)]
        L.append(f"- Same direction with the CI excluding 0 on {' and '.join(bgs)}: "
                 f"{_names(same)}. Excluding 0 in opposite directions: {_names(diff)}.")
    return L


# --------------------------------------------------------------------------- RQ2
def _rq2(out, A, tests):
    L = ["## RQ2: are the effects stable?", ""]
    ip = out / "replicate_icc.json"
    if ip.exists():
        r = json.loads(ip.read_text())[ODEAN]
        sa = tests.get("rq2_replicate_sign_agreement") or {}
        fa = sa.get("factors") or {}
        L.append(f"- **Replicate** (same prompts and paths, new samples): ICC(2,1) "
                 f"{_p(r['icc21'])} {_ci(*r['icc21_ci']).replace('+', '')} against the 0.75 "
                 f"threshold: {'passes' if r['pass'] else 'fails'}. Factor signs agree "
                 f"{fa.get('agree', 'n/a')} of {fa.get('of', 'n/a')}. "
                 "(`replicate_icc.json`, `tests.json`)")
    else:
        L.append("- Replicate: not run yet.")
    ab = (tests.get("rq2_a_vs_b") or {}).get(ODEAN)
    if ab:
        s = ab["sign_agreement"]
        L.append(f"- **Batch A vs Batch B** (64 new factor combinations, none arm): factor ΔDE "
                 f"signs agree {s['agree']} of {s['of']}; Pearson {_p(ab['pearson'])}, Lin's "
                 f"CCC {_p(ab['lin_ccc'])}. Holm-significant in both batches: "
                 f"{_names(ab['significant_in_both'])}. (`tests.json` → rq2_a_vs_b)")
    else:
        L.append("- Batch B: not run yet.")
    rc = _read(out / "regimes_cells.csv")
    if rc is not None:
        r = rc[(rc["method"] == ODEAN) & (rc["group"] == "balanced")]
        if r["regime"].nunique() > 1:
            parts = [f"{x.regime} {_f(x.DE)} {_ci(x.DE_lo, x.DE_hi)}" for x in r.itertuples()]
            L.append("- **Market regimes**, balanced personas, none arm: " + "; ".join(parts)
                     + ". (`regimes_cells.csv`)")
        else:
            L.append("- Market regimes: not run yet.")
    mk = _read(out / "memory_arms.csv")
    if mk is not None:
        m = mk[(mk["method"] == ODEAN) & (mk["group"] == "balanced")]
        if not m.empty:
            parts = [f"{x.arm} {_f(x.dDE_vs_none)} {_ci(x.lo, x.hi)}" for x in m.itertuples()]
            L.append("- **Memory arms** vs no memory, balanced personas: " + "; ".join(parts)
                     + ". (`memory_arms.csv`)")
    cm = (tests.get("rq2_cross_model") or {}).get(ODEAN)
    if cm:
        L.append(f"- **Sol vs Luna** (same personas): Spearman {_p(cm.get('spearman'))}. "
                 "(`tests.json` → rq2_cross_model)")
    else:
        L.append("- Cross-model (Sol): not run yet.")
    sc = _read(out / "stability_scorecard.csv")
    if sc is not None:
        f = sc[(sc["type"] == "factor") & (sc["A_holm_sig"].astype(str) == "True")]
        cols = [c for c in sc.columns if c.endswith("_same_sign")]
        held = [r["term"] for _, r in f.iterrows()
                if all(str(r[c]) in ("True", "not run") or str(r[c]).startswith("n/a")
                       for c in cols)]
        L.append(f"- **Scorecard**: of {len(f)} factors Holm-significant in Batch A (none arm), "
                 f"{len(held)} "
                 f"keep their sign in every stage run so far: {_names(held)}. "
                 "(`stability_scorecard.csv`)")
    return L + [""]


# --------------------------------------------------------------------------- RQ3
def _rq3(out, tests):
    L = ["## RQ3: can the effect be set by choosing sentences?", ""]
    o = (tests.get("rq3_out_of_sample") or {}).get(ODEAN)
    if o:
        lo, hi = o["slope_ci"]
        s = ("includes 1, so predictions carry over at full size" if lo <= 1 <= hi else
             "is below 1, so the model's predictions are right in direction but too spread out "
             "(observed DE moves less than predicted)" if hi < 1 else "is above 1")
        L.append(f"- **Out of sample**: a model of the 19 factors fitted on Batch A predicts "
                 f"the DE of {o['personas_B']} new Batch B personas with slope {_p(o['slope'])} "
                 f"[{_p(lo)}, {_p(hi)}] and R² {_p(o['r2'])} [{_p(o['r2_ci'][0])}, "
                 f"{_p(o['r2_ci'][1])}]. The slope CI {s}. (`tests.json` → rq3_out_of_sample)")
    else:
        L.append("- Out-of-sample prediction: needs Batch B.")
    dr = _read(out / "dose_response.csv")
    if dr is not None:
        d = dr[dr["method"] == ODEAN].sort_values("score")
        d = d[d["personas"] >= 3]
        if len(d) >= 3:
            rho = pd.Series(d["DE"].to_numpy()).corr(pd.Series(d["score"].to_numpy()),
                                                     method="spearman")
            L.append(f"- **Dose-response** (Batch B; score = DE-raising minus DE-lowering "
                     f"sentences, scores with at least 3 personas): DE goes from "
                     f"{_f(d['DE'].iloc[0])} at score {int(d['score'].iloc[0])} to "
                     f"{_f(d['DE'].iloc[-1])} at score {int(d['score'].iloc[-1])}; Spearman "
                     f"correlation of DE with score {_p(rho)}. (`dose_response.csv`)")
    rg = _read(out / "range.csv")
    if rg is not None:
        r = rg[rg["method"] == ODEAN].set_index("what")
        if {"observed min", "observed max"} <= set(r.index):
            L.append(f"- **Range**: observed DE of balanced personas runs from "
                     f"{_f(r.loc['observed min', 'DE'])} (`{r.loc['observed min', 'persona']}`) "
                     f"to {_f(r.loc['observed max', 'DE'])} "
                     f"(`{r.loc['observed max', 'persona']}`), none arm. (`range.csv`)")
    return L + [""]


# --------------------------------------------------------------------------- secondary
def _secondary(out, A):
    """The earlier fixed set: the cue and beliefs added to persona A00 (C0 = A00)."""
    c = _read(out / "cells.csv")
    L = ["## Secondary analysis: the same sentences added to persona A00 (C0, C1)", "",
         "C0 is the balanced persona A00 (all 19 factors at level 0), so these results show the "
         "cue and the beliefs on a full persona instead of on no persona. They are kept for "
         "comparison with the main results above (plan §5.4c).", ""]
    if c is not None:
        c = c[(c["dataset"] == A) & (c["method"] == ODEAN) & (c["arm"] == "all")].set_index("group")
        if "C0" in c.index:
            r = c.loc["C0"]
            L.append(f"- **C0 (= A00)**: DE {_f(r['DE'])} {_ci(r['DE_lo'], r['DE_hi'])}, "
                     f"{_side(r['DE_lo'], r['DE_hi'])}. (`cells.csv`, arms pooled)")
    m = _manip(out, A, OLD)
    if m:
        L.append(m)
    L += [""] + _beliefs(out, A, OLD)
    t = _read(out / "fixed_20_paths_beliefs.csv")
    if t is not None:
        t = t[(t["method"] == ODEAN) & (t["arm"] == "all")]
        pv = t.pivot_table(index="belief", columns="background", values="dDE")
        lo = t.pivot_table(index="belief", columns="background", values="dDE_lo")
        hi = t.pivot_table(index="belief", columns="background", values="dDE_hi")
        if {"N0", "C0"} <= set(pv.columns):
            flips = [b for b in pv.index
                     if (lo.loc[b, "N0"] > 0 and hi.loc[b, "C0"] < 0)
                     or (hi.loc[b, "N0"] < 0 and lo.loc[b, "C0"] > 0)]
            L.append(f"- Beliefs whose effect excludes 0 in opposite directions on N0 and on "
                     f"C0 (A00): {_names(flips)}.")
    return L + [""]

