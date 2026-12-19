"""`handoff-docs`: the Phase 5 documents (plan §10), generated from the final results.

    handoff-docs        # -> results/final/README.md and docs/prompt-design-guide-draft.md

Every number is read from a file under results/ (or a stage record under logs/ or
published/logs/) and cited next to it; the prose around them is fixed text. The guide is a draft
for the team to edit: rerunning this command overwrites it, so edit a copy, or edit it after the
final run. Statements describe what the numbers show; they make no mechanism claims.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from llm_investors.agents import personas as PZ
from llm_investors.agents import prompts as PR
from llm_investors.paths import ROOT
from llm_investors.sim.common import RESULTS, dataset_name, load_config

ODEAN = "odean"
OUT = RESULTS / "final"
GUIDE = ROOT / "docs" / "prompt-design-guide-draft.md"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read(p):
    try:
        return pd.read_csv(p) if p.exists() and p.stat().st_size else None
    except pd.errors.EmptyDataError:
        return None


def _json(p):
    return json.loads(p.read_text()) if p.exists() else None


def _f(x, d=2, sign=True):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "n/a"
    if not np.isfinite(x):
        return "n/a"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def _ci(lo, hi):
    return f"[{_f(lo)}, {_f(hi)}]"


def stage_record(ds: str) -> dict | None:
    for base in (ROOT / "logs", ROOT / "published" / "logs"):
        p = base / ds / "stage.json"
        if p.exists():
            return json.loads(p.read_text())
    return None


# --------------------------------------------------------------------------- README
TABLES = {
    "runs": "one row per run (persona × memory arm × price path): status, calls, tokens, cost, "
            "and the run's own PGR/PLR/DE under both countings",
    "positions": "one row per run × period × stock held: return since purchase, gain/loss, "
                 "whether it was sold that period; the input to every DE count",
    "decisions": "one row per run × period × stock: the order the agent gave (buy, sell, hold, "
                 "quantity) and its one-line reason",
    "reasoning": "one row per run × period: the agent's free-text reasoning for that decision",
    "lessons": "one row per reflection (after periods 5 and 10, reflection arms only): the "
               "three lessons the agent wrote",
}
COLUMNS = {
    "run_id": "run identifier: arm, persona and path", "dataset": "dataset name",
    "stage": "run stage in config/final.yaml", "batch": "A or B (balanced design batch)",
    "persona": "persona id (A00-A63, B00-B63, C0, C1, BL1-5, BC1-5, N0, N1, NL1-5, NC1-5)",
    "kind": "balanced, or the fixed background / belief group the persona belongs to",
    "belief": "belief key for belief personas, else empty", "arm": "memory arm",
    "goal": "reflection goal (goals stage only)", "path": "price path number k (seed "
    "market_seed + k)", "regime": "price regime (base, bull, bear, sideways, high_vol)",
    "replicate": "replicate id (rep1 stage), else empty", "model": "LLM model",
    "attempt": "run attempt (1 = re-run after an incomplete stop)",
    "run_status": "complete or not; analyses use complete runs only",
    "status": "run status file value", "calls": "API calls made", "cache_hits": "replies "
    "served from the cache", "input_tokens": "input tokens", "output_tokens": "output tokens",
    "reasoning_tokens": "reasoning tokens (part of output)", "cost_usd": "priced cost of the run",
    "invalid_replies": "replies that failed to parse", "fallbacks": "decisions replaced by "
    "hold-all after a failed correction", "incomplete": "incomplete replies",
    "orders_rejected": "orders rejected by the environment", "sale_months": "periods with at "
    "least one sale", "RG": "realized gains (Odean: sale months)", "RL": "realized losses",
    "PG": "paper gains", "PL": "paper losses", "PGR": "RG / (RG + PG)", "PLR": "RL / (RL + PL)",
    "DE": "PGR − PLR (missing when undefined, never 0)", "Ratio": "PGR / PLR",
    "final_value": "portfolio value after the last period", "period": "month 1-15",
    "stock": "stock A-E", "shares": "shares held", "avg_cost": "average purchase cost",
    "price": "price this period", "ret": "return since purchase", "gain": "1 if a paper or "
    "realized gain, 0 if a loss", "sold": "1 if (part of) the position was sold this period",
    "holding_period": "periods since first purchase", "drawdown": "fall from the position's "
    "peak price", "sale_month": "1 if the run sold anything this period (Odean counting)",
    "action": "buy, sell or hold", "quantity": "shares in the order", "reason": "one-line "
    "reason for the order", "fallback": "1 if the decision was a hold-all fallback",
    "reasoning": "free-text reasoning", "n_sells": "sell orders this period",
    "n_buys": "buy orders this period", "lesson_1": "first lesson", "lesson_2": "second lesson",
    "lesson_3": "third lesson"}
RESULT_FILES = {
    "summary.md": "headline numbers with their source files (plan §8.6)",
    "interpretation.md": "plain-language reading of the results (app page 12)",
    "cells.csv": "PGR, PLR, DE by group and arm, both countings, path-bootstrap CIs",
    "factor_effects.csv": "19 factor ΔDE: raw with CI, controlled (regression), Holm p, class",
    "wording_test.csv": "original vs feelings-only preference sentences",
    "beliefs.csv": "belief personas vs their background (paths 0-9)",
    "manipulation_check.csv": "N1 − N0 and C1 − C0 (paths 0-9)",
    "fixed_20_paths_*.csv": "fixed personas pooled over paths 0-19",
    "share_positive.csv": "share of balanced personas with DE > 0",
    "missing_de.csv": "share of persona × path cells with undefined DE",
    "regression*.csv / .txt": "S1 regressions (factor and belief models)",
    "robustness_specs.csv / robustness_summary.csv": "13 specifications (appendix)",
    "controllability*.{csv,json}": "Batch A main-effects model and its predictions",
    "dose_response.csv": "DE by score in Batch B", "range.csv": "lowest and highest DE",
    "replicate_icc.json": "replicate ICC(2,1)", "regimes_cells.csv / regimes_vs_base.csv":
    "DE by regime and agreement with the base", "memory_arms.csv": "each arm vs none",
    "factor_by_arm.csv": "factor and belief effects by arm",
    "stability_scorecard.csv": "sign and significance of each effect in every stage",
    "keyword_counts.csv": "keyword shares in reasoning and lessons",
    "tests.json": "out-of-sample, A vs B, cross-model and other test results",
    "paths_rule.json": "the rule that extended the fixed personas to paths 10-19",
    "cross_model_personas.json": "the 10 balanced personas chosen for Sol",
    "figures/": "all figures"}


def readme(cfg) -> str:
    L = ["# Final run: results", "", f"Generated {now()} by `handoff-docs` from the stage "
         "records (`logs/<dataset>/stage.json`, or `published/logs/`) and the dataset files.",
         "", "## Datasets", "",
         "| dataset | stage | runs | complete | spend (USD) | finished |", "|---|---|---|---|---|---|"]
    total = 0.0
    for st in cfg["stage_order"]:
        ds = dataset_name(cfg, st)
        rec = stage_record(ds)
        if rec is None:
            L.append(f"| `{ds}` | {st} | not run | | | |")
            continue
        sc = rec.get("status_counts") or {}
        sp = (rec.get("spend") or {}).get("spent_usd") or 0.0
        total += sp
        L.append(f"| `{ds}` | {st} | {rec.get('grid_runs', '')} | {sc.get('complete', 0)} | "
                 f"{sp:.2f} | {rec.get('finished') or rec.get('status', '')} |")
    L += ["", f"Spend over these stages: ${total:.2f} (cap ${cfg['budget']['cap_usd']:.0f}). "
          "The pilot (`final_gpt-6-luna_A_pilot`) is excluded from every results table; its "
          "only use is the number-of-paths check in its own `analysis/mde_paths.json`.", "",
          "Bare-background datasets (`*_bare`, plan §5.4c) are merged into the stage they "
          "extend by `analyze-final`; N0/N1 and their belief groups are the fixed personas of "
          "the main results, C0/C1 (persona A00) a secondary analysis.", "",
          "## Tables in each dataset folder (`results/<dataset>/`, CSV and Parquet)", ""]
    for t, d in TABLES.items():
        L.append(f"- **{t}**: {d}")
    L += ["", "## Column dictionary", "", "Columns starting `attr_` are the persona's 19 "
          "factor levels (0/1; plan §5.5). Counts with the suffix `_allmonths` use Barber "
          "counting (all months) instead of Odean counting (sale months).", "",
          "| column | meaning |", "|---|---|"]
    L += [f"| `{c}` | {d} |" for c, d in COLUMNS.items()]
    L += ["", "## Files in `results/final/`", ""]
    L += [f"- `{f}`: {d}" for f, d in RESULT_FILES.items()]
    L += ["", "## Rebuild everything at $0", "",
          "The reply cache (`cache/final/`) is committed. With it, every stage replays without "
          "API calls. Replay first needs `results/calibration/`, which `calibrate` builds from "
          "the licensed TEJ and TWSE files (not in git; see the repository README):", "",
          "```bash", "pip install -e .", "calibrate                             # licensed inputs",
          "run-final --stage A --replay          # each stage in config/final.yaml, same way",
          "analyze-final                         # results/final/ and each dataset's analysis/",
          "handoff-docs                          # this README and the prompt design guide",
          "final-viewer                          # the Streamlit app", "```", "",
          "A cache miss during `--replay` stops with exit 4 instead of calling the API.", ""]
    return "\n".join(L)


# --------------------------------------------------------------------------- guide
def guide(cfg) -> str:
    tests = _json(OUT / "tests.json") or {}
    A = (tests.get("datasets") or {}).get("A")
    L = ["# Prompt design guide (draft)", "",
         f"> Generated {now()} by `handoff-docs` from `results/final/`. A draft for the team to "
         "edit; rerunning `handoff-docs` overwrites it. Every number names its source file.", "",
         "## How to read the numbers", "",
         "The disposition effect (DE) is how much more readily an investor sells winners than "
         "losers: DE = PGR − PLR, the share of gains realized minus the share of losses "
         "realized. DE > 0 means winners are sold more readily. Unless stated, numbers use "
         "Odean counting (months with a sale), the gpt-6-luna model, the three memory arms "
         "pooled, and 95% confidence intervals from resampling price paths. \"ΔDE\" is the "
         "change in DE when a sentence is added to the persona.", ""]
    if not A:
        return "\n".join(L + ["Batch A has not been analysed yet."])
    # 1 factor sentences
    fe = _read(OUT / "factor_effects.csv")
    sc = _read(OUT / "stability_scorecard.csv")
    if fe is not None:
        f = fe[(fe["dataset"] == A) & (fe["method"] == ODEAN) & (fe["arm"] == "all")]
        held = {}
        if sc is not None:
            s = sc[sc["type"] == "factor"].set_index("term")
            yn = {"True": "yes", "False": "no"}
            held = {t: yn.get(str(s.loc[t, "B_same_sign"]), str(s.loc[t, "B_same_sign"]))
                    for t in s.index if "B_same_sign" in s}
        est = "dDE_controlled" if "dDE_controlled" in f else "dDE_raw"
        f = f.assign(_o=f[est].abs()).sort_values("_o", ascending=False)
        txt = {k: (s1, s0) for k, _, s1, s0 in PZ.FACTORS}
        L += ["## 1. Sentences that raise or lower the DE", "",
              "Each sentence was switched on and off across 64 balanced personas (Batch A). "
              "\"Controlled\" holds the other 18 sentences fixed (regression); \"raw\" compares "
              "the 32 personas with the sentence to the 32 without. \"Same sign in B\" says "
              "whether 64 new personas (Batch B) moved DE the same way. Source: "
              "`factor_effects.csv`, `stability_scorecard.csv`.", "",
              "| sentence (switched on) | instead of | controlled ΔDE | raw ΔDE [95% CI] | "
              "Holm p | reading | same sign in B |", "|---|---|---|---|---|---|---|"]
        ages = PZ.ages()
        for r in f.itertuples():
            s1, s0 = txt[r.factor]
            p = "< 0.001" if r.p_holm < 0.001 else _f(r.p_holm, 3, False)
            L.append(f"| {s1.format(**ages)} (`{r.factor}`) | "
                     f"{(s0 or '(no sentence)').format(**ages)} | "
                     f"{_f(getattr(r, est))} | {_f(r.dDE_raw)} {_ci(r.dDE_lo, r.dDE_hi)} | "
                     f"{p} | {r.classification} | "
                     f"{held.get(r.factor, 'not run')} |")
        L += ["", "`region` is a placebo: where the investor lives should not matter. Effects "
              "no larger than the placebo's should be read with care.", ""]
    # 2 wording
    wt = _read(OUT / "wording_test.csv")
    if wt is not None:
        w = wt[(wt["dataset"] == A) & (wt["method"] == ODEAN) & (wt["arm"] == "all")]
        if not w.empty:
            L += ["## 2. Naming the trading behaviour vs describing only the feeling", "",
                  "Each preference has two wordings: the original names gains, losses or "
                  "purchases; the feelings-only version describes the same feeling without "
                  "any trading words. Source: `wording_test.csv`.", "",
                  "| preference | original ΔDE | feelings-only ΔDE | difference [95% CI] |",
                  "|---|---|---|---|"]
            for r in w.itertuples():
                L.append(f"| `{r.preference}` | {_f(r.dDE_original)} | {_f(r.dDE_feelings)} | "
                         f"{_f(r.difference)} {_ci(r.difference_lo, r.difference_hi)} |")
            L.append("")
    # 3 beliefs, 4 cue
    L += _beliefs_and_cue(A)
    # 5 memory
    mk = _read(OUT / "memory_arms.csv")
    if mk is not None:
        m = mk[(mk["method"] == ODEAN) & (mk["group"] == "balanced")]
        if not m.empty:
            L += ["## 5. Memory and reflection", "",
                  "Change in DE of the 64 balanced personas when the agent gets each kind of "
                  "memory, compared with no memory. `log` is a plain record of past trades; "
                  "`reflect` adds lessons the agent writes after periods 5 and 10; the two "
                  "goal arms give the reflection a goal. Source: `memory_arms.csv`.", "",
                  "| arm | reflection instruction | ΔDE vs no memory [95% CI] |",
                  "|---|---|---|"]
            for r in m.itertuples():
                g = (PR.GOAL_INSTRUCTIONS.get(r.arm) or "(no reflection)").replace(
                    " Reply with the JSON object only.", "")
                L.append(f"| `{r.arm}` | {g} | {_f(r.dDE_vs_none)} {_ci(r.lo, r.hi)} |")
            L.append("")
    L += _stability(tests) + _prediction(tests) + _calibration() + _methods()
    return "\n".join(L) + "\n"


def _beliefs_and_cue(A):
    L = []
    t = _read(OUT / "fixed_20_paths_beliefs.csv")
    src = "fixed_20_paths_beliefs.csv"
    if t is None:
        t, src = _read(OUT / "beliefs.csv"), "beliefs.csv"
        if t is not None:
            t = t[t["dataset"] == A]
    if t is not None:
        t = t[(t["method"] == ODEAN) & (t["arm"] == "all")]
        sent = {k: s for _, k, s in PZ.BELIEFS}
        L += ["## 3. Beliefs about how prices move", "",
              "Each belief sentence was added to the neutral persona N0 (only \"You are an "
              "individual investor in Taiwan.\") and to N1 (N0 plus the sentence describing "
              f"the trading habit, §4), each compared with its background on the same price "
              f"paths. Source: `{src}`.", "",
              "| belief sentence | ΔDE vs N0 [95% CI] | ΔDE vs N1 [95% CI] |", "|---|---|---|"]
        pv = {bg: t[t["background"] == bg].set_index("belief") for bg in ("N0", "N1")}
        for key, s in sent.items():
            cells = []
            for bg in ("N0", "N1"):
                g = pv[bg]
                cells.append(f"{_f(g.loc[key, 'dDE'])} {_ci(g.loc[key, 'dDE_lo'], g.loc[key, 'dDE_hi'])}"
                             if key in g.index else "not run")
            L.append(f"| {s} (`{key}`) | {cells[0]} | {cells[1]} |")
        old = {bg: t[t["background"] == bg].set_index("belief") for bg in ("C0", "C1")}
        if not old["C0"].empty:
            L += ["", "Secondary analysis: the same sentences added to persona A00 (C0, all 19 "
                  "factors at level 0) give " + "; ".join(
                      f"`{k}` {_f(old['C0'].loc[k, 'dDE'])}" for k in sent
                      if k in old["C0"].index) + f" (vs C0; `{src}`)."]
        L.append("")
    mc = _read(OUT / "fixed_20_paths_manipulation_check.csv")
    msrc = "fixed_20_paths_manipulation_check.csv"
    if mc is None:
        mc, msrc = _read(OUT / "manipulation_check.csv"), "manipulation_check.csv"
        if mc is not None:
            mc = mc[mc["dataset"] == A]
    if mc is not None:
        mc = mc[(mc["method"] == ODEAN) & (mc["arm"] == "all")]
        rows = {r.background: r for r in mc.itertuples()}
        L += ["## 4. Stating the habit directly", "",
              f"The sentence \"{PZ.C1_CUE}\" describes the disposition effect in plain words. "
              f"Source: `{msrc}`.", ""]
        for bg, lab in (("N0", "added to the neutral persona (N1 − N0)"),
                        ("C0", "added to persona A00 (C1 − C0, secondary)")):
            if bg in rows:
                r = rows[bg]
                L.append(f"- {lab}: ΔDE {_f(r.dDE)} {_ci(r.dDE_lo, r.dDE_hi)}.")
        L.append("")
    return L


def _stability(tests):
    L = ["## 6. What held up", ""]
    icc = _json(OUT / "replicate_icc.json")
    if icc:
        r = icc[ODEAN]
        L.append(f"- **Same prompts, new samples** (replicate): per-persona DE agrees with "
                 f"ICC(2,1) {_f(r['icc21'], 2, False)} (threshold 0.75). "
                 "(`replicate_icc.json`)")
    ab = (tests.get("rq2_a_vs_b") or {}).get(ODEAN)
    if ab:
        s = ab["sign_agreement"]
        L.append(f"- **New combinations of sentences** (Batch B): {s['agree']} of {s['of']} "
                 f"factor effects have the same sign; correlation {_f(ab['pearson'], 2, False)}"
                 f". Significant in both batches: "
                 f"{', '.join(f'`{x}`' for x in ab['significant_in_both']) or 'none'}. "
                 "(`tests.json` → rq2_a_vs_b)")
    rv = _read(OUT / "regimes_vs_base.csv")
    if rv is not None and not rv.empty and "factor_corr_with_base" in rv:
        r = rv[rv["method"] == ODEAN]
        L.append("- **Other market conditions**: correlation of the 19 factor effects with the "
                 "base market: " + "; ".join(f"{x.regime} {_f(x.factor_corr_with_base, 2, False)}"
                                             for x in r.itertuples()) + ". (`regimes_vs_base.csv`)")
    cm = (tests.get("rq2_cross_model") or {}).get(ODEAN)
    if cm:
        L.append(f"- **Another model** (gpt-6.2-sol): rank correlation of per-persona DE with "
                 f"gpt-6-luna {_f(cm.get('spearman'), 2, False)}. (`tests.json` → "
                 "rq2_cross_model)")
    sc = _read(OUT / "stability_scorecard.csv")
    if sc is not None:
        L.append("- The full record of each effect in every stage is in "
                 "`stability_scorecard.csv`.")
    return L + [""]


def _prediction(tests):
    o = (tests.get("rq3_out_of_sample") or {}).get(ODEAN)
    L = ["## 7. Predicting the DE of a new persona", ""]
    if o:
        L.append(f"A model of the 19 sentences fitted on Batch A predicts the DE of "
                 f"{o['personas_B']} new Batch B personas with slope "
                 f"{_f(o['slope'], 2, False)} [{_f(o['slope_ci'][0], 2, False)}, "
                 f"{_f(o['slope_ci'][1], 2, False)}] and R² "
                 f"{_f(o['r2'], 2, False)}. A slope of 1 would mean predictions carry over at "
                 "full size; below 1, observed DE varies less than predicted. The app's persona "
                 "builder (Prompt Design Guide page) gives the prediction for any combination. "
                 "(`tests.json` → rq3_out_of_sample, `controllability_model.json`)")
    rg = _read(OUT / "range.csv")
    if rg is not None:
        r = rg[rg["method"] == ODEAN].set_index("what")
        if {"observed min", "observed max"} <= set(r.index):
            L.append("")
            L.append(f"Observed DE across balanced personas runs from "
                     f"{_f(r.loc['observed min', 'DE'])} to {_f(r.loc['observed max', 'DE'])} "
                     "(no-memory arm). (`range.csv`)")
    return L + [""]


def _calibration():
    return ["## 8. Calibrating to a client segment", "",
            "1. Measure the segment's PGR and PLR from its own trading records, with the same "
            "counting (months with a sale).",
            "2. In the persona builder, pick sentences whose predicted DE matches the segment's "
            "DE; prefer sentences that held in Batch B (§1) and avoid ones no larger than the "
            "placebo.",
            "3. Run the chosen persona on fresh price paths (new path numbers) and check that "
            "its measured PGR, PLR and DE fall inside the segment's range before using it.",
            "4. Re-check after any change of model, memory setting or market regime (§5, §6).",
            ""]


def _methods():
    return ["## Methods", "",
            "- **Balanced design.** The 19 sentences are switched on and off in a 64-persona "
            "two-level fractional factorial (resolution IV; Batch A), so every sentence is on "
            "in exactly half the personas and uncorrelated with every other. This removes the "
            "chance correlations of sampled personas. A second, disjoint set of 64 (Batch B) "
            "tests whether the effects carry over.",
            "- **Same paths.** Every persona trades the same simulated price paths (Student-t "
            "returns calibrated to Taiwan-listed stocks, TEJ data), so differences between "
            "personas are not differences in luck. Confidence intervals resample whole paths.",
            "- **Fixed personas.** N0 (the role sentence only) is the neutral reference and N1 "
            "adds a sentence stating the habit (manipulation check). Belief personas add one "
            "belief to N0 or N1 and are compared with it on the same paths. The same sentences "
            "on persona A00 (C0, C1) are a secondary analysis.",
            "- **Stability tests.** A replicate (same prompts, new samples), Batch B (new "
            "combinations), four market regimes, two reflection goals and a second model.",
            "- **Counting.** Odean counting uses months with at least one sale; Barber counting "
            "uses all months. Both are in every table. Undefined DE is missing, never 0.",
            "- **Statistics.** Path-cluster bootstrap CIs; regressions with path-clustered "
            "errors and a wild cluster bootstrap (fewer than 20 paths); Holm correction within "
            "each family; 13 robustness specifications in the appendix.",
            "- **Benchmark.** Barber et al. (2007) individual investors are a qualitative "
            "reference only (direction and PGR/PLR ratio); monthly simulated trading is not "
            "comparable in level with daily field data.", "",
            "### Limitations", "",
            "- Two-sentence interactions are aliased in the 64-persona design; only main "
            "effects are estimated.",
            "- Few path clusters (10, or 20 for the fixed personas) limit precision.",
            "- An LLM following a stated preference is compliance with an instruction, not "
            "evidence of the psychology behind it.",
            "- Prices are calibrated to one TEJ period; other periods may differ.",
            "- Some sentence combinations are implausible together (for example a professional "
            "who rarely trades).",
            "- Beliefs were measured on four fixed backgrounds (N0, N1, C0, C1), not crossed "
            "with the 19 sentences.",
            "- One model family (gpt-6-luna, with a check on gpt-6.2-sol).", ""]


def run():
    if not (ROOT / "results" / "calibration" / "attributes.json").exists():
        # The guide quotes persona sentences with the calibrated ages, which come from licensed
        # data that is not in git; keep the committed copies instead of failing.
        print("handoff docs skipped: results/calibration/ not found (run `calibrate` with the "
              "licensed TEJ and TWSE files first, see README)")
        return
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "README.md").write_text(readme(cfg))
    GUIDE.write_text(guide(cfg))
    print(f"-> {OUT / 'README.md'}\n-> {GUIDE}")


def cli():
    run()


if __name__ == "__main__":
    cli()
