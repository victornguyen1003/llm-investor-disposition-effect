# Final run: summary of results

Generated 2026-12-13T15:31:12+00:00 by `analyze-final`. Every number below is read from the file named next to it.

## Body-level material

### RQ1: PGR, PLR and DE by group (Batch A, all arms pooled, Odean counting)

Source: `cells.csv`

| group | arm | PGR | PLR | DE [95% CI] | Ratio |
|---|---|---|---|---|---|
| balanced | none | 0.598 | 0.185 | 0.414 [0.371, 0.455] | 3.24 |
| C0 | none | 0.674 | 0.580 | 0.094 [-0.043, 0.256] | 1.16 |
| C1 | none | 0.644 | 0.557 | 0.087 [-0.083, 0.224] | 1.16 |
| N0 | none | 0.307 | 0.376 | -0.069 [-0.239, 0.068] | 0.82 |
| N1 | none | 0.684 | 0.046 | 0.638 [0.561, 0.717] | 14.91 |
| belief group (C0) | none | 0.626 | 0.575 | 0.052 [-0.059, 0.179] | 1.09 |
| belief group (C1) | none | 0.643 | 0.442 | 0.201 [0.078, 0.324] | 1.45 |
| belief group (N0) | none | 0.452 | 0.215 | 0.237 [0.171, 0.297] | 2.10 |
| belief group (N1) | none | 0.638 | 0.019 | 0.619 [0.561, 0.683] | 33.98 |
| balanced | log | 0.608 | 0.128 | 0.480 [0.452, 0.510] | 4.77 |
| C0 | log | 0.658 | 0.654 | 0.004 [-0.179, 0.173] | 1.01 |
| C1 | log | 0.653 | 0.446 | 0.207 [0.030, 0.356] | 1.46 |
| N0 | log | 0.345 | 0.248 | 0.097 [-0.117, 0.245] | 1.39 |
| N1 | log | 0.741 | 0.019 | 0.723 [0.640, 0.798] | 40.02 |
| belief group (C0) | log | 0.574 | 0.484 | 0.091 [-0.025, 0.199] | 1.19 |
| belief group (C1) | log | 0.629 | 0.298 | 0.331 [0.272, 0.405] | 2.11 |
| belief group (N0) | log | 0.473 | 0.211 | 0.263 [0.188, 0.333] | 2.25 |
| belief group (N1) | log | 0.663 | 0.016 | 0.647 [0.580, 0.707] | 41.18 |
| balanced | reflect | 0.512 | 0.244 | 0.269 [0.223, 0.321] | 2.10 |
| C0 | reflect | 0.658 | 0.681 | -0.023 [-0.166, 0.148] | 0.97 |
| C1 | reflect | 0.579 | 0.556 | 0.024 [-0.100, 0.193] | 1.04 |
| N0 | reflect | 0.330 | 0.290 | 0.040 [-0.202, 0.214] | 1.14 |
| N1 | reflect | 0.505 | 0.231 | 0.273 [0.188, 0.379] | 2.18 |
| belief group (C0) | reflect | 0.587 | 0.596 | -0.008 [-0.115, 0.117] | 0.99 |
| belief group (C1) | reflect | 0.582 | 0.422 | 0.161 [0.084, 0.252] | 1.38 |
| belief group (N0) | reflect | 0.418 | 0.308 | 0.110 [0.021, 0.203] | 1.36 |
| belief group (N1) | reflect | 0.497 | 0.156 | 0.342 [0.261, 0.425] | 3.20 |
| balanced | all | 0.579 | 0.181 | 0.398 [0.363, 0.434] | 3.20 |
| C0 | all | 0.664 | 0.636 | 0.028 [-0.104, 0.168] | 1.04 |
| C1 | all | 0.630 | 0.514 | 0.116 [-0.023, 0.243] | 1.23 |
| N0 | all | 0.326 | 0.306 | 0.020 [-0.166, 0.159] | 1.07 |
| N1 | all | 0.651 | 0.093 | 0.559 [0.489, 0.630] | 7.04 |
| belief group (C0) | all | 0.597 | 0.546 | 0.050 [-0.050, 0.163] | 1.09 |
| belief group (C1) | all | 0.621 | 0.380 | 0.241 [0.169, 0.331] | 1.63 |
| belief group (N0) | all | 0.449 | 0.240 | 0.210 [0.142, 0.277] | 1.87 |
| belief group (N1) | all | 0.608 | 0.052 | 0.555 [0.494, 0.618] | 11.62 |

Qualitative reference (Barber et al. 2007, Table 3 Panel B, p. 433; `tests.json`): individual investors' PGR/PLR ratio 2.63. Levels from monthly simulated data are not comparable with daily field data.

### Manipulation check: DE(C1) − DE(C0) and DE(N1) − DE(N0), paired over paths

Source: `manipulation_check.csv`

- C1 − C0, none: -0.008 [-0.169, 0.190]
- C1 − C0, log: 0.203 [0.000, 0.348]
- C1 − C0, reflect: 0.047 [-0.083, 0.168]
- C1 − C0, all: 0.088 [-0.009, 0.177]
- N1 − N0, none: 0.707 [0.586, 0.862]
- N1 − N0, log: 0.626 [0.434, 0.873]
- N1 − N0, reflect: 0.233 [0.070, 0.483]
- N1 − N0, all: 0.539 [0.409, 0.720]

### RQ1: factor effects (Batch A, arms pooled, Odean)

Source: `factor_effects.csv` (raw ΔDE with path-bootstrap CI; controlled = d_k from the S1 regression, Holm-adjusted p)

| factor | raw ΔDE [95% CI] | ΔPGR | ΔPLR | controlled | Holm p | class |
|---|---|---|---|---|---|---|
| loss_sensitivity | -0.119 [-0.152, -0.084] | -0.087 | 0.032 | -0.144 | 0.004 | significant |
| mental_accounting | 0.257 [0.211, 0.299] | 0.171 | -0.086 | 0.318 | 0.000 | significant |
| regret_aversion | 0.099 [0.067, 0.127] | 0.071 | -0.028 | 0.110 | 0.012 | significant |
| realization_utility | 0.158 [0.121, 0.204] | 0.084 | -0.074 | 0.192 | 0.005 | significant |
| loss_sensitivity_f | 0.009 [-0.013, 0.030] | -0.013 | -0.021 | -0.007 | 1.000 | inconclusive |
| mental_accounting_f | 0.047 [0.017, 0.078] | 0.033 | -0.014 | 0.080 | 0.012 | significant |
| regret_aversion_f | 0.005 [-0.018, 0.029] | 0.006 | 0.000 | 0.015 | 1.000 | equivalent to zero (CI inside the band) |
| realization_utility_f | -0.047 [-0.070, -0.027] | -0.009 | 0.039 | 0.006 | 1.000 | inconclusive |
| financial_literacy | -0.053 [-0.072, -0.033] | -0.080 | -0.028 | -0.081 | 0.004 | significant |
| experience | -0.029 [-0.055, -0.004] | -0.027 | 0.002 | 0.006 | 1.000 | inconclusive |
| professional | -0.077 [-0.097, -0.061] | -0.054 | 0.023 | -0.097 | 0.007 | significant |
| age | -0.005 [-0.019, 0.007] | -0.015 | -0.009 | 0.003 | 1.000 | equivalent to zero (CI inside the band) |
| gender | -0.063 [-0.090, -0.038] | -0.038 | 0.025 | -0.075 | 0.006 | significant |
| trading_activity | 0.023 [-0.015, 0.056] | 0.028 | 0.005 | 0.031 | 1.000 | inconclusive |
| income_stability | 0.022 [-0.001, 0.044] | 0.020 | -0.002 | 0.013 | 1.000 | inconclusive |
| dependents | -0.018 [-0.052, 0.010] | -0.019 | -0.000 | -0.018 | 0.858 | inconclusive |
| horizon | 0.157 [0.109, 0.211] | -0.019 | -0.175 | 0.102 | 0.011 | significant |
| wealth_share | 0.092 [0.064, 0.123] | 0.025 | -0.067 | 0.097 | 0.007 | significant |
| region | -0.015 [-0.030, -0.001] | -0.003 | 0.012 | -0.031 | 0.007 | significant |

### RQ1: belief groups vs their background (BL vs C0, BC vs C1, NL vs N0, NC vs N1)

Source: `beliefs.csv`

| belief | background | arm | ΔDE [95% CI] | ΔPGR | ΔPLR | Holm p |
|---|---|---|---|---|---|---|
| efficient_market | C0 | none | -0.094 [-0.256, 0.043] | 0.326 | 0.420 | 0.732 |
| mispricing | C0 | none | -0.137 [-0.330, 0.048] | 0.022 | 0.159 | 0.732 |
| random_walk | C0 | none | -0.094 [-0.256, 0.043] | 0.326 | 0.420 | 0.732 |
| momentum | C0 | none | -0.461 [-0.690, -0.240] | -0.261 | 0.200 | 0.000 |
| reversal | C0 | none | 0.194 [0.039, 0.346] | -0.121 | -0.315 | 0.052 |
| efficient_market | C0 | log | -0.004 [-0.173, 0.179] | 0.342 | 0.346 | 1.000 |
| mispricing | C0 | log | 0.171 [-0.078, 0.401] | -0.002 | -0.173 | 0.516 |
| random_walk | C0 | log | -0.004 [-0.173, 0.179] | 0.342 | 0.346 | 1.000 |
| momentum | C0 | log | -0.440 [-0.664, -0.208] | -0.246 | 0.195 | 0.000 |
| reversal | C0 | log | 0.308 [0.125, 0.481] | -0.188 | -0.497 | 0.000 |
| efficient_market | C0 | reflect | 0.023 [-0.148, 0.166] | 0.342 | 0.319 | 1.000 |
| mispricing | C0 | reflect | 0.101 [-0.071, 0.274] | -0.071 | -0.172 | 0.702 |
| random_walk | C0 | reflect | 0.023 [-0.148, 0.166] | 0.342 | 0.319 | 1.000 |
| momentum | C0 | reflect | -0.380 [-0.613, -0.157] | -0.261 | 0.119 | 0.000 |
| reversal | C0 | reflect | 0.191 [-0.025, 0.357] | -0.171 | -0.363 | 0.328 |
| efficient_market | C0 | all | -0.028 [-0.168, 0.104] | 0.336 | 0.364 | 1.000 |
| mispricing | C0 | all | 0.051 [-0.109, 0.205] | -0.008 | -0.059 | 1.000 |
| random_walk | C0 | all | -0.028 [-0.168, 0.104] | 0.336 | 0.364 | 1.000 |
| momentum | C0 | all | -0.430 [-0.637, -0.220] | -0.256 | 0.174 | 0.000 |
| reversal | C0 | all | 0.236 [0.112, 0.333] | -0.163 | -0.399 | 0.000 |
| efficient_market | C1 | none | -0.007 [-0.161, 0.144] | 0.356 | 0.363 | 1.000 |
| mispricing | C1 | none | 0.136 [0.036, 0.243] | -0.074 | -0.210 | 0.032 |
| random_walk | C1 | none | -0.063 [-0.179, 0.090] | 0.275 | 0.338 | 1.000 |
| momentum | C1 | none | -0.022 [-0.221, 0.161] | -0.089 | -0.067 | 1.000 |
| reversal | C1 | none | 0.323 [0.174, 0.466] | -0.009 | -0.332 | 0.000 |
| efficient_market | C1 | log | -0.211 [-0.423, 0.009] | 0.195 | 0.406 | 0.132 |
| mispricing | C1 | log | 0.164 [0.031, 0.303] | -0.081 | -0.245 | 0.064 |
| random_walk | C1 | log | -0.116 [-0.254, 0.076] | 0.320 | 0.436 | 0.214 |
| momentum | C1 | log | 0.113 [0.003, 0.220] | -0.088 | -0.201 | 0.132 |
| reversal | C1 | log | 0.274 [0.145, 0.454] | -0.052 | -0.326 | 0.000 |
| efficient_market | C1 | reflect | -0.008 [-0.213, 0.136] | 0.330 | 0.338 | 0.940 |
| mispricing | C1 | reflect | 0.173 [0.078, 0.284] | -0.073 | -0.246 | 0.012 |
| random_walk | C1 | reflect | 0.062 [-0.115, 0.205] | 0.395 | 0.333 | 0.940 |
| momentum | C1 | reflect | 0.120 [-0.031, 0.240] | -0.114 | -0.234 | 0.318 |
| reversal | C1 | reflect | 0.294 [0.095, 0.522] | -0.037 | -0.332 | 0.010 |
| efficient_market | C1 | all | -0.091 [-0.214, 0.038] | 0.283 | 0.374 | 0.384 |
| mispricing | C1 | all | 0.159 [0.110, 0.229] | -0.072 | -0.231 | 0.000 |
| random_walk | C1 | all | -0.049 [-0.160, 0.085] | 0.326 | 0.375 | 0.456 |
| momentum | C1 | all | 0.079 [-0.023, 0.186] | -0.099 | -0.178 | 0.384 |
| reversal | C1 | all | 0.298 [0.173, 0.449] | -0.034 | -0.332 | 0.000 |
| efficient_market | N0 | none | 0.819 [0.616, 1.221] | 0.443 | -0.376 | 0.000 |
| mispricing | N0 | none | 0.348 [0.216, 0.503] | 0.088 | -0.259 | 0.000 |
| random_walk | N0 | none | 0.069 [-0.074, 0.201] | 0.693 | 0.624 | 0.365 |
| momentum | N0 | none | -0.611 [-0.731, -0.448] | -0.048 | 0.562 | 0.000 |
| reversal | N0 | none | 0.617 [0.482, 0.788] | 0.245 | -0.372 | 0.000 |
| efficient_market | N0 | log | 0.403 [0.131, 0.705] | 0.155 | -0.248 | 0.000 |
| mispricing | N0 | log | 0.255 [0.123, 0.453] | 0.053 | -0.202 | 0.000 |
| random_walk | N0 | log | 0.236 [0.090, 0.435] | -0.012 | -0.248 | 0.000 |
| momentum | N0 | log | -0.768 [-0.928, -0.569] | -0.062 | 0.706 | 0.000 |
| reversal | N0 | log | 0.492 [0.319, 0.712] | 0.256 | -0.236 | 0.000 |
| efficient_market | N0 | reflect | 0.293 [0.108, 0.487] | 0.003 | -0.290 | 0.000 |
| mispricing | N0 | reflect | 0.130 [-0.076, 0.398] | 0.003 | -0.127 | 0.212 |
| random_walk | N0 | reflect | 0.293 [0.129, 0.530] | 0.003 | -0.290 | 0.000 |
| momentum | N0 | reflect | -0.700 [-0.885, -0.446] | -0.033 | 0.668 | 0.000 |
| reversal | N0 | reflect | 0.392 [0.260, 0.584] | 0.173 | -0.219 | 0.000 |
| efficient_market | N0 | all | 0.518 [0.272, 1.077] | 0.212 | -0.306 | 0.000 |
| mispricing | N0 | all | 0.267 [0.154, 0.424] | 0.061 | -0.205 | 0.000 |
| random_walk | N0 | all | 0.051 [-0.139, 0.456] | 0.174 | 0.123 | 0.587 |
| momentum | N0 | all | -0.689 [-0.826, -0.501] | -0.045 | 0.644 | 0.000 |
| reversal | N0 | all | 0.505 [0.381, 0.679] | 0.226 | -0.279 | 0.000 |
| efficient_market | N1 | none | 0.086 [-0.020, 0.203] | 0.040 | -0.046 | 0.515 |
| mispricing | N1 | none | 0.015 [-0.080, 0.108] | -0.025 | -0.040 | 1.000 |
| random_walk | N1 | none | 0.024 [-0.081, 0.129] | -0.001 | -0.025 | 1.000 |
| momentum | N1 | none | -0.060 [-0.171, 0.054] | -0.058 | 0.001 | 0.912 |
| reversal | N1 | none | -0.053 [-0.104, 0.009] | -0.091 | -0.038 | 0.515 |
| efficient_market | N1 | log | 0.014 [-0.062, 0.057] | -0.004 | -0.019 | 0.681 |
| mispricing | N1 | log | -0.081 [-0.130, -0.036] | -0.096 | -0.015 | 0.000 |
| random_walk | N1 | log | 0.061 [-0.025, 0.137] | 0.050 | -0.011 | 0.240 |
| momentum | N1 | log | -0.129 [-0.204, -0.052] | -0.096 | 0.033 | 0.006 |
| reversal | N1 | log | -0.101 [-0.135, -0.062] | -0.120 | -0.019 | 0.000 |
| efficient_market | N1 | reflect | 0.335 [0.243, 0.438] | 0.103 | -0.231 | 0.000 |
| mispricing | N1 | reflect | 0.251 [0.151, 0.345] | 0.036 | -0.215 | 0.000 |
| random_walk | N1 | reflect | 0.451 [0.362, 0.556] | 0.219 | -0.231 | 0.000 |
| momentum | N1 | reflect | -0.208 [-0.357, -0.074] | -0.090 | 0.118 | 0.008 |
| reversal | N1 | reflect | 0.017 [-0.136, 0.145] | -0.059 | -0.076 | 0.834 |
| efficient_market | N1 | all | 0.135 [0.062, 0.197] | 0.042 | -0.093 | 0.000 |
| mispricing | N1 | all | 0.064 [0.020, 0.120] | -0.022 | -0.086 | 0.008 |
| random_walk | N1 | all | 0.166 [0.096, 0.251] | 0.083 | -0.083 | 0.000 |
| momentum | N1 | all | -0.114 [-0.188, -0.050] | -0.079 | 0.035 | 0.000 |
| reversal | N1 | all | -0.058 [-0.113, -0.005] | -0.098 | -0.039 | 0.034 |

### RQ3: out-of-sample prediction (Batch A model → Batch B)

Source: `tests.json` → rq3_out_of_sample. Slope 0.84 [0.768, 0.885], R² 0.66 [0.545, 0.669], 64 Batch B personas.

### RQ2: replicate

Source: `replicate_icc.json`. ICC(2,1) 0.97 [0.896, 0.963] (threshold 0.75: pass); Pearson r 0.96.

### RQ2: Batch A vs Batch B (none arm)

Source: `tests.json` → rq2_a_vs_b. Sign agreement 15 of 19; Pearson 0.93; Lin's CCC 0.90; significant in both: loss_sensitivity, mental_accounting, regret_aversion, realization_utility, financial_literacy, professional, region.

### Regression robustness (summary count)

Source: `robustness_summary.csv`. Specifications (of 13 for factors, 11 for beliefs) in which the effect has the S1 sign and is Holm-significant at 5%:

- belief efficient_market: 1 of 11 (estimates -0.003 to 0.116)
- belief mispricing: 0 of 11 (estimates -0.137 to 0.146)
- belief momentum: 7 of 11 (estimates -0.449 to -0.296)
- belief random_walk: 1 of 11 (estimates -0.027 to 0.088)
- belief reversal: 9 of 11 (estimates 0.201 to 0.312)
- belief_c1 efficient_market: 0 of 11 (estimates -0.157 to 0.060)
- belief_c1 mispricing: 8 of 11 (estimates 0.105 to 0.185)
- belief_c1 momentum: 0 of 11 (estimates 0.013 to 0.134)
- belief_c1 random_walk: 0 of 11 (estimates -0.046 to 0.128)
- belief_c1 reversal: 10 of 11 (estimates 0.306 to 0.373)
- belief_n0 efficient_market: 4 of 11 (estimates 0.121 to 0.614)
- belief_n0 mispricing: 8 of 11 (estimates 0.080 to 0.290)
- belief_n0 momentum: 11 of 11 (estimates -0.692 to -0.381)
- belief_n0 random_walk: 0 of 11 (estimates -0.183 to 0.385)
- belief_n0 reversal: 11 of 11 (estimates 0.463 to 0.671)
- belief_n1 efficient_market: 6 of 11 (estimates -0.028 to 0.332)
- belief_n1 mispricing: 1 of 11 (estimates -0.118 to 0.225)
- belief_n1 momentum: 10 of 11 (estimates -0.211 to -0.061)
- belief_n1 random_walk: 8 of 11 (estimates 0.062 to 0.463)
- belief_n1 reversal: 0 of 11 (estimates -0.084 to -0.008)
- factor age: 0 of 13 (estimates 0.001 to 0.011)
- factor dependents: 0 of 13 (estimates -0.038 to 0.030)
- factor experience: 0 of 13 (estimates -0.018 to 0.037)
- factor financial_literacy: 12 of 13 (estimates -0.102 to -0.046)
- factor gender: 10 of 13 (estimates -0.095 to -0.052)
- factor horizon: 6 of 13 (estimates 0.033 to 0.159)
- factor income_stability: 0 of 13 (estimates 0.001 to 0.032)
- factor loss_sensitivity: 13 of 13 (estimates -0.192 to -0.093)
- factor loss_sensitivity_f: 0 of 13 (estimates -0.014 to 0.006)
- factor mental_accounting: 13 of 13 (estimates 0.245 to 0.351)
- factor mental_accounting_f: 9 of 13 (estimates 0.049 to 0.097)
- factor professional: 12 of 13 (estimates -0.117 to -0.073)
- factor realization_utility: 13 of 13 (estimates 0.175 to 0.213)
- factor realization_utility_f: 0 of 13 (estimates -0.015 to 0.010)
- factor region: 8 of 13 (estimates -0.063 to 0.002)
- factor regret_aversion: 12 of 13 (estimates 0.032 to 0.143)
- factor regret_aversion_f: 0 of 13 (estimates -0.028 to 0.036)
- factor trading_activity: 0 of 13 (estimates 0.007 to 0.065)
- factor wealth_share: 12 of 13 (estimates 0.060 to 0.123)

## Appendix material (full tables)

- `robustness_specs.csv`: every coefficient in every specification
- `regression_factor.csv`, `regression_belief.csv`: S1 pooled and per arm, Odean and Barber rows
- `wording_test.csv`, `share_positive.csv`, `missing_de.csv`, `memory_arms.csv`, `factor_by_arm.csv`, `dose_response.csv`, `range.csv`, `regimes_cells.csv`, `regimes_vs_base.csv`, `stability_scorecard.csv`, `controllability.csv`, `keyword_counts.csv`
- `figures/`
