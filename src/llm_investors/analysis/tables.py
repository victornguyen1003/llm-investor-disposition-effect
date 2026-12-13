"""Count-based tables for one dataset (plan §8.1, §8.3 RQ1): pooled PGR / PLR / DE / Ratio with
path-cluster bootstrap CIs, raw factor ΔDE, the wording test, belief-group contrasts with C0 and
the manipulation check. Only runs with status `complete` are used."""
from __future__ import annotations

import numpy as np
import pandas as pd

from llm_investors.agents.personas import (BACKGROUNDS, BELIEF_GROUPS, BELIEF_KIND, FACTOR_KEYS,
                                           WORDING_PAIRS)

from . import stats as S

METHODS = ("odean", "barber")
METRICS = ("PGR", "PLR", "DE", "Ratio")


def cell_counts(pos: pd.DataFrame) -> pd.DataFrame:
    """One row per run x method with RG, RL, PG, PL (complete runs only)."""
    p = pos[(pos["run_status"] == "complete") & pos["gain"].notna()].copy()
    p["RG"] = (p["sold"] == 1) & (p["gain"] == 1)
    p["RL"] = (p["sold"] == 1) & (p["gain"] == 0)
    p["PG"] = (p["sold"] == 0) & (p["gain"] == 1)
    p["PL"] = (p["sold"] == 0) & (p["gain"] == 0)
    keys = ["run_id", "persona", "kind", "belief", "arm", "path"] + \
        [f"attr_{k}" for k in FACTOR_KEYS]
    out = []
    for method in METHODS:
        q = p[p["sale_month"] == 1] if method == "odean" else p
        c = q.groupby(keys, observed=True)[list(S.KEYS)].sum().reset_index()
        c["method"] = method
        out.append(c)
    return pd.concat(out, ignore_index=True)


class Counter:
    """Counts by path for any subset of cells, aligned to one PathBoot."""

    def __init__(self, cc: pd.DataFrame, boot: S.PathBoot):
        self.cc, self.boot = cc, boot

    def by_path(self, mask: pd.Series, method: str) -> np.ndarray:
        c = self.cc[mask & (self.cc["method"] == method)]
        arr = np.zeros((len(self.boot.paths), 4))
        if len(c):
            g = c.groupby("path")[list(S.KEYS)].sum()
            for path, row in g.iterrows():
                if path in self.boot.pos:
                    arr[self.boot.pos[path]] += row.to_numpy(float)
        return arr

    def pooled(self, mask, method):
        """point dict and bootstrap dict of PGR/PLR/DE/Ratio arrays."""
        pt, bt = self.boot.stat(self.by_path(mask, method))
        return {**S.ratios(pt), "counts": pt}, S.ratios(bt)


def _arms(cc):
    arms = [a for a in ("none", "log", "reflect", "reflect_performance", "reflect_persona")
            if a in set(cc["arm"])]
    return arms + (["all"] if len(arms) > 1 else [])


def _arm_mask(cc, arm):
    return cc["arm"].notna() if arm == "all" else cc["arm"] == arm


GROUPS = {"balanced": lambda c: c["kind"] == "balanced",
          **{bg: (lambda b: lambda c: c["kind"] == b)(bg) for bg in BACKGROUNDS},
          **{f"belief group ({bg})": (lambda k: lambda c: c["kind"] == k)(k)
             for bg, k in BELIEF_KIND.items()}}


def cells(cc, boot) -> pd.DataFrame:
    """RQ1.1: C0, C1, the pooled balanced personas (and the pooled belief group) by arm."""
    K = Counter(cc, boot)
    rows = []
    for arm in _arms(cc):
        for gname, gf in GROUPS.items():
            mask = gf(cc) & _arm_mask(cc, arm)
            if not mask.any():
                continue
            for method in METHODS:
                pt, bt = K.pooled(mask, method)
                r = {"group": gname, "arm": arm, "method": method,
                     "runs": int(cc[mask & (cc["method"] == method)]["run_id"].nunique()),
                     **{k: int(v) for k, v in zip(S.KEYS, pt["counts"])}}
                for m in METRICS:
                    r[m] = float(pt[m])
                    r[f"{m}_lo"], r[f"{m}_hi"] = S.ci(bt[m])
                rows.append(r)
    return pd.DataFrame(rows)


def share_positive(cc, boot) -> pd.DataFrame:
    """RQ1.2: share of balanced personas with DE > 0 (pooled over paths), by arm."""
    rows = []
    bal = cc[cc["kind"] == "balanced"]
    for arm in _arms(bal):
        for method in METHODS:
            c = bal[_arm_mask(bal, arm) & (bal["method"] == method)]
            if c.empty:
                continue
            personas = sorted(c["persona"].unique())
            arr = np.zeros((len(personas), len(boot.paths), 4))
            pi = {p: i for i, p in enumerate(personas)}
            g = c.groupby(["persona", "path"])[list(S.KEYS)].sum()
            for (per, path), row in g.iterrows():
                arr[pi[per], boot.pos[path]] += row.to_numpy(float)
            de_pt = S.ratios(arr.sum(1))["DE"]
            de_bt = S.ratios(np.einsum("bp,npk->bnk", boot.W, arr))["DE"]
            share = lambda d: np.nanmean(d > 0, axis=-1) if d.size else np.nan  # noqa
            pt = float(np.mean(de_pt[np.isfinite(de_pt)] > 0)) if np.isfinite(de_pt).any() \
                else np.nan
            bt = np.array([np.mean(r[np.isfinite(r)] > 0) if np.isfinite(r).any() else np.nan
                           for r in de_bt])
            lo, hi = S.ci(bt)
            rows.append({"arm": arm, "method": method, "personas": len(personas),
                         "personas_DE_defined": int(np.isfinite(de_pt).sum()),
                         "share_DE_positive": pt, "lo": lo, "hi": hi})
    return pd.DataFrame(rows)


def factor_raw(cc, boot) -> pd.DataFrame:
    """RQ1.3 (raw): pooled DE of balanced personas at level 1 minus level 0, with the PGR and
    PLR changes, by arm and counting method."""
    K = Counter(cc, boot)
    bal = cc["kind"] == "balanced"
    rows = []
    for arm in _arms(cc[bal]):
        am = bal & _arm_mask(cc, arm)
        for method in METHODS:
            for k in FACTOR_KEYS:
                p1, b1 = K.pooled(am & (cc[f"attr_{k}"] == 1), method)
                p0, b0 = K.pooled(am & (cc[f"attr_{k}"] == 0), method)
                r = {"factor": k, "arm": arm, "method": method}
                for m in ("DE", "PGR", "PLR"):
                    d = b1[m] - b0[m]
                    r[f"d{m}_raw"] = float(p1[m] - p0[m])
                    r[f"d{m}_lo"], r[f"d{m}_hi"] = S.ci(d)
                r["dDE_boot_p"] = S.boot_p(b1["DE"] - b0["DE"])
                rows.append(r)
    return pd.DataFrame(rows)


def wording(cc, boot) -> pd.DataFrame:
    """RQ1.4: original vs feelings-only ΔDE for each preference, and their difference."""
    K = Counter(cc, boot)
    bal = cc["kind"] == "balanced"
    rows = []
    for arm in _arms(cc[bal]):
        am = bal & _arm_mask(cc, arm)
        for method in METHODS:
            for orig, feel in WORDING_PAIRS:
                out = {}
                for k in (orig, feel):
                    p1, b1 = K.pooled(am & (cc[f"attr_{k}"] == 1), method)
                    p0, b0 = K.pooled(am & (cc[f"attr_{k}"] == 0), method)
                    out[k] = (p1["DE"] - p0["DE"], b1["DE"] - b0["DE"])
                diff_b = out[orig][1] - out[feel][1]
                r = {"preference": orig, "arm": arm, "method": method,
                     "dDE_original": float(out[orig][0]), "dDE_feelings": float(out[feel][0]),
                     "difference": float(out[orig][0] - out[feel][0])}
                r["original_lo"], r["original_hi"] = S.ci(out[orig][1])
                r["feelings_lo"], r["feelings_hi"] = S.ci(out[feel][1])
                r["difference_lo"], r["difference_hi"] = S.ci(diff_b)
                r["difference_boot_p"] = S.boot_p(diff_b)
                rows.append(r)
    return pd.DataFrame(rows)


def versus_c0(cc, boot, persona_ids: list[str], ref: str = "C0") -> pd.DataFrame:
    """Each persona's DE minus the reference persona's (C0 or C1) on the same arms and paths
    (paired by construction)."""
    K = Counter(cc, boot)
    rows = []
    for arm in _arms(cc):
        am = _arm_mask(cc, arm)
        c0m = am & (cc["persona"] == ref)
        if not c0m.any():
            continue
        for method in METHODS:
            p0, b0 = K.pooled(c0m, method)
            for pid in persona_ids:
                m = am & (cc["persona"] == pid)
                if not m.any():
                    continue
                p1, b1 = K.pooled(m, method)
                r = {"persona": pid, "background": ref, "arm": arm, "method": method,
                     "DE": float(p1["DE"]), "DE_background": float(p0["DE"])}
                for met in ("DE", "PGR", "PLR"):
                    r[f"d{met}"] = float(p1[met] - p0[met])
                    r[f"d{met}_lo"], r[f"d{met}_hi"] = S.ci(b1[met] - b0[met])
                r["boot_p"] = S.boot_p(b1["DE"] - b0["DE"])
                rows.append(r)
    return pd.DataFrame(rows)


def beliefs(cc, boot) -> pd.DataFrame:
    """Both belief groups: BL1-BL5 vs C0 and BC1-BC5 vs C1. Holm within each background,
    arm and counting method (5 beliefs)."""
    parts = [versus_c0(cc, boot, [p for p, (_, b) in BELIEF_GROUPS.items() if b == bg], bg)
             for bg in BACKGROUNDS]
    parts = [x for x in parts if not x.empty]
    if not parts:
        return pd.DataFrame()
    t = pd.concat(parts, ignore_index=True)
    t.insert(1, "belief", t["persona"].map(lambda p: BELIEF_GROUPS[p][0]))
    t["boot_p_holm"] = np.nan
    for _, g in t.groupby(["background", "arm", "method"]):
        t.loc[g.index, "boot_p_holm"] = S.holm(g["boot_p"].to_numpy())
    return t


def manipulation(cc, boot) -> pd.DataFrame:
    """RQ1.6: DE(C1) - DE(C0) and DE(N1) - DE(N0), paired over paths."""
    parts = [versus_c0(cc, boot, [c], ref) for c, ref in (("C1", "C0"), ("N1", "N0"))]
    parts = [x for x in parts if not x.empty]
    t = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    if not t.empty:
        t["cue_above_background"] = t["dDE"] > 0
    return t


def persona_path_de(cc) -> pd.DataFrame:
    """Per persona x arm x path DE (both methods); missing where undefined (never 0)."""
    g = cc.groupby(["persona", "kind", "arm", "path", "method"])[list(S.KEYS)].sum() \
        .reset_index()
    r = S.ratios(g[list(S.KEYS)].to_numpy())
    for m in METRICS:
        g[m] = r[m]
    return g


def per_persona_de(cc, arm: str | None = None, method: str = "odean",
                   paths=None) -> pd.Series:
    c = cc[cc["method"] == method]
    if arm:
        c = c[c["arm"] == arm]
    if paths is not None:
        c = c[c["path"].isin(paths)]
    g = c.groupby("persona")[list(S.KEYS)].sum()
    return pd.Series(S.ratios(g.to_numpy())["DE"], index=g.index)


def missing_shares(ppd: pd.DataFrame) -> pd.DataFrame:
    return (ppd.assign(missing=ppd["DE"].isna())
            .groupby(["kind", "arm", "method"])["missing"].agg(["mean", "size"])
            .rename(columns={"mean": "share_missing", "size": "cells"}).reset_index())
