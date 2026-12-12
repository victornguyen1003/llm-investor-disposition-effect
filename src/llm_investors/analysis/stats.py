"""Statistical helpers for the final analysis (plan §8): PGR/PLR from counts, the path-cluster
bootstrap, cluster-robust OLS, the wild cluster bootstrap (Webb weights, restricted), ICC(2,1),
Lin's CCC."""
from __future__ import annotations

import numpy as np
from scipy import linalg, stats

KEYS = ("RG", "RL", "PG", "PL")


# --------------------------------------------------------------------------- PGR / PLR
def ratios(c) -> dict[str, np.ndarray]:
    """c[..., 4] = RG, RL, PG, PL -> PGR, PLR, DE, Ratio (nan where undefined, never 0)."""
    c = np.asarray(c, float)
    rg, rl, pg, pl = c[..., 0], c[..., 1], c[..., 2], c[..., 3]
    with np.errstate(divide="ignore", invalid="ignore"):
        pgr = np.where(rg + pg > 0, rg / (rg + pg), np.nan)
        plr = np.where(rl + pl > 0, rl / (rl + pl), np.nan)
        ratio = np.where(plr > 0, pgr / plr, np.nan)
    return {"PGR": pgr, "PLR": plr, "DE": pgr - plr, "Ratio": ratio}


# --------------------------------------------------------------------------- path bootstrap
class PathBoot:
    """Resample paths with replacement (B draws, fixed seed). Counts are summed over paths with
    the draw's multiplicities, so comparisons on the same paths stay paired."""

    def __init__(self, paths, draws: int = 2000, seed: int = 0):
        self.paths = sorted(paths)
        P = len(self.paths)
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, P, size=(draws, P))
        self.W = np.zeros((draws, P))
        np.add.at(self.W, (np.repeat(np.arange(draws), P), idx.ravel()), 1)
        self.pos = {p: i for i, p in enumerate(self.paths)}

    def stat(self, counts_by_path: np.ndarray):
        """counts_by_path (P, 4) -> point (4,), boot (B, 4)."""
        return counts_by_path.sum(0), self.W @ counts_by_path


def ci(boot, level: float = 0.95) -> tuple[float, float]:
    b = np.asarray(boot, float)
    b = b[np.isfinite(b)]
    if len(b) < 10:
        return (np.nan, np.nan)
    a = (1 - level) / 2
    return float(np.quantile(b, a)), float(np.quantile(b, 1 - a))


def boot_p(boot) -> float:
    """Two-sided percentile bootstrap p-value for H0: value = 0."""
    b = np.asarray(boot, float)
    b = b[np.isfinite(b)]
    if len(b) < 10:
        return np.nan
    return float(min(1.0, 2 * min((b <= 0).mean(), (b >= 0).mean())))


def holm(p) -> np.ndarray:
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    q = p[ok]
    order = np.argsort(q)
    m = len(q)
    adj = np.empty(m)
    run = 0.0
    for r, i in enumerate(order):
        run = max(run, (m - r) * q[i])
        adj[i] = min(1.0, run)
    out[ok] = adj
    return out


# --------------------------------------------------------------------------- OLS + clusters
def ols_fit(y, X):
    y, X = np.asarray(y, float), np.asarray(X, float)
    XtXi = np.linalg.pinv(X.T @ X)
    b = XtXi @ (X.T @ y)
    return b, y - X @ b, XtXi


def cluster_vcov(X, u, XtXi, clusters: list) -> tuple[np.ndarray, int]:
    """One-way or two-way (Cameron-Gelbach-Miller) cluster-robust covariance with the CR1
    small-sample factor per term; negative eigenvalues set to 0. Returns (V, min clusters)."""
    X = np.asarray(X, float)
    n, k = X.shape
    terms = [(np.asarray(c), 1) for c in clusters]
    if len(clusters) == 2:
        a, b = (np.asarray(c).astype(str) for c in clusters)
        terms.append((np.char.add(np.char.add(a, "|"), b), -1))
    V = np.zeros((k, k))
    gs = []
    for g, sign in terms:
        _, inv = np.unique(g, return_inverse=True)
        G = inv.max() + 1
        S = np.zeros((G, k))
        np.add.at(S, inv, X * u[:, None])
        if sign > 0:
            gs.append(G)
        V += sign * (G / max(1, G - 1)) * ((n - 1) / max(1, n - k)) * (XtXi @ (S.T @ S) @ XtXi)
    w, Q = np.linalg.eigh((V + V.T) / 2)
    if (w < 0).any():
        V = Q @ np.diag(np.clip(w, 0, None)) @ Q.T
    return V, min(gs)


def t_p(est, se, dof) -> float:
    if not np.isfinite(se) or se <= 0:
        return np.nan
    return float(2 * stats.t.sf(abs(est / se), max(1, dof)))


WEBB = np.array([-np.sqrt(1.5), -1.0, -np.sqrt(0.5), np.sqrt(0.5), 1.0, np.sqrt(1.5)])


def wild_cluster_p(y, X, cluster, c, draws: int = 9999, seed: int = 0) -> float:
    """Restricted wild cluster bootstrap (WCR) p-value for H0: c'beta = 0, Webb six-point
    weights, CR1 t statistics.

    Uses the linear structure of OLS: with y* = Xr br + ur * w_g, each draw's coefficient and
    cluster scores are linear in the weights, so no refit per draw is needed."""
    y, X, c = np.asarray(y, float), np.asarray(X, float), np.asarray(c, float)
    n, k = X.shape
    _, g = np.unique(np.asarray(cluster), return_inverse=True)
    G = g.max() + 1
    if G < 2:
        return np.nan
    adj = G / (G - 1) * (n - 1) / max(1, n - k)
    XtXi = np.linalg.pinv(X.T @ X)
    b = XtXi @ (X.T @ y)
    u = y - X @ b
    a = XtXi @ c
    Xa = X @ a
    s_obs = np.bincount(g, weights=Xa * u, minlength=G)
    se = np.sqrt(adj * (s_obs ** 2).sum())
    if not se > 0:
        return np.nan
    t_obs = (c @ b) / se
    N = linalg.null_space(c[None, :])                 # restricted fit: c'beta = 0
    Xr = X @ N
    br = np.linalg.lstsq(Xr, y, rcond=None)[0]
    yhat = Xr @ br
    ur = y - yhat
    brf = XtXi @ (X.T @ yhat)
    D = np.zeros((G, k))
    np.add.at(D, g, X * ur[:, None])
    D = D @ XtXi.T                                    # D[g] = XtXi X_g' ur_g
    s1 = np.bincount(g, weights=Xa * yhat, minlength=G)
    s2 = np.bincount(g, weights=Xa * ur, minlength=G)
    M = np.zeros((G, k))                              # M[g] = a' X_g' X_g
    np.add.at(M, g, Xa[:, None] * X)
    const = s1 - M @ brf
    Q = M @ D.T
    rng = np.random.default_rng(seed)
    W = WEBB[rng.integers(0, 6, size=(draws, G))]
    val = const[None, :] + W * s2[None, :] - W @ Q.T
    se_b = np.sqrt(adj * (val ** 2).sum(1))
    num = W @ (D @ c) + c @ brf
    with np.errstate(divide="ignore", invalid="ignore"):
        tb = num / se_b
    tb = tb[np.isfinite(tb)]
    return float((np.abs(tb) >= abs(t_obs)).mean()) if len(tb) else np.nan


def mde(se: float, alpha: float, dof: int, power: float = 0.8) -> float:
    return float((stats.t.ppf(1 - alpha / 2, max(1, dof)) + stats.t.ppf(power, max(1, dof)))
                 * se)


# --------------------------------------------------------------------------- agreement
def icc21(x, y) -> float:
    """ICC(2,1): two-way random effects, absolute agreement, single rater (Shrout & Fleiss)."""
    m = np.column_stack([x, y]).astype(float)
    m = m[np.isfinite(m).all(1)]
    n, k = m.shape
    if n < 3:
        return np.nan
    gm = m.mean()
    msr = k * ((m.mean(1) - gm) ** 2).sum() / (n - 1)
    msc = n * ((m.mean(0) - gm) ** 2).sum() / (k - 1)
    sse = ((m - m.mean(1, keepdims=True) - m.mean(0, keepdims=True) + gm) ** 2).sum()
    mse = sse / ((n - 1) * (k - 1))
    den = msr + (k - 1) * mse + k * (msc - mse) / n
    return float((msr - mse) / den) if den > 0 else np.nan


def lin_ccc(x, y) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 3:
        return np.nan
    sxy = np.mean((x - x.mean()) * (y - y.mean()))
    return float(2 * sxy / (x.var() + y.var() + (x.mean() - y.mean()) ** 2))


def pearson(x, y) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3 or np.std(x[ok]) == 0 or np.std(y[ok]) == 0:
        return np.nan
    return float(np.corrcoef(x[ok], y[ok])[0, 1])


def spearman(x, y) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 3:
        return np.nan
    return float(stats.spearmanr(x[ok], y[ok]).statistic)
