# Stability design: replicate run

**Question.** For the same persona on the same price path, does a fresh draw from the model reproduce the disposition effect and the attribute effects?

**Why the existing data cannot answer it.** The main run draws each persona × memory arm × path once, and re-running an identical prompt replays the cached reply. LLM sampling noise and path-to-path variation are therefore confounded. Setting `llm.replicate_id: 1` adds the line `(Session 1.)` to the prompt, so every call becomes a fresh draw on otherwise identical inputs.

## Design A-10

| Item | Setting | Reason |
|---|---|---|
| Personas | All 42 (40 random personas + C0 + C1) | 40 personas are needed to identify the 11 attribute effects |
| Memory | No-memory arm only | Baseline for the attribute effects; no path dependence through memory |
| Paths | Original paths 1–10 (scenario 0–9) | Cell-by-cell comparison with the original draws; only LLM sampling differs |
| Size | 420 runs, 6,300 calls | |
| Cost | Mean $0.90; $1.04 at the 95th-percentile per-call price | From the main run's actual per-call cost |

## Stability metrics and thresholds (fixed before the run)

| Level | Metric | Threshold for "stable" |
|---|---|---|
| Aggregate | Original vs replicate: difference in pooled PGR, PLR, DE (path-bootstrap CI) | 95% CI of the DE difference within ±0.05 |
| Persona | Pearson / Spearman correlation and ICC(2,1) (absolute agreement) of the 42 personas' DE | ICC ≥ 0.75 (Koo & Li 2016, "good") |
| Attribute | d_k on each dataset (no-memory arm, clustered by path): share of the 7 main attributes keeping sign and Holm significance; joint test of replicate × gain × attribute terms in a stacked model | ≥ 6/7 retained; joint test not significant |
| Decision | Share of identical actions in month 1 (identical state in both draws), compared with the 50% agreement rate between different personas | Reported, no threshold |

## Reference values from the existing data ($0, `stability_sizing.py`)

- **Path noise alone.** Two disjoint sets of 10 paths give a median correlation of 0.93 and ICC of 0.90 for the 42 personas' DE (5 paths: 0.88 and 0.82). A replicate reuses the same paths, so with small LLM sampling noise its ICC should be at least about 0.90.
- **Power of the subset.** Re-estimating the original data on the no-memory arm and 10 random paths, on average 86% of the 7 main attributes keep their sign and Holm significance (8 paths: 80%; 12 paths: 90%). Attribute-level stability must therefore be judged against the same subset of the original data, not the full sample.

## Alternative sizes

| Design | Runs | Mean / p95 cost |
|---|---|---|
| A-8: 42 personas × no memory × 8 paths | 336 | $0.72 / $0.84 |
| A-10: 42 personas × no memory × 10 paths | 420 | $0.90 / $1.04 |
| A-12: 42 personas × no memory × 12 paths | 504 | $1.08 / $1.25 |
| B: 42 personas × 3 memory arms × 4 paths | 504 | $1.18 / $1.37 (4 clusters: no cluster-robust inference) |
| C: 20 personas × 3 memory arms × 6 paths | 360 | $0.84 / $0.98 |

## Implementation note

`replicate_id` does not change the output folder name (`variant_name()` in `src/llm_investors/sim/run_study1.py` uses only design, show_pnl and model). Without a change, a replicate run writes into `study1_v3_gpt-6-luna`. Before running: add a `_rep<N>` suffix to the name when `replicate_id` is set, set `agents.architectures: [none]`, pass `--scenarios 10`, and check the `--dry-run` projection.
