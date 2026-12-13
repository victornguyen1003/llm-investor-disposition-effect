"""results/final/summary.md (plan §8.6): every headline number with the file it came from.
Generated from the files written by analyze-final; nothing is typed in."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd


def _r(x, d=3):
    try:
        if x is None or not np.isfinite(float(x)):
            return "n/a"
        return f"{float(x):.{d}f}"
    except (TypeError, ValueError):
        return str(x)


def _ci(lo, hi):
    return f"[{_r(lo)}, {_r(hi)}]"


def write(out, dummy: bool):
    L = ["# Final run: summary of results", ""]
    if dummy:
        L += ["> **TEST DATA, not results.** Produced from the rule-based dummy agents to check "
              "the pipeline.", ""]
    L += [f"Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} by "
          "`analyze-final`. Every number below is read from the file named next to it.", "",
          "## Body-level material", ""]
    tests = json.loads((out / "tests.json").read_text()) if (out / "tests.json").exists() else {}
    ds = tests.get("datasets", {})
    A = ds.get("A")
    cells = _read(out / "cells.csv")
    if cells is not None and A:
        L += ["### RQ1: PGR, PLR and DE by group (Batch A, all arms pooled, Odean counting)",
              "", "Source: `cells.csv`", "", "| group | arm | PGR | PLR | DE [95% CI] | Ratio |",
              "|---|---|---|---|---|---|"]
        c = cells[(cells["dataset"] == A) & (cells["method"] == "odean")]
        for _, r in c.iterrows():
            L.append(f"| {r['group']} | {r['arm']} | {_r(r['PGR'])} | {_r(r['PLR'])} | "
                     f"{_r(r['DE'])} {_ci(r['DE_lo'], r['DE_hi'])} | {_r(r['Ratio'], 2)} |")
        b = tests.get("benchmark_barber_2007_individuals")
        if b:
            L += ["", f"Qualitative reference (Barber et al. 2007, Table 3 Panel B, p. {b['page']}"
                  f"; `tests.json`): individual investors' PGR/PLR ratio {_r(b['ratio'], 2)}. "
                  "Levels from monthly simulated data are not comparable with daily field data."]
        L.append("")
    mc = _read(out / "manipulation_check.csv")
    if mc is not None and A:
        m = mc[(mc["dataset"] == A) & (mc["method"] == "odean")]
        L += ["### Manipulation check: DE(C1) − DE(C0) and DE(N1) − DE(N0), paired over paths",
              "",
              "Source: `manipulation_check.csv`", ""]
        for _, r in m.iterrows():
            L.append(f"- {r['persona']} − {r['background']}, {r['arm']}: {_r(r['dDE'])} "
                     f"{_ci(r['dDE_lo'], r['dDE_hi'])}")
        L.append("")
    fe = _read(out / "factor_effects.csv")
    if fe is not None and A:
        f = fe[(fe["dataset"] == A) & (fe["method"] == "odean") & (fe["arm"] == "all")]
        if f.empty:
            f = fe[(fe["dataset"] == A) & (fe["method"] == "odean") & (fe["arm"] == "none")]
        L += ["### RQ1: factor effects (Batch A, arms pooled, Odean)", "",
              "Source: `factor_effects.csv` (raw ΔDE with path-bootstrap CI; controlled = d_k "
              "from the S1 regression, Holm-adjusted p)", "",
              "| factor | raw ΔDE [95% CI] | ΔPGR | ΔPLR | controlled | Holm p | class |",
              "|---|---|---|---|---|---|---|"]
        for _, r in f.iterrows():
            L.append(f"| {r['factor']} | {_r(r['dDE_raw'])} {_ci(r['dDE_lo'], r['dDE_hi'])} | "
                     f"{_r(r['dPGR_raw'])} | {_r(r['dPLR_raw'])} | "
                     f"{_r(r.get('dDE_controlled'))} | {_r(r.get('p_holm'))} | "
                     f"{r.get('classification', '')} |")
        L.append("")
    bl = _read(out / "beliefs.csv")
    if bl is not None and A:
        b = bl[(bl["dataset"] == A) & (bl["method"] == "odean")]
        L += ["### RQ1: belief groups vs their background (BL vs C0, BC vs C1, NL vs N0, NC vs N1)", "",
              "Source: `beliefs.csv`", "",
              "| belief | background | arm | ΔDE [95% CI] | ΔPGR | ΔPLR | Holm p |",
              "|---|---|---|---|---|---|---|"]
        for _, r in b.iterrows():
            L.append(f"| {r['belief']} | {r['background']} | {r['arm']} | {_r(r['dDE'])} "
                     f"{_ci(r['dDE_lo'], r['dDE_hi'])} | {_r(r['dPGR'])} | {_r(r['dPLR'])} | "
                     f"{_r(r['boot_p_holm'])} |")
        L.append("")
    oos = (tests.get("rq3_out_of_sample") or {}).get("odean")
    if oos:
        L += ["### RQ3: out-of-sample prediction (Batch A model → Batch B)", "",
              f"Source: `tests.json` → rq3_out_of_sample. Slope {_r(oos['slope'], 2)} "
              f"{_ci(*oos['slope_ci'])}, R² {_r(oos['r2'], 2)} {_ci(*oos['r2_ci'])}, "
              f"{oos['personas_B']} Batch B personas.", ""]
    icc_p = out / "replicate_icc.json"
    if icc_p.exists():
        icc = json.loads(icc_p.read_text())["odean"]
        L += ["### RQ2: replicate", "", f"Source: `replicate_icc.json`. ICC(2,1) "
              f"{_r(icc['icc21'], 2)} {_ci(*icc['icc21_ci'])} (threshold 0.75: "
              f"{'pass' if icc['pass'] else 'fail'}); Pearson r {_r(icc['pearson_r'], 2)}.", ""]
    ab = (tests.get("rq2_a_vs_b") or {}).get("odean")
    if ab:
        L += ["### RQ2: Batch A vs Batch B (none arm)", "",
              f"Source: `tests.json` → rq2_a_vs_b. Sign agreement {ab['sign_agreement']['agree']}"
              f" of {ab['sign_agreement']['of']}; Pearson {_r(ab['pearson'], 2)}; Lin's CCC "
              f"{_r(ab['lin_ccc'], 2)}; significant in both: "
              f"{', '.join(ab['significant_in_both']) or 'none'}.", ""]
    rs = _read(out / "robustness_summary.csv")
    if rs is not None and A:
        r = rs[rs["dataset"] == A]
        L += ["### Regression robustness (summary count)", "",
              "Source: `robustness_summary.csv`. Specifications (of 13 for factors, 11 for "
              "beliefs) in which the effect has the S1 sign and is Holm-significant at 5%:", ""]
        for _, x in r.iterrows():
            L.append(f"- {x['model']} {x['term']}: {int(x['specs_same_sign_and_holm_sig'])} of "
                     f"{int(x['specs_total'])} (estimates {_r(x['est_min'])} to "
                     f"{_r(x['est_max'])})")
        L.append("")
    L += ["## Appendix material (full tables)", "",
          "- `robustness_specs.csv`: every coefficient in every specification",
          "- `regression_factor.csv`, `regression_belief.csv`: S1 pooled and per arm, Odean and "
          "Barber rows",
          "- `wording_test.csv`, `share_positive.csv`, `missing_de.csv`, `memory_arms.csv`, "
          "`factor_by_arm.csv`, `dose_response.csv`, `range.csv`, `regimes_cells.csv`, "
          "`regimes_vs_base.csv`, `stability_scorecard.csv`, `controllability.csv`, "
          "`keyword_counts.csv`", "- `figures/`", ""]
    (out / "summary.md").write_text("\n".join(L))


def _read(p):
    return pd.read_csv(p) if p.exists() else None
