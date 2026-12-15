"""`paths-rule`: should the 12 fixed personas get paths 10-19 (stage A_paths10_19)? Plan §5.4b.

The rule was set on 2026-12-12, before any Batch A result was read (Victor authorised the
stage in advance, conditional on this rule):

    Take the 11 fixed-persona contrasts in Batch A: C1 - C0 and the ten belief contrasts
    (BL1-BL5 vs C0, BC1-BC5 vs C1), Odean counting, arms pooled. A contrast is "inconclusive"
    when its 95% path-bootstrap CI contains 0 and is not inside the equivalence band
    (analysis.equivalence_band, ±0.03). Extend if at least one contrast is inconclusive.

Reads results/final/manipulation_check.csv and beliefs.csv (written by analyze-final), writes
results/final/paths_rule.json. Exit code 0: extend; 10: do not extend; 1: inputs missing.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

from llm_investors.sim.common import RESULTS, dataset_name, load_config, write_json_atomic

from .final import now

RULE = __doc__.split("\n\n")[2].strip()


def contrasts(out, ds: str) -> pd.DataFrame | None:
    mp, bp = out / "manipulation_check.csv", out / "beliefs.csv"
    if not (mp.exists() and bp.exists()):
        return None
    m = pd.read_csv(mp).assign(contrast="C1 - C0")
    b = pd.read_csv(bp)
    b["contrast"] = b["persona"] + " (" + b["belief"] + ") - " + b["background"]
    t = pd.concat([m, b], ignore_index=True)
    t = t[(t["dataset"] == ds) & (t["method"] == "odean") & (t["arm"] == "all")]
    return t[["contrast", "dDE", "dDE_lo", "dDE_hi"]].reset_index(drop=True)


def classify(lo: float, hi: float, band: float) -> str:
    if not (np.isfinite(lo) and np.isfinite(hi)):
        return "inconclusive"
    if lo > 0 or hi < 0:
        return "CI excludes 0"
    if lo > -band and hi < band:
        return "inside the equivalence band"
    return "inconclusive"


def decide(dummy: bool = False) -> int:
    cfg = load_config()
    band = cfg["analysis"]["equivalence_band"]
    out = RESULTS / ("final_dummy" if dummy else "final")
    ds = dataset_name(cfg, "A", "dummy" if dummy else "openai")
    t = contrasts(out, ds)
    if t is None or len(t) != 11:
        print(f"paths-rule: need 11 contrasts for {ds} in {out}; found "
              f"{0 if t is None else len(t)}. Run analyze-final first.")
        return 1
    t["class"] = [classify(lo, hi, band) for lo, hi in zip(t["dDE_lo"], t["dDE_hi"])]
    n_inc = int((t["class"] == "inconclusive").sum())
    extend = n_inc >= 1
    res = {"written": now(), "dataset": ds, "rule": " ".join(RULE.split()),
           "equivalence_band": band, "inconclusive": n_inc, "of": len(t), "extend": extend,
           "stage": "A_paths10_19", "contrasts": t.to_dict("records"),
           "sources": ["manipulation_check.csv", "beliefs.csv"]}
    write_json_atomic(out / "paths_rule.json", res)
    print(t.to_string(index=False))
    print(f"\n{n_inc} of {len(t)} inconclusive -> {'EXTEND' if extend else 'do not extend'} "
          f"(written {out / 'paths_rule.json'})")
    return 0 if extend else 10


def cli():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dummy", action="store_true")
    sys.exit(decide(ap.parse_args().dummy))


if __name__ == "__main__":
    cli()
