"""End-to-end dummy run (temp dirs) and statistics helpers. No API calls."""
import numpy as np
import pytest

from llm_investors.analysis import stats as S
from llm_investors.sim import run_final as RF
from llm_investors.paths import ROOT
from llm_investors.sim.common import load_config

# results/calibration/ is derived from licensed data and not in git; `calibrate` builds it.
_CAL = ROOT / "results" / "calibration"
needs_calibration = pytest.mark.skipif(
    not ((_CAL / "prices.json").exists() and (_CAL / "attributes.json").exists()),
    reason="results/calibration/ not found (run `calibrate` with the licensed data)")


@needs_calibration
def test_dummy_stage_runs_and_logs(tmp_path):
    cfg = load_config()
    cfg["stages"]["pilot"]["paths"] = [0, 0]
    personas = RF.stage_personas(cfg, "pilot", "dummy")[:3]
    llm = RF.make_llm(cfg, "pilot", "dummy")
    ctx = RF.Ctx(cfg, "pilot", "t_dummy", llm, tmp_path, "dummy", False)
    res = RF.run_grid(ctx, RF.build_grid(personas, ["none", "reflect"], [0]), 4, progress=False)
    assert {r["status"] for r in res} == {"complete"}
    assert len(list((tmp_path / "t_dummy").glob("run_*.jsonl"))) == 6
    assert len(list((tmp_path / "t_dummy" / "status").glob("*.json"))) == 6


def test_grid_is_path_major():
    g = RF.build_grid([{"id": "x"}, {"id": "y"}], ["none", "log"], [0, 1])
    assert [k for _, _, k in g] == [0] * 4 + [1] * 4


@needs_calibration
def test_projection_counts_calls():
    cfg = load_config()
    cfg["stages"]["pilot"]["personas"] = ["C0"]
    p = RF.project(cfg, "pilot")
    assert p["runs"] == 9 and p["calls_per_run"] >= 15 and p["typical_usd"] > 0


def test_wild_bootstrap_null_and_effect():
    rng = np.random.default_rng(0)
    G, n = 10, 2000
    g = np.repeat(np.arange(G), n // G)
    x = rng.integers(0, 2, n).astype(float)
    X = np.column_stack([np.ones(n), x])
    y0 = rng.normal(size=n) + rng.normal(size=G)[g]
    p_null = S.wild_cluster_p(y0, X, g, np.array([0, 1.0]), 999, 1)
    p_eff = S.wild_cluster_p(y0 + 0.5 * x, X, g, np.array([0, 1.0]), 999, 1)
    assert p_null > 0.05 and p_eff < 0.01


def test_icc_and_ccc():
    x = np.arange(10.0)
    assert S.icc21(x, x) == pytest.approx(1.0)
    assert S.lin_ccc(x, x) == pytest.approx(1.0)
    assert S.lin_ccc(x, x + 5) < 0.5


def test_holm():
    assert S.holm([0.01, 0.04, 0.03]).tolist() == pytest.approx([0.03, 0.06, 0.06])


def test_paths_rule_classify_and_ext_name():
    from llm_investors.analysis.paths_rule import classify
    from llm_investors.sim.common import dataset_name, load_config
    assert classify(0.01, 0.2, 0.03) == "CI excludes 0"
    assert classify(-0.02, 0.025, 0.03) == "inside the equivalence band"
    assert classify(-0.05, 0.1, 0.03) == "inconclusive"
    assert classify(float("nan"), 0.1, 0.03) == "inconclusive"
    cfg = load_config()
    assert dataset_name(cfg, "A_paths10_19") == "final_gpt-6-luna_A_paths10_19"
    assert dataset_name(cfg, "A") == "final_gpt-6-luna_A"
