# Final run: results

Generated 2026-12-19T02:01:44+00:00 by `handoff-docs` from the stage records (`logs/<dataset>/stage.json`, or `published/logs/`) and the dataset files.

## Datasets

| dataset | stage | runs | complete | spend (USD) | finished |
|---|---|---|---|---|---|
| `final_gpt-6-luna_A_pilot` | pilot | 180 | 180 | 0.34 | 2026-12-12T06:25:55+00:00 |
| `final_gpt-6-luna_A` | A | 2280 | 2280 | 4.36 | 2026-12-12T15:29:40+00:00 |
| `final_gpt-6-luna_A_paths10_19` | A_paths10_19 | 360 | 360 | 0.66 | 2026-12-12T16:49:38+00:00 |
| `final_gpt-6-luna_A_rep1` | rep1 | 760 | 760 | 1.67 | 2026-12-12T20:26:56+00:00 |
| `final_gpt-6-luna_B` | B | 660 | 660 | 1.47 | 2026-12-12T23:28:55+00:00 |
| `final_gpt-6-luna_A_goals` | goals | 1520 | 1520 | 2.74 | 2026-12-13T04:09:11+00:00 |
| `final_gpt-6-luna_A_bull` | bull | 380 | 380 | 0.84 | 2026-12-13T05:34:17+00:00 |
| `final_gpt-6-luna_A_bear` | bear | 380 | 380 | 0.82 | 2026-12-13T10:02:47+00:00 |
| `final_gpt-6-luna_A_sideways` | sideways | 380 | 380 | 0.83 | 2026-12-13T11:08:31+00:00 |
| `final_gpt-6-luna_A_high_vol` | high_vol | 380 | 380 | 0.83 | 2026-12-13T12:23:04+00:00 |
| `final_gpt-6.2-sol_X` | sol | 110 | 110 | 6.16 | 2026-12-13T16:12:01+00:00 |
| `final_gpt-6-luna_A_bare` | A_bare | 360 | 360 | 0.69 | 2026-12-13T13:12:07+00:00 |
| `final_gpt-6-luna_A_paths10_19_bare` | A_paths10_19_bare | 360 | 360 | 0.40 | 2026-12-13T14:20:48+00:00 |
| `final_gpt-6-luna_B_bare` | B_bare | 20 | 20 | 0.00 | 2026-12-13T15:56:55+00:00 |
| `final_gpt-6-luna_A_rep1_bare` | rep1_bare | 120 | 120 | 0.24 | 2026-12-13T14:41:12+00:00 |
| `final_gpt-6-luna_A_goals_bare` | goals_bare | 240 | 240 | 0.43 | 2026-12-13T15:15:59+00:00 |
| `final_gpt-6-luna_A_bull_bare` | bull_bare | 60 | 60 | 0.12 | 2026-12-13T15:28:23+00:00 |
| `final_gpt-6-luna_A_bear_bare` | bear_bare | 60 | 60 | 0.12 | 2026-12-13T15:38:24+00:00 |
| `final_gpt-6-luna_A_sideways_bare` | sideways_bare | 60 | 60 | 0.12 | 2026-12-13T15:47:15+00:00 |
| `final_gpt-6-luna_A_high_vol_bare` | high_vol_bare | 60 | 60 | 0.12 | 2026-12-13T15:56:23+00:00 |

Spend over these stages: $22.96 (cap $50). The pilot (`final_gpt-6-luna_A_pilot`) is excluded from every results table; its only use is the number-of-paths check in its own `analysis/mde_paths.json`.

Bare-background datasets (`*_bare`, plan §5.4c) are merged into the stage they extend by `analyze-final`; N0/N1 and their belief groups are the fixed personas of the main results, C0/C1 (persona A00) a secondary analysis.

## Tables in each dataset folder (`results/<dataset>/`, CSV and Parquet)

- **runs**: one row per run (persona × memory arm × price path): status, calls, tokens, cost, and the run's own PGR/PLR/DE under both countings
- **positions**: one row per run × period × stock held: return since purchase, gain/loss, whether it was sold that period; the input to every DE count
- **decisions**: one row per run × period × stock: the order the agent gave (buy, sell, hold, quantity) and its one-line reason
- **reasoning**: one row per run × period: the agent's free-text reasoning for that decision
- **lessons**: one row per reflection (after periods 5 and 10, reflection arms only): the three lessons the agent wrote

## Column dictionary

Columns starting `attr_` are the persona's 19 factor levels (0/1; plan §5.5). Counts with the suffix `_allmonths` use Barber counting (all months) instead of Odean counting (sale months).

| column | meaning |
|---|---|
| `run_id` | run identifier: arm, persona and path |
| `dataset` | dataset name |
| `stage` | run stage in config/final.yaml |
| `batch` | A or B (balanced design batch) |
| `persona` | persona id (A00-A63, B00-B63, C0, C1, BL1-5, BC1-5, N0, N1, NL1-5, NC1-5) |
| `kind` | balanced, or the fixed background / belief group the persona belongs to |
| `belief` | belief key for belief personas, else empty |
| `arm` | memory arm |
| `goal` | reflection goal (goals stage only) |
| `path` | price path number k (seed market_seed + k) |
| `regime` | price regime (base, bull, bear, sideways, high_vol) |
| `replicate` | replicate id (rep1 stage), else empty |
| `model` | LLM model |
| `attempt` | run attempt (1 = re-run after an incomplete stop) |
| `run_status` | complete or not; analyses use complete runs only |
| `status` | run status file value |
| `calls` | API calls made |
| `cache_hits` | replies served from the cache |
| `input_tokens` | input tokens |
| `output_tokens` | output tokens |
| `reasoning_tokens` | reasoning tokens (part of output) |
| `cost_usd` | priced cost of the run |
| `invalid_replies` | replies that failed to parse |
| `fallbacks` | decisions replaced by hold-all after a failed correction |
| `incomplete` | incomplete replies |
| `orders_rejected` | orders rejected by the environment |
| `sale_months` | periods with at least one sale |
| `RG` | realized gains (Odean: sale months) |
| `RL` | realized losses |
| `PG` | paper gains |
| `PL` | paper losses |
| `PGR` | RG / (RG + PG) |
| `PLR` | RL / (RL + PL) |
| `DE` | PGR − PLR (missing when undefined, never 0) |
| `Ratio` | PGR / PLR |
| `final_value` | portfolio value after the last period |
| `period` | month 1-15 |
| `stock` | stock A-E |
| `shares` | shares held |
| `avg_cost` | average purchase cost |
| `price` | price this period |
| `ret` | return since purchase |
| `gain` | 1 if a paper or realized gain, 0 if a loss |
| `sold` | 1 if (part of) the position was sold this period |
| `holding_period` | periods since first purchase |
| `drawdown` | fall from the position's peak price |
| `sale_month` | 1 if the run sold anything this period (Odean counting) |
| `action` | buy, sell or hold |
| `quantity` | shares in the order |
| `reason` | one-line reason for the order |
| `fallback` | 1 if the decision was a hold-all fallback |
| `reasoning` | free-text reasoning |
| `n_sells` | sell orders this period |
| `n_buys` | buy orders this period |
| `lesson_1` | first lesson |
| `lesson_2` | second lesson |
| `lesson_3` | third lesson |

## Files in `results/final/`

- `summary.md`: headline numbers with their source files (plan §8.6)
- `interpretation.md`: plain-language reading of the results (app page 12)
- `cells.csv`: PGR, PLR, DE by group and arm, both countings, path-bootstrap CIs
- `factor_effects.csv`: 19 factor ΔDE: raw with CI, controlled (regression), Holm p, class
- `wording_test.csv`: original vs feelings-only preference sentences
- `beliefs.csv`: belief personas vs their background (paths 0-9)
- `manipulation_check.csv`: N1 − N0 and C1 − C0 (paths 0-9)
- `fixed_20_paths_*.csv`: fixed personas pooled over paths 0-19
- `share_positive.csv`: share of balanced personas with DE > 0
- `missing_de.csv`: share of persona × path cells with undefined DE
- `regression*.csv / .txt`: S1 regressions (factor and belief models)
- `robustness_specs.csv / robustness_summary.csv`: 13 specifications (appendix)
- `controllability*.{csv,json}`: Batch A main-effects model and its predictions
- `dose_response.csv`: DE by score in Batch B
- `range.csv`: lowest and highest DE
- `replicate_icc.json`: replicate ICC(2,1)
- `regimes_cells.csv / regimes_vs_base.csv`: DE by regime and agreement with the base
- `memory_arms.csv`: each arm vs none
- `factor_by_arm.csv`: factor and belief effects by arm
- `stability_scorecard.csv`: sign and significance of each effect in every stage
- `keyword_counts.csv`: keyword shares in reasoning and lessons
- `tests.json`: out-of-sample, A vs B, cross-model and other test results
- `paths_rule.json`: the rule that extended the fixed personas to paths 10-19
- `cross_model_personas.json`: the 10 balanced personas chosen for Sol
- `figures/`: all figures

## Rebuild everything at $0

The reply cache (`cache/final/`) is committed. With it, every stage replays without API calls. Replay first needs `results/calibration/`, which `calibrate` builds from the licensed TEJ and TWSE files (not in git; see the repository README):

```bash
pip install -e .
calibrate                             # licensed inputs
run-final --stage A --replay          # each stage in config/final.yaml, same way
analyze-final                         # results/final/ and each dataset's analysis/
handoff-docs                          # this README and the prompt design guide
final-viewer                          # the Streamlit app
```

A cache miss during `--replay` stops with exit 4 instead of calling the API.
