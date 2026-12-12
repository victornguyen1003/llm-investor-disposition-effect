"""Price calibration (plan §5.2, §5.6): base σ pool, Student-t df, descriptive checks, and the
data-derived regimes with their measurability check.

All parameters are estimated on monthly log returns (the sum of daily log returns in the
calendar month). Daily data is used only to build them, for the trading-day filters and for the
closing-price figure.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from llm_investors.envs.market import simulate_log_returns

MIN_MARKET_DAYS = 10      # calendar months with fewer trading days in the file are dropped.
                          # Plan §5.6 says 15; lowered to 10 (decision 2026-12-12) because 15
                          # dropped 13 Lunar-New-Year Februaries and broke the regime windows.
MIN_DAYS = 10             # stock-months with fewer daily returns are dropped
MIN_MONTHS_POOL = 24      # base σ pool: stocks with at least this many months
WINDOW = 15               # regime windows: the length of the experiment
MIN_MONTHS_WINDOW = 12    # V: stocks with at least this many months in the window
MIN_MONTHS_REGIME = 12    # regime σ pools: stocks with at least this many months in the class
DF_BOUNDS = (4.5, 30.0)
DF_GRID = [4.5, 5, 5.5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30]
PERIODS = 15


# --------------------------------------------------------------------------- monthly data
def market_days(d: pd.DataFrame) -> pd.Series:
    md = d.groupby(d["date"].dt.to_period("M"))["date"].nunique()
    full = pd.period_range(md.index.min(), md.index.max(), freq="M")
    return md.reindex(full, fill_value=0)


def monthly(d: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Stock-months that pass the filters: ret (summed daily log return), days, close."""
    md = market_days(d)
    ok_months = set(md[md >= MIN_MARKET_DAYS].index)
    excluded = [str(k) for k, v in md.items() if v < MIN_MARKET_DAYS]
    x = d.dropna(subset=["ret_ln"]).copy()
    x["month"] = x["date"].dt.to_period("M")
    x = x[x["month"].isin(ok_months)]
    g = x.groupby(["stock", "month"], observed=True)
    m = pd.DataFrame({"ret": g["ret_ln"].sum(), "days": g["ret_ln"].size(),
                      "close": g["close"].last()}).reset_index()
    m["stock"] = m["stock"].astype(str)
    return m[m["days"] >= MIN_DAYS].reset_index(drop=True), excluded


def sigma_by_stock(m: pd.DataFrame, min_months: int) -> pd.DataFrame:
    s = m.groupby("stock")["ret"].agg(["std", "mean", "size"])
    return s[s["size"] >= min_months].rename(columns={"std": "sigma", "size": "n_months"})


# --------------------------------------------------------------------------- Student-t df
def standardized(m: pd.DataFrame, keep) -> np.ndarray:
    x = m[m["stock"].isin(keep)]
    z = x.groupby("stock")["ret"].transform(lambda r: (r - r.mean()) / r.std(ddof=1))
    return z.dropna().to_numpy()


def kurtosis_curve(n_months: np.ndarray, rng, reps: int = 20) -> dict[float, float]:
    """Mean pooled excess kurtosis of per-stock standardized t(df) draws, with each stock's own
    number of months (the statistic does not depend on σ)."""
    n_months = np.asarray(n_months, int)
    total = int(n_months.sum())
    idx = np.repeat(np.arange(len(n_months)), n_months)
    out = {}
    for df in DF_GRID:
        ks = []
        for _ in range(reps):
            e = rng.standard_t(df, size=total)
            s = pd.Series(e).groupby(idx)
            z = (e - s.transform("mean").to_numpy()) / s.transform("std").to_numpy()
            ks.append(stats.kurtosis(z, fisher=True))
        out[df] = float(np.mean(ks))
    return out


def fit_df(z: np.ndarray, n_months: np.ndarray, rng) -> dict:
    """df by simulated moments: the df whose simulated pooled standardized kurtosis (same months
    per stock) equals the empirical one, interpolated linearly in 1/df, bounded to
    [4.5, 30]. A fit on a bound is flagged."""
    target = float(stats.kurtosis(z, fisher=True))
    curve = kurtosis_curve(n_months, rng)
    dfs = np.array(DF_GRID, float)
    ks = np.array([curve[d] for d in DF_GRID])
    on_bound = None
    if target >= ks[0]:
        df, on_bound = DF_BOUNDS[0], "lower"
    elif target <= ks[-1]:
        df, on_bound = DF_BOUNDS[1], "upper"
    else:
        j = int(np.argmax(ks <= target))
        x0, x1 = 1 / dfs[j - 1], 1 / dfs[j]
        w = (target - ks[j - 1]) / (ks[j] - ks[j - 1])
        df = 1 / (x0 + w * (x1 - x0))
    return {"df": float(df), "on_bound": on_bound, "bounds": list(DF_BOUNDS),
            "method": "simulated moments on the pooled kurtosis of per-stock standardized "
                      "monthly returns", "target_excess_kurtosis": target,
            "curve": {str(k): v for k, v in curve.items()}}


# --------------------------------------------------------------------------- descriptives
def lag1(r: np.ndarray) -> float:
    r = np.asarray(r, float)
    r = r[np.isfinite(r)]
    if len(r) < 3:
        return np.nan
    return float(np.corrcoef(r[:-1], r[1:])[0, 1])


def random_walk_check(m: pd.DataFrame, keep, market: pd.Series) -> dict:
    per = []
    for s, g in m[m["stock"].isin(keep)].groupby("stock"):
        g = g.sort_values("month")
        # only consecutive months count as lag pairs
        r = g.set_index("month")["ret"]
        full = r.reindex(pd.period_range(r.index.min(), r.index.max(), freq="M"))
        a, b = full.to_numpy()[:-1], full.to_numpy()[1:]
        ok = np.isfinite(a) & np.isfinite(b)
        if ok.sum() >= 12:
            per.append(float(np.corrcoef(a[ok], b[ok])[0, 1]))
    per = np.array(per)
    n = len(market)
    return {"lag1_autocorrelation_monthly": {
        "per_stock_median": float(np.median(per)), "per_stock_mean": float(per.mean()),
        "per_stock_iqr": [float(np.percentile(per, 25)), float(np.percentile(per, 75))],
        "n_stocks": int(len(per)), "market_series": lag1(market.to_numpy()),
        "market_series_approx_se": float(1 / np.sqrt(n))},
        "note": "Lag-1 autocorrelation of monthly log returns; under a random walk it is near "
                "0 (approximate SE 1/sqrt(n) for the market series)."}


# --------------------------------------------------------------------------- regimes
def windows(market: pd.Series, m: pd.DataFrame) -> pd.DataFrame:
    """All rolling 15-month windows (step 1) over consecutive months of the market series:
    R = cumulative market log return; V = median over stocks (>= 12 months in the window) of
    each stock's SD of monthly returns within the window."""
    months = list(market.index)
    piv = m.pivot(index="month", columns="stock", values="ret").reindex(months)
    rows = []
    for i in range(len(months) - WINDOW + 1):
        w = months[i:i + WINDOW]
        if (w[-1] - w[0]).n != WINDOW - 1:          # a gap (excluded month) inside
            continue
        block = piv.loc[w]
        cnt = block.notna().sum()
        sd = block.loc[:, cnt >= MIN_MONTHS_WINDOW].std(ddof=1)
        rows.append({"start": w[0], "end": w[-1], "i": i, "R": float(market.loc[w].sum()),
                     "V": float(sd.median()), "n_stocks_V": int(len(sd))})
    return pd.DataFrame(rows)


def classify(w: pd.DataFrame) -> pd.DataFrame:
    w = w.copy()
    r25, r75 = w["R"].quantile(0.25), w["R"].quantile(0.75)
    v50, v75 = w["V"].quantile(0.5), w["V"].quantile(0.75)
    w["bull"] = w["R"] >= r75
    w["bear"] = w["R"] <= r25
    w["sideways"] = (w["R"] > r25) & (w["R"] < r75) & (w["V"] <= v50)
    w["high_vol"] = w["V"] >= v75
    w.attrs["thresholds"] = {"R_p25": float(r25), "R_p75": float(r75), "V_p50": float(v50),
                             "V_p75": float(v75)}
    return w


def episodes(sub: pd.DataFrame) -> list[dict]:
    """Runs of overlapping windows (start indices less than 15 months apart)."""
    out, cur = [], None
    for _, r in sub.sort_values("i").iterrows():
        if cur is not None and r["i"] - cur["last_i"] < WINDOW:
            cur.update(last_i=r["i"], end=r["end"], n=cur["n"] + 1)
        else:
            if cur is not None:
                out.append(cur)
            cur = {"first_i": r["i"], "last_i": r["i"], "start": r["start"], "end": r["end"],
                   "n": 1}
    if cur is not None:
        out.append(cur)
    return [{"from": str(e["start"]), "to": str(e["end"]), "windows": int(e["n"])} for e in out]


def class_months(sub: pd.DataFrame) -> set:
    out = set()
    for _, r in sub.iterrows():
        out.update(pd.period_range(r["start"], r["end"], freq="M"))
    return out


def pool_summary(pool: np.ndarray) -> dict:
    q = lambda p: float(np.percentile(pool, p))  # noqa: E731
    return {"n": int(len(pool)), "median": q(50), "p25": q(25), "p75": q(75),
            "mean": float(np.mean(pool)), "min": float(np.min(pool)), "max": float(np.max(pool))}


def gain_share(mu: float, pool, df: float, rng, n_paths: int = 1000) -> float:
    """Share of buy-and-hold position-months at a gain: 5 stocks bought at 100 in month 0,
    observed in months 1..15, with the regime's drift and σ pool."""
    gains = total = 0
    for _ in range(n_paths):
        r, _ = simulate_log_returns(rng, pool, df, 5, PERIODS, mu)
        p = np.round(100 * np.exp(np.cumsum(r, axis=0)), 2)
        gains += int((p > 100).sum())
        total += int((p != 100).sum())
    return gains / total


def calibrate_regimes(m: pd.DataFrame, market: pd.Series, base_pool: np.ndarray, df: float,
                      rng) -> tuple[dict, pd.DataFrame]:
    w = classify(windows(market, m))
    th = w.attrs["thresholds"]
    out = {"rule": {
        "market_series": "equal-weighted mean of all stocks' monthly log returns (stock-months "
                         "passing the filters)",
        "windows": f"all rolling {WINDOW}-month windows, step 1 month; R = cumulative market "
                   f"log return; V = median over stocks (>= {MIN_MONTHS_WINDOW} months in the "
                   "window) of each stock's SD of monthly returns in the window",
        "bull": "R in the top quartile of windows", "bear": "R in the bottom quartile",
        "sideways": "R in the middle half and V in the bottom half",
        "high_vol": "V in the top quartile (any R)",
        "mu": "median of R/15 over the class's windows (bull, bear); 0 otherwise",
        "sigma_pool": f"full-sample pool (bull, bear); each stock's monthly SD over the union "
                      f"of months in the class's windows, stocks with >= {MIN_MONTHS_REGIME} "
                      "such months (sideways, high_vol)"},
        "thresholds": th, "n_windows": int(len(w)), "classes": {}}
    for cls in ("bull", "bear", "sideways", "high_vol"):
        sub = w[w[cls]]
        eps = episodes(sub)
        if cls in ("bull", "bear"):
            mu = float((sub["R"] / WINDOW).median())
            pool = base_pool
            months = None
        else:
            mu = 0.0
            months = class_months(sub)
            pool = np.sort(sigma_by_stock(m[m["month"].isin(months)],
                                          MIN_MONTHS_REGIME)["sigma"].to_numpy())
        share = gain_share(mu, pool, df, rng)
        c = {"mu": mu, "sigma_pool": [round(float(s), 6) for s in pool] if cls in
             ("sideways", "high_vol") else "base",
             "sigma_pool_summary": pool_summary(pool), "n_windows": int(len(sub)),
             "n_episodes": len(eps), "episodes": eps,
             "months_in_class": len(months) if months is not None else None,
             "R_over_15_range": [float((sub["R"] / WINDOW).min()),
                                 float((sub["R"] / WINDOW).max())],
             "measurability_gain_share": share}
        if cls == "bull":
            c["flag"] = share > 0.85
            alt = th["R_p75"] / WINDOW
        elif cls == "bear":
            c["flag"] = share < 0.15
            alt = th["R_p25"] / WINDOW
        else:
            c["flag"] = not (0.15 <= share <= 0.85)
            alt = None
        if alt is not None:
            c["quartile_boundary_alternative"] = {
                "mu": float(alt), "measurability_gain_share": gain_share(alt, pool, df, rng)}
        out["classes"][cls] = c
    out["classes"]["base"] = {"mu": 0.0, "sigma_pool": "base",
                              "sigma_pool_summary": pool_summary(base_pool),
                              "measurability_gain_share": gain_share(0.0, base_pool, df, rng)}
    out["measurability_rule"] = ("1,000 simulated buy-and-hold paths per regime (5 stocks, 15 "
                                 "months, cost 100); share of position-months at a gain. Flag "
                                 "below 15% (bear) or above 85% (bull).")
    # the sideways / high-vol pools must be stored in full for the generator
    for cls in ("sideways", "high_vol"):
        if out["classes"][cls]["sigma_pool"] == []:
            raise ValueError(f"empty σ pool for {cls}")
    return out, w


# --------------------------------------------------------------------------- main
def calibrate_prices(d: pd.DataFrame, taiex: pd.DataFrame, counts: dict, seed: int):
    """Return (prices.json content, extra objects for the figures)."""
    m, excluded = monthly(d)
    sig = sigma_by_stock(m, MIN_MONTHS_POOL)
    keep = set(sig.index)
    rng = np.random.default_rng(seed)
    z = standardized(m, keep)
    tfit = fit_df(z, sig["n_months"].to_numpy(), rng)
    pool = np.sort(sig["sigma"].to_numpy())
    market = m.groupby("month")["ret"].mean().sort_index()

    last_day = d["date"].max()
    final_month_start = last_day.to_period("M").start_time
    last_trade = d.groupby("stock")["date"].max()
    delisted = set(last_trade[last_trade < final_month_start].index)
    used = sorted(keep)
    regimes, w = calibrate_regimes(m, market, pool, tfit["df"], rng)

    # TAIEX cross-check (price index; dates only)
    tx = taiex.dropna(subset=["ret_ln"]).copy()
    tx["month"] = tx["date"].dt.to_period("M")
    tx_m = tx.groupby("month")["ret_ln"].sum().reindex(market.index)
    ok = tx_m.notna()
    tx_R = []
    for _, r in w.iterrows():
        rr = tx_m.loc[pd.period_range(r["start"], r["end"], freq="M")]
        tx_R.append(float(rr.sum()) if rr.notna().all() else np.nan)
    w["R_taiex"] = tx_R
    v = w.dropna(subset=["R_taiex"])
    agree = {}
    if len(v):
        t25, t75 = v["R_taiex"].quantile(0.25), v["R_taiex"].quantile(0.75)
        agree = {"bull": float(((v["R_taiex"] >= t75) == v["bull"]).mean()),
                 "bear": float(((v["R_taiex"] <= t25) == v["bear"]).mean())}
    regimes["taiex_cross_check"] = {
        "monthly_correlation_with_ew_series": float(np.corrcoef(market[ok], tx_m[ok])[0, 1])
        if ok.sum() > 2 else None,
        "window_R_correlation": float(np.corrcoef(v["R"], v["R_taiex"])[0, 1]) if len(v) > 2
        else None,
        "classification_agreement_share": agree,
        "note": "TAIEX is a price index (no dividends): used only to cross-check regime dates."}

    q = lambda a, p: float(np.percentile(a, p))  # noqa: E731
    prices = {
        "sigma_monthly": [round(float(s), 6) for s in pool],
        "sigma_summary": pool_summary(pool),
        "student_t": {**tfit, "n_standardized_returns": int(len(z))},
        "sample": {
            "first_date": str(d["date"].min().date()), "last_date": str(last_day.date()),
            "final_month": str(last_day.to_period("M")),
            "months_used": int(m["month"].nunique()),
            "months_excluded_fewer_than_15_trading_days": excluded,
            "stock_months_used": int(len(m)),
            "stocks_with_monthly_data": int(m["stock"].nunique()),
            "stocks_used_in_sigma_pool": len(used),
            "stocks_used_listed": len([s for s in used if s not in delisted]),
            "stocks_used_delisted": len([s for s in used if s in delisted]),
            "delisted_rule": "last trading day in the file before the first day of the final "
                             "month",
            "universe_counts": counts,
            "filters": f"TSE Industry present (drops ETFs, indices, funds, REITs) and not W91 "
                       f"TDR; no filter on Market; calendar months with >= {MIN_MARKET_DAYS} "
                       f"trading days; stock-months with >= {MIN_DAYS} daily returns; σ pool: "
                       f"stocks with >= {MIN_MONTHS_POOL} months",
            "monthly_return": "sum of daily log returns ln(1 + ROI_D%/100) in the calendar "
                              "month"},
        "sample_mean_monthly_return": {
            "pooled_stock_months": float(m["ret"].mean()),
            "equal_weighted_market_series": float(market.mean()),
            "note": "Reference only: the base drift is 0 by design (plan §5.2)."},
        "random_walk_check": random_walk_check(m, keep, market),
        "regimes": regimes,
        "generator": "ln P(t+1) = ln P(t) + mu_r + sigma_i * eps_t; sigma_i drawn per stock from "
                     "the regime's pool; eps_t Student-t(df) scaled to unit variance; prices "
                     "rounded to 2 decimals",
    }
    # generator check: simulated σ and kurtosis with the same estimator
    n_med = int(sig["n_months"].median())
    sim, _ = simulate_log_returns(rng, pool, tfit["df"], 5000, n_med)
    zs = (sim - sim.mean(0)) / sim.std(0, ddof=1)
    prices["simulated_check"] = {"months_per_series": n_med, "n_series": 5000,
                                 "sigma_median": q(sim.std(0, ddof=1), 50),
                                 "pooled_excess_kurtosis_standardized":
                                     float(stats.kurtosis(zs.ravel(), fisher=True))}
    closes = m[m["stock"].isin(keep)].pivot(index="month", columns="stock", values="close")
    extra = {"z": z, "sim": sim[:, :2000], "pool": pool, "market": market, "windows": w,
             "closes": closes.sort_index(), "regime_pools": {
                 c: np.asarray(regimes["classes"][c]["sigma_pool"], float)
                 for c in ("sideways", "high_vol")}}
    return prices, extra
