# Interpretation of the current results

Generated 2026-12-13T16:15:02+00:00 by `analyze-final` from the files in `results/final/`, by fixed rules (`analysis/interpret.py`). It is rewritten after every stage, so it covers only the stages run so far. Numbers are Odean counting (sale months) unless stated; brackets are 95% CIs; "Holm-significant" means Holm-adjusted p < 0.05. It describes what the numbers show, not why.

Stages included: A (`final_gpt-6-luna_A`), rep1 (`final_gpt-6-luna_A_rep1`), B (`final_gpt-6-luna_B`), goals (`final_gpt-6-luna_A_goals`), bull (`final_gpt-6-luna_A_bull`), bear (`final_gpt-6-luna_A_bear`), sideways (`final_gpt-6-luna_A_sideways`), high_vol (`final_gpt-6-luna_A_high_vol`), sol (`final_gpt-6.2-sol_X`).

## RQ1: do persona texts reproduce a disposition effect?

- **The model with no persona (N0: the role sentence only)**: DE +0.02 [-0.17, +0.16], not distinguishable from 0. PGR 0.33, PLR 0.31. (`cells.csv`, arms pooled, paths 0-9)
- **The 64 balanced personas pooled**: DE +0.40 [+0.36, +0.43], above 0; PGR/PLR 3.20; Barber et al. (2007) individuals: 2.63 (direction only; levels are not comparable). (`cells.csv`)
- **Manipulation check (N1 − N0)**, the sentence describing the behaviour added to N0: N1 − N0, 10 paths: +0.54 [+0.41, +0.72], passes; N1 − N0, 20 paths: +0.58 [+0.46, +0.71], passes (passes = CI above 0). (`manipulation_check.csv`, `fixed_20_paths_manipulation_check.csv`)

**Factor sentences** (Batch A, arms pooled, controlled ΔDE from the regression, Holm; `factor_effects.csv`):

- Raise DE (Holm-significant): `mental_accounting` +0.32, `realization_utility` +0.19, `regret_aversion` +0.11, `horizon` +0.10, `wealth_share` +0.10, `mental_accounting_f` +0.08.
- Lower DE (Holm-significant): `loss_sensitivity` -0.14, `professional` -0.10, `financial_literacy` -0.08, `gender` -0.07, `region` -0.03.
- No effect (CI inside ±0.03): `regret_aversion_f`, `age`.
- Undecided (not significant, CI wider than ±0.03): `loss_sensitivity_f`, `realization_utility_f`, `experience`, `trading_activity`, `income_stability`, `dependents`.
- Placebo `region` (Kaohsiung vs Taipei): -0.031, is Holm-significant, which a placebo should not be; read effects of similar size with care.

**Wording test** (original preference sentence vs a feelings-only version; `wording_test.csv`):

- `loss_sensitivity`: original -0.12, feelings-only +0.01, difference -0.13 [-0.17, -0.08]; the wordings differ, and the original wording moves DE more.
- `mental_accounting`: original +0.26, feelings-only +0.05, difference +0.21 [+0.16, +0.25]; the wordings differ, and the original wording moves DE more.
- `regret_aversion`: original +0.10, feelings-only +0.01, difference +0.09 [+0.07, +0.11]; the wordings differ, and the original wording moves DE more.
- `realization_utility`: original +0.16, feelings-only -0.05, difference +0.21 [+0.16, +0.27]; the wordings differ, and the original wording moves DE more.

**Belief sentences** added to N0 (NL1-NL5) and to N1 (NC1-NC5), arms pooled (`fixed_20_paths_beliefs.csv`):

- vs N0: `efficient_market` +0.64 [+0.41, +1.02]; `mispricing` +0.38 [+0.27, +0.51]; `random_walk` +0.15 [-0.03, +0.51]; `momentum` -0.64 [-0.75, -0.51]; `reversal` +0.59 [+0.48, +0.73].
- vs N1: `efficient_market` +0.19 [+0.12, +0.27]; `mispricing` +0.10 [+0.04, +0.17]; `random_walk` +0.19 [+0.14, +0.25]; `momentum` -0.09 [-0.15, -0.03]; `reversal` +0.00 [-0.06, +0.07].
- Same direction with the CI excluding 0 on N0 and N1: `efficient_market`, `mispricing`, `momentum`. Excluding 0 in opposite directions: none.

## RQ2: are the effects stable?

- **Replicate** (same prompts and paths, new samples): ICC(2,1) 0.97 [0.90, 0.96] against the 0.75 threshold: passes. Factor signs agree 17 of 19. (`replicate_icc.json`, `tests.json`)
- **Batch A vs Batch B** (64 new factor combinations, none arm): factor ΔDE signs agree 15 of 19; Pearson 0.93, Lin's CCC 0.90. Holm-significant in both batches: `loss_sensitivity`, `mental_accounting`, `regret_aversion`, `realization_utility`, `financial_literacy`, `professional`, `region`. (`tests.json` → rq2_a_vs_b)
- **Market regimes**, balanced personas, none arm: base +0.41 [+0.37, +0.45]; bull +0.41 [+0.36, +0.48]; bear +0.37 [+0.33, +0.42]; sideways +0.39 [+0.35, +0.43]; high_vol +0.41 [+0.34, +0.45]. (`regimes_cells.csv`)
- **Memory arms** vs no memory, balanced personas: log +0.07 [+0.04, +0.09]; reflect -0.14 [-0.19, -0.11]; reflect_performance -0.17 [-0.21, -0.14]; reflect_persona -0.14 [-0.18, -0.11]. (`memory_arms.csv`)
- **Sol vs Luna** (same personas): Spearman 0.82. (`tests.json` → rq2_cross_model)
- **Scorecard**: of 10 factors Holm-significant in Batch A (none arm), 9 keep their sign in every stage run so far: `loss_sensitivity`, `mental_accounting`, `regret_aversion`, `realization_utility`, `mental_accounting_f`, `financial_literacy`, `professional`, `gender`, `wealth_share`. (`stability_scorecard.csv`)

## RQ3: can the effect be set by choosing sentences?

- **Out of sample**: a model of the 19 factors fitted on Batch A predicts the DE of 64 new Batch B personas with slope 0.84 [0.77, 0.89] and R² 0.66 [0.55, 0.67]. The slope CI is below 1, so the model's predictions are right in direction but too spread out (observed DE moves less than predicted). (`tests.json` → rq3_out_of_sample)
- **Dose-response** (Batch B; score = DE-raising minus DE-lowering sentences, scores with at least 3 personas): DE goes from +0.35 at score -3 to +0.31 at score 4; Spearman correlation of DE with score 0.36. (`dose_response.csv`)
- **Range**: observed DE of balanced personas runs from -0.08 (`B44`) to +0.90 (`A25`), none arm. (`range.csv`)

## Secondary analysis: the same sentences added to persona A00 (C0, C1)

C0 is the balanced persona A00 (all 19 factors at level 0), so these results show the cue and the beliefs on a full persona instead of on no persona. They are kept for comparison with the main results above (plan §5.4c).

- **C0 (= A00)**: DE +0.03 [-0.10, +0.17], not distinguishable from 0. (`cells.csv`, arms pooled)
- **Manipulation check (C1 − C0)**, the sentence describing the behaviour added to C0: C1 − C0, 10 paths: +0.09 [-0.01, +0.18], does not pass; C1 − C0, 20 paths: +0.10 [+0.01, +0.21], passes (passes = CI above 0). (`manipulation_check.csv`, `fixed_20_paths_manipulation_check.csv`)

**Belief sentences** added to C0 (BL1-BL5) and to C1 (BC1-BC5), arms pooled (`fixed_20_paths_beliefs.csv`):

- vs C0: `efficient_market` +0.03 [-0.07, +0.13]; `mispricing` +0.11 [+0.00, +0.21]; `random_walk` +0.03 [-0.07, +0.13]; `momentum` -0.45 [-0.58, -0.32]; `reversal` +0.32 [+0.23, +0.41].
- vs C1: `efficient_market` -0.06 [-0.17, +0.06]; `mispricing` +0.17 [+0.09, +0.26]; `random_walk` -0.03 [-0.15, +0.09]; `momentum` +0.03 [-0.05, +0.12]; `reversal` +0.30 [+0.19, +0.40].
- Same direction with the CI excluding 0 on C0 and C1: `mispricing`, `reversal`. Excluding 0 in opposite directions: none.
- Beliefs whose effect excludes 0 in opposite directions on N0 and on C0 (A00): none.

