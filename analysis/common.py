"""Shared helpers: load the data, build the design matrix, clustered OLS, linear-combination tests.

Reads only results/study1_v3_gpt-6-luna/ and makes no API calls ($0).
Reuses the repository's estimator (src/llm_investors/analysis/ols.py) so the numbers match the
main analysis exactly.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from llm_investors.agents.personas import ATTRIBUTE_KEYS  # noqa: E402
from llm_investors.analysis.ols import Fit, holm, ols  # noqa: E402
from llm_investors.analysis.study1 import design_matrix, load, regression_sample  # noqa: E402

DATASET = "study1_v3_gpt-6-luna"
OUT = Path(__file__).resolve().parent / "output"
OUT.mkdir(parents=True, exist_ok=True)
ATTRS = [f"attr_{k}" for k in ATTRIBUTE_KEYS]
DK = [f"gain:{a}" for a in ATTRS]           # d_k: effect of attribute k on DE
FM = ["gain:mem_log", "gain:mem_reflect"]   # f_m: effect of memory arm m on DE

LABEL = {
    "loss_sensitivity": "Loss sensitivity", "mental_accounting": "Mental accounting",
    "regret_aversion": "Regret aversion", "realization_utility": "Realization utility",
    "financial_literacy": "Financial literacy", "experience": "Experience (20 yrs)",
    "professional": "Professional manager", "age": "Age (59)", "gender": "Gender (female)",
    "market_knowledge": "Market knowledge (prices random)",
    "trading_activity": "Trading activity (active)",
}
CAT = {
    "loss_sensitivity": "Preferences", "mental_accounting": "Preferences",
    "regret_aversion": "Preferences", "realization_utility": "Preferences",
    "financial_literacy": "Knowledge & expertise", "experience": "Knowledge & expertise",
    "professional": "Knowledge & expertise", "market_knowledge": "Knowledge & expertise",
    "age": "Demographics & habits", "gender": "Demographics & habits",
    "trading_activity": "Demographics & habits",
}
CATS = ["Preferences", "Knowledge & expertise", "Demographics & habits"]


def label(term: str) -> str:
    """Readable name of a regression term."""
    k = term.replace("gain:", "").replace("attr_", "")
    return {"gain": "b (baseline DE)", "mem_log": "Memory: trade log",
            "mem_reflect": "Memory: reflection"}.get(k, LABEL.get(k, k))


def load_data():
    """(runs, decisions, regression sample) for completed runs."""
    runs, dec, _, _ = load(DATASET)
    return runs, dec, regression_sample(dec)


def fit(d: pd.DataFrame, cluster_cols: list[str], drop: tuple[str, ...] = (),
        X: np.ndarray | None = None, names: list[str] | None = None) -> Fit:
    """LPM with one-way (one column) or two-way (two columns) clustered standard errors.
    `drop` removes named regressors; X / names override the default design matrix."""
    if X is None:
        X, names = design_matrix(d)
    keep = [i for i, n in enumerate(names) if n not in drop]
    X, names = X[:, keep], [names[i] for i in keep]
    return ols(d["sold"].to_numpy(float), X, names, [d[c].to_numpy() for c in cluster_cols])


def lincom(f: Fit, weights: dict[str, float]) -> dict:
    """Estimate, SE, t-test p-value (df = G_min - 1) and 95% CI of L'beta."""
    L = np.zeros(len(f.names))
    for n, w in weights.items():
        L[f.names.index(n)] += w
    est = float(L @ f.beta)
    se = float(np.sqrt(max(0.0, L @ f.vcov @ L)))
    p = float(2 * stats.t.sf(abs(est / se), f.dof)) if se > 0 else np.nan
    q = stats.t.ppf(0.975, f.dof)
    return {"coef": est, "se": se, "p": p, "ci_lo": est - q * se, "ci_hi": est + q * se}


def stars(p: float) -> str:
    if not np.isfinite(p):
        return ""
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""


__all__ = ["ROOT", "OUT", "ATTRS", "DK", "FM", "LABEL", "CAT", "CATS", "label", "load_data",
           "fit", "lincom", "stars", "holm", "design_matrix", "ATTRIBUTE_KEYS", "DATASET"]
