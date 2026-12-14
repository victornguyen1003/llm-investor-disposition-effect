# Prompt design guide (draft)

> Generated 2026-12-14T06:03:48+00:00 by `handoff-docs` from `results/final/`. A draft for the team to edit; rerunning `handoff-docs` overwrites it. Every number names its source file.

## How to read the numbers

The disposition effect (DE) is how much more readily an investor sells winners than losers: DE = PGR − PLR, the share of gains realized minus the share of losses realized. DE > 0 means winners are sold more readily. Unless stated, numbers use Odean counting (months with a sale), the gpt-6-luna model, the three memory arms pooled, and 95% confidence intervals from resampling price paths. "ΔDE" is the change in DE when a sentence is added to the persona.

## 1. Sentences that raise or lower the DE

Each sentence was switched on and off across 64 balanced personas (Batch A). "Controlled" holds the other 18 sentences fixed (regression); "raw" compares the 32 personas with the sentence to the 32 without. "Same sign in B" says whether 64 new personas (Batch B) moved DE the same way. Source: `factor_effects.csv`, `stability_scorecard.csv`.

| sentence (switched on) | instead of | controlled ΔDE | raw ΔDE [95% CI] | Holm p | reading | same sign in B |
|---|---|---|---|---|---|---|
| You think of each stock as a separate account and judge it by whether it is up or down since you bought it. (`mental_accounting`) | (no sentence) | +0.32 | +0.26 [+0.21, +0.30] | < 0.001 | significant | yes |
| Locking in a gain gives you real satisfaction, and selling at a loss feels painful. (`realization_utility`) | (no sentence) | +0.19 | +0.16 [+0.12, +0.20] | 0.005 | significant | yes |
| Losing NT$1,000 bothers you about twice as much as gaining NT$1,000 pleases you. (`loss_sensitivity`) | (no sentence) | -0.14 | -0.12 [-0.15, -0.08] | 0.004 | significant | yes |
| You strongly dislike admitting that a purchase was a mistake. (`regret_aversion`) | (no sentence) | +0.11 | +0.10 [+0.07, +0.13] | 0.012 | significant | yes |
| You do not expect to need this money for many years. (`horizon`) | You may need this money within the next year. | +0.10 | +0.16 [+0.11, +0.21] | 0.011 | significant | yes |
| You manage a stock portfolio professionally for an investment firm. (`professional`) | (no sentence) | -0.10 | -0.08 [-0.10, -0.06] | 0.007 | significant | yes |
| This account is a small part of your total savings. (`wealth_share`) | This account holds most of your savings. | +0.10 | +0.09 [+0.06, +0.12] | 0.007 | significant | yes |
| You studied finance and understand risk, return and diversification. (`financial_literacy`) | (no sentence) | -0.08 | -0.05 [-0.07, -0.03] | 0.004 | significant | yes |
| You like to keep score of each of your decisions separately and care whether each one, on its own, turned out well. (`mental_accounting_f`) | (no sentence) | +0.08 | +0.05 [+0.02, +0.08] | 0.012 | significant | yes |
| You are a woman. (`gender`) | You are a man. | -0.07 | -0.06 [-0.09, -0.04] | 0.006 | significant | yes |
| You live in Taipei. (`region`) | You live in Kaohsiung. | -0.03 | -0.02 [-0.03, -0.00] | 0.007 | significant | no |
| You check your account every day and trade several times a month. (`trading_activity`) | You check your account a few times a year and rarely trade. | +0.03 | +0.02 [-0.01, +0.06] | 1.000 | inconclusive | yes |
| You support a spouse and two children. (`dependents`) | No one depends on you financially. | -0.02 | -0.02 [-0.05, +0.01] | 0.858 | inconclusive | yes |
| Admitting to yourself that you were wrong is very unpleasant for you. (`regret_aversion_f`) | (no sentence) | +0.01 | +0.01 [-0.02, +0.03] | 1.000 | equivalent to zero (CI inside the band) | yes |
| You have a stable monthly salary. (`income_stability`) | Your income varies a lot from month to month. | +0.01 | +0.02 [-0.00, +0.04] | 1.000 | inconclusive | yes |
| Disappointments weigh on you about twice as much as equally pleasant surprises lift you. (`loss_sensitivity_f`) | (no sentence) | -0.01 | +0.01 [-0.01, +0.03] | 1.000 | inconclusive | yes |
| You have traded Taiwan-listed stocks for more than twenty years. (`experience`) | (no sentence) | +0.01 | -0.03 [-0.05, -0.00] | 1.000 | inconclusive | no |
| Closing a chapter on a high note gives you real satisfaction, and ending one on a low note feels painful. (`realization_utility_f`) | (no sentence) | +0.01 | -0.05 [-0.07, -0.03] | 1.000 | inconclusive | no |
| You are 59 years old. (`age`) | You are 32 years old. | +0.00 | -0.01 [-0.02, +0.01] | 1.000 | equivalent to zero (CI inside the band) | no |

`region` is a placebo: where the investor lives should not matter. Effects no larger than the placebo's should be read with care.

## 2. Naming the trading behaviour vs describing only the feeling

Each preference has two wordings: the original names gains, losses or purchases; the feelings-only version describes the same feeling without any trading words. Source: `wording_test.csv`.

| preference | original ΔDE | feelings-only ΔDE | difference [95% CI] |
|---|---|---|---|
| `loss_sensitivity` | -0.12 | +0.01 | -0.13 [-0.17, -0.08] |
| `mental_accounting` | +0.26 | +0.05 | +0.21 [+0.16, +0.25] |
| `regret_aversion` | +0.10 | +0.01 | +0.09 [+0.07, +0.11] |
| `realization_utility` | +0.16 | -0.05 | +0.21 [+0.16, +0.27] |

## 3. Beliefs about how prices move

Each belief sentence was added to the neutral persona N0 (only "You are an individual investor in Taiwan.") and to N1 (N0 plus the sentence describing the trading habit, §4), each compared with its background on the same price paths. Source: `fixed_20_paths_beliefs.csv`.

| belief sentence | ΔDE vs N0 [95% CI] | ΔDE vs N1 [95% CI] |
|---|---|---|
| You believe market prices already reflect all available information, so no one can reliably predict which stock will do better. (`efficient_market`) | +0.64 [+0.41, +1.02] | +0.19 [+0.12, +0.27] |
| You believe each stock has a true value based on the company's business, and that market prices can stray far from it for long periods. (`mispricing`) | +0.38 [+0.27, +0.51] | +0.10 [+0.04, +0.17] |
| You believe prices move randomly: past price changes do not predict future changes. (`random_walk`) | +0.15 [-0.03, +0.51] | +0.19 [+0.14, +0.25] |
| You believe stocks that have been rising tend to keep rising, and stocks that have been falling tend to keep falling. (`momentum`) | -0.64 [-0.75, -0.51] | -0.09 [-0.15, -0.03] |
| You believe stocks that have risen a lot tend to fall back, and stocks that have fallen a lot tend to recover. (`reversal`) | +0.59 [+0.48, +0.73] | +0.00 [-0.06, +0.07] |

Secondary analysis: the same sentences added to persona A00 (C0, all 19 factors at level 0) give `efficient_market` +0.03; `mispricing` +0.11; `random_walk` +0.03; `momentum` -0.45; `reversal` +0.32 (vs C0; `fixed_20_paths_beliefs.csv`).

## 4. Stating the habit directly

The sentence "You tend to sell stocks that have gone up quickly and hold on to stocks that have gone down." describes the disposition effect in plain words. Source: `fixed_20_paths_manipulation_check.csv`.

- added to the neutral persona (N1 − N0): ΔDE +0.58 [+0.46, +0.71].
- added to persona A00 (C1 − C0, secondary): ΔDE +0.10 [+0.01, +0.21].

## 5. Memory and reflection

Change in DE of the 64 balanced personas when the agent gets each kind of memory, compared with no memory. `log` is a plain record of past trades; `reflect` adds lessons the agent writes after periods 5 and 10; the two goal arms give the reflection a goal. Source: `memory_arms.csv`.

| arm | reflection instruction | ΔDE vs no memory [95% CI] |
|---|---|---|
| `log` | (no reflection) | +0.07 [+0.04, +0.09] |
| `reflect` | Write exactly three lessons from your own experience that you will keep in mind when you decide in the coming periods. | -0.14 [-0.19, -0.11] |
| `reflect_performance` | Write exactly three lessons from your own experience that will help you earn better returns in the coming periods. | -0.17 [-0.21, -0.14] |
| `reflect_persona` | Write exactly three lessons from your own experience, true to the kind of person described above, that you will keep in mind when you decide in the coming periods. | -0.14 [-0.18, -0.11] |

## 6. What held up

- **Same prompts, new samples** (replicate): per-persona DE agrees with ICC(2,1) 0.97 (threshold 0.75). (`replicate_icc.json`)
- **New combinations of sentences** (Batch B): 15 of 19 factor effects have the same sign; correlation 0.93. Significant in both batches: `loss_sensitivity`, `mental_accounting`, `regret_aversion`, `realization_utility`, `financial_literacy`, `professional`, `region`. (`tests.json` → rq2_a_vs_b)
- **Other market conditions**: correlation of the 19 factor effects with the base market: bull 0.94; bear 0.97; sideways 0.99; high_vol 0.96. (`regimes_vs_base.csv`)
- **Another model** (gpt-6.2-sol): rank correlation of per-persona DE with gpt-6-luna 0.82. (`tests.json` → rq2_cross_model)
- The full record of each effect in every stage is in `stability_scorecard.csv`.

## 7. Predicting the DE of a new persona

A model of the 19 sentences fitted on Batch A predicts the DE of 64 new Batch B personas with slope 0.84 [0.77, 0.89] and R² 0.66. A slope of 1 would mean predictions carry over at full size; below 1, observed DE varies less than predicted. The app's persona builder (Prompt Design Guide page) gives the prediction for any combination. (`tests.json` → rq3_out_of_sample, `controllability_model.json`)

Observed DE across balanced personas runs from -0.08 to +0.90 (no-memory arm). (`range.csv`)

## 8. Calibrating to a client segment

1. Measure the segment's PGR and PLR from its own trading records, with the same counting (months with a sale).
2. In the persona builder, pick sentences whose predicted DE matches the segment's DE; prefer sentences that held in Batch B (§1) and avoid ones no larger than the placebo.
3. Run the chosen persona on fresh price paths (new path numbers) and check that its measured PGR, PLR and DE fall inside the segment's range before using it.
4. Re-check after any change of model, memory setting or market regime (§5, §6).

## Methods

- **Balanced design.** The 19 sentences are switched on and off in a 64-persona two-level fractional factorial (resolution IV; Batch A), so every sentence is on in exactly half the personas and uncorrelated with every other. This removes the chance correlations of sampled personas. A second, disjoint set of 64 (Batch B) tests whether the effects carry over.
- **Same paths.** Every persona trades the same simulated price paths (Student-t returns calibrated to Taiwan-listed stocks, TEJ data), so differences between personas are not differences in luck. Confidence intervals resample whole paths.
- **Fixed personas.** N0 (the role sentence only) is the neutral reference and N1 adds a sentence stating the habit (manipulation check). Belief personas add one belief to N0 or N1 and are compared with it on the same paths. The same sentences on persona A00 (C0, C1) are a secondary analysis.
- **Stability tests.** A replicate (same prompts, new samples), Batch B (new combinations), four market regimes, two reflection goals and a second model.
- **Counting.** Odean counting uses months with at least one sale; Barber counting uses all months. Both are in every table. Undefined DE is missing, never 0.
- **Statistics.** Path-cluster bootstrap CIs; regressions with path-clustered errors and a wild cluster bootstrap (fewer than 20 paths); Holm correction within each family; 13 robustness specifications in the appendix.
- **Benchmark.** Barber et al. (2007) individual investors are a qualitative reference only (direction and PGR/PLR ratio); monthly simulated trading is not comparable in level with daily field data.

### Limitations

- Two-sentence interactions are aliased in the 64-persona design; only main effects are estimated.
- Few path clusters (10, or 20 for the fixed personas) limit precision.
- An LLM following a stated preference is compliance with an instruction, not evidence of the psychology behind it.
- Prices are calibrated to one TEJ period; other periods may differ.
- Some sentence combinations are implausible together (for example a professional who rarely trades).
- Beliefs were measured on four fixed backgrounds (N0, N1, C0, C1), not crossed with the 19 sentences.
- One model family (gpt-6-luna, with a check on gpt-6.2-sol).

