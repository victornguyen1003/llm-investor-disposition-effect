"""Extra analyses added after the internal review of the written report (Dec 2026).

Run from the repository root:  python3 -m llm_investors.analysis.review_extras
(or  PYTHONPATH=src python3 src/llm_investors/analysis/review_extras.py)

Reads only committed datasets (results/final_*/runs.csv, results/final/*.json|csv); makes no API
calls. Writes to results/final/:

  foldover.csv        Batch A, Batch B and the pooled A+B fold-over estimate of each factor's raw
                      ΔDE (none arm), with path-bootstrap CIs and Holm-adjusted p-values. Pooling the
                      two fractions removes the three-factor interactions whose sign flips between
                      them; (A − B)/2 estimates that aliased interaction part.
  review_extras.json  ICC(2,1) with the McGraw–Wong F-based 95% CI, the R² of the out-of-sample
                      prediction with a persona-level bootstrap CI, and the RQ3 targeting example.
  rq3_targets.csv     For target DE 0.10 / 0.40 / 0.70: the 5 Batch B personas whose Batch A
                      prediction is closest, and the group's observed DE with a path-bootstrap CI.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[3]
RES = ROOT / "results"
OUT = RES / "final"
FACTORS = ["loss_sensitivity", "mental_accounting", "regret_aversion", "realization_utility",
           "loss_sensitivity_f", "mental_accounting_f", "regret_aversion_f", "realization_utility_f",
           "financial_literacy", "experience", "professional", "age", "gender", "trading_activity",
           "income_stability", "dependents", "horizon", "wealth_share", "region"]
KEYS = ("RG", "RL", "PG", "PL")
DRAWS, SEED = 2000, 0


def load_runs(dataset: str, method: str = "odean") -> list[dict]:
    suffix = "" if method == "odean" else "_allmonths"
    out = []
    with open(RES / dataset / "runs.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["kind"] != "balanced" or r["arm"] != "none":
                continue
            out.append({"persona": r["persona"], "path": int(r["path"]),
                        "x": {k: int(r[f"attr_{k}"]) for k in FACTORS},
                        "c": np.array([float(r[k + suffix]) for k in KEYS])})
    return out


def de(c):
    c = np.asarray(c, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return c[..., 0] / (c[..., 0] + c[..., 2]) - c[..., 1] / (c[..., 1] + c[..., 3])


def boot_weights(paths, draws=DRAWS, seed=SEED):
    paths = sorted(paths)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(paths), size=(draws, len(paths)))
    W = np.zeros((draws, len(paths)))
    np.add.at(W, (np.repeat(np.arange(draws), len(paths)), idx.ravel()), 1)
    return paths, W


def by_path(runs, sel, paths):
    pos = {p: i for i, p in enumerate(paths)}
    M = np.zeros((len(paths), 4))
    for r in runs:
        if sel(r):
            M[pos[r["path"]]] += r["c"]
    return M


def factor_delta(runs, f, paths, W):
    on = by_path(runs, lambda r: r["x"][f] == 1, paths)
    off = by_path(runs, lambda r: r["x"][f] == 0, paths)
    return de(on.sum(0)) - de(off.sum(0)), de(W @ on) - de(W @ off)


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    run = 0.0
    for r, i in enumerate(order):
        run = max(run, (len(p) - r) * p[i])
        adj[i] = min(1.0, run)
    return adj


def bp(b):
    b = b[np.isfinite(b)]
    return float(min(1.0, 2 * min((b <= 0).mean(), (b >= 0).mean())))


def foldover(method="odean") -> list[dict]:
    A = load_runs("final_gpt-6-luna_A", method)
    B = load_runs("final_gpt-6-luna_B", method)
    paths, W = boot_weights({r["path"] for r in A} | {r["path"] for r in B})
    rows = []
    for f in FACTORS:
        a, ab = factor_delta(A, f, paths, W)
        b, bb = factor_delta(B, f, paths, W)
        p, pb = factor_delta(A + B, f, paths, W)
        half, hb = (a - b) / 2, (ab - bb) / 2
        rows.append({"factor": f, "method": method, "A": a, "B": b, "pooled": p,
                     "pooled_lo": np.nanquantile(pb, .025), "pooled_hi": np.nanquantile(pb, .975),
                     "pooled_p": bp(pb), "half_diff": half,
                     "half_diff_lo": np.nanquantile(hb, .025), "half_diff_hi": np.nanquantile(hb, .975),
                     "half_diff_p": bp(hb)})
    for key in ("pooled_p", "half_diff_p"):
        adj = holm([r[key] for r in rows])
        for r, v in zip(rows, adj):
            r[key + "_holm"] = v
    for r in rows:
        inside = -0.03 <= r["pooled_lo"] and r["pooled_hi"] <= 0.03
        r["class"] = ("significant" if r["pooled_p_holm"] < 0.05 else
                      "equivalent to zero" if inside else "inconclusive")
    return rows


def icc_f_ci(x, y, alpha=0.05):
    """ICC(2,1) and its exact F-based CI (McGraw & Wong, 1996, case 2A)."""
    X = np.column_stack([x, y]).astype(float)
    X = X[np.isfinite(X).all(1)]
    n, k = X.shape
    gm = X.mean()
    msr = k * ((X.mean(1) - gm) ** 2).sum() / (n - 1)
    msc = n * ((X.mean(0) - gm) ** 2).sum() / (k - 1)
    sse = ((X - X.mean(1, keepdims=True) - X.mean(0, keepdims=True) + gm) ** 2).sum()
    mse = sse / ((n - 1) * (k - 1))
    icc = (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)
    a = k * icc / (n * (1 - icc))
    b = 1 + k * icc * (n - 1) / (n * (1 - icc))
    v = (a * msc + b * mse) ** 2 / ((a * msc) ** 2 / (k - 1) + (b * mse) ** 2 / ((n - 1) * (k - 1)))
    fl, fu = stats.f.ppf(1 - alpha / 2, n - 1, v), stats.f.ppf(1 - alpha / 2, v, n - 1)
    lo = n * (msr - fl * mse) / (fl * (k * msc + (k * n - k - n) * mse) + n * msr)
    hi = n * (fu * msr - mse) / (k * msc + (k * n - k - n) * mse + n * fu * msr)
    return float(icc), float(lo), float(hi), int(n)


def r2_persona_boot(pred, obs, draws=DRAWS, seed=SEED):
    pred, obs = np.asarray(pred, float), np.asarray(obs, float)
    ok = np.isfinite(pred) & np.isfinite(obs)
    pred, obs = pred[ok], obs[ok]
    r2 = lambda p, o: float(np.corrcoef(p, o)[0, 1] ** 2)
    rng = np.random.default_rng(seed)
    bs = [r2(pred[i], obs[i]) for i in rng.integers(0, len(pred), size=(draws, len(pred)))]
    return r2(pred, obs), float(np.quantile(bs, .025)), float(np.quantile(bs, .975))


def rq3_targets(pred: dict, obs: dict, targets=(0.10, 0.40, 0.70), k: int = 5) -> tuple[list[dict], dict]:
    """Targeting example for RQ3: for each target DE, take the k Batch B personas whose Batch A
    prediction is closest (a synthetic client group, not one persona) and report the group's
    pooled observed DE with a path-bootstrap CI. Also returns single-persona prediction error."""
    B = load_runs("final_gpt-6-luna_B")
    paths, W = boot_weights({r["path"] for r in B})
    out = []
    for t in targets:
        ids = sorted(pred, key=lambda i: abs(pred[i] - t))[:k]
        M = by_path(B, lambda r: r["persona"] in ids, paths)
        bb = de(W @ M)
        out.append({"target": t, "personas": " ".join(sorted(ids)), "k": k,
                    "predicted_mean": float(np.mean([pred[i] for i in ids])),
                    "observed": float(de(M.sum(0))),
                    "lo": float(np.nanquantile(bb, .025)), "hi": float(np.nanquantile(bb, .975))})
    ok = [i for i in pred if obs.get(i) is not None]
    e = np.array([obs[i] - pred[i] for i in ok])
    err = {"rmse": float(np.sqrt((e ** 2).mean())), "mae": float(np.abs(e).mean()), "personas": len(ok)}
    return out, err


def write_csv(path: Path, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("wrote", path.relative_to(ROOT))


def main() -> None:
    write_csv(OUT / "foldover.csv", foldover("odean") + foldover("barber"))
    rep = json.loads((OUT / "replicate_icc.json").read_text(encoding="utf-8"))["odean"]["per_persona"]
    oos = json.loads((OUT / "tests.json").read_text(encoding="utf-8"))["rq3_out_of_sample"]["odean"]
    ids = list(oos["predicted"])
    icc, lo, hi, n = icc_f_ci(rep["original"], rep["replicate"])
    r2, r2lo, r2hi = r2_persona_boot([oos["predicted"][i] for i in ids], [oos["observed"][i] for i in ids])
    tg, err = rq3_targets({i: oos["predicted"][i] for i in ids if oos["predicted"][i] is not None},
                          oos["observed"])
    write_csv(OUT / "rq3_targets.csv", tg)
    out = {"icc21_f": {"icc": icc, "lo": lo, "hi": hi, "personas": n,
                       "method": "McGraw & Wong (1996) F-based CI for ICC(2,1)"},
           "oos_r2_persona_boot": {"r2": r2, "lo": r2lo, "hi": r2hi, "draws": DRAWS,
                                   "method": "resample Batch B personas with replacement"},
           "oos_single_persona_error": err}
    (OUT / "review_extras.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("wrote", (OUT / "review_extras.json").relative_to(ROOT))


if __name__ == "__main__":
    main()
