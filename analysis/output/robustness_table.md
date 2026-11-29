# Sign and significance of the main results across specifications

Data: `results/study1_v3_gpt-6-luna/decisions.csv` (40 personas x 3 memory arms x 20 price paths; regression sample 41,583 rows). Model: LPM; each coefficient is an effect on DE (PGR - PLR).

Cells: coefficient + stars for the unadjusted p-value (* <0.05, ** <0.01, *** <0.001); **✓** = for attribute terms, Holm-adjusted p < 0.05 across the 11 d_k; for b and the memory terms, unadjusted p < 0.05.

## Specifications

- **S1** Main: clustered by path
- **S2** Two-way clustered by path and persona
- **S3** Matched-set clustering (persona x path)
- **S4** Without ret
- **S5** Excluding period 15
- **S6** Without ret and excluding period 15
- **S7** Excluding duplicate persona P39
- **S8** Logit (average marginal interaction effect), clustered by path
- **S9** S1 with wild cluster bootstrap p-values (Webb, B = 9999)
- **S10** Interaction model: d_k in the no-memory arm
- **S11** Interaction model: d_k in the trade-log arm
- **S12** Interaction model: d_k in the reflection arm
- **S13** Interaction model: d_k averaged over the three arms

## Results

| Term | S1 | S2 | S3 | S4 | S5 | S6 | S7 | S8 | S9 | S10 | S11 | S12 | S13 | Same sign / same sign and significant |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| b (baseline DE) | +0.08 | +0.08 | +0.08*✓ | +0.30***✓ | +0.08 | +0.31***✓ | +0.08 | +0.29***✓ | +0.08 | — | — | — | — | 9/9, 4/9 |
| Loss sensitivity | -0.04**✓ | -0.04* | -0.04* | -0.05***✓ | -0.04**✓ | -0.04***✓ | -0.04**✓ | -0.07***✓ | -0.04**✓ | -0.02 | -0.05**✓ | -0.05***✓ | -0.04**✓ | 13/13, 10/13 |
| Mental accounting | +0.26***✓ | +0.26***✓ | +0.26***✓ | +0.20***✓ | +0.27***✓ | +0.21***✓ | +0.27***✓ | +0.27***✓ | +0.26***✓ | +0.29***✓ | +0.29***✓ | +0.18***✓ | +0.25***✓ | 13/13, 13/13 |
| Regret aversion | +0.12***✓ | +0.12***✓ | +0.12***✓ | +0.10***✓ | +0.12***✓ | +0.09***✓ | +0.11***✓ | +0.14***✓ | +0.12***✓ | +0.17***✓ | +0.16***✓ | +0.02 | +0.11***✓ | 13/13, 12/13 |
| Realization utility | +0.22***✓ | +0.22***✓ | +0.22***✓ | +0.15***✓ | +0.22***✓ | +0.14***✓ | +0.22***✓ | +0.31***✓ | +0.22***✓ | +0.25***✓ | +0.26***✓ | +0.17***✓ | +0.23***✓ | 13/13, 13/13 |
| Financial literacy | -0.08***✓ | -0.08**✓ | -0.08***✓ | -0.07***✓ | -0.08***✓ | -0.07***✓ | -0.08***✓ | -0.07**✓ | -0.08***✓ | -0.09***✓ | -0.08***✓ | -0.04 | -0.07***✓ | 13/13, 12/13 |
| Experience (20 yrs) | +0.00 | +0.00 | +0.00 | -0.03 | +0.00 | -0.03 | +0.00 | +0.01 | +0.00 | -0.00 | +0.00 | +0.02 | +0.01 | 10/13, 0/13 |
| Professional manager | -0.19***✓ | -0.19***✓ | -0.19***✓ | -0.16***✓ | -0.18***✓ | -0.16***✓ | -0.18***✓ | -0.17***✓ | -0.19***✓ | -0.22***✓ | -0.17***✓ | -0.17***✓ | -0.19***✓ | 13/13, 13/13 |
| Age (59) | -0.03* | -0.03 | -0.03* | -0.01 | -0.03* | -0.01 | -0.04**✓ | -0.02 | -0.03* | -0.06***✓ | -0.03* | +0.01 | -0.03 | 12/13, 2/13 |
| Gender (female) | -0.02* | -0.02 | -0.02 | -0.01 | -0.03* | -0.01 | -0.02* | -0.07***✓ | -0.02* | +0.00 | -0.04* | -0.03 | -0.02 | 12/13, 1/13 |
| Market knowledge (prices random) | +0.23***✓ | +0.23***✓ | +0.23***✓ | +0.24***✓ | +0.22***✓ | +0.23***✓ | +0.23***✓ | +0.31***✓ | +0.23***✓ | +0.23***✓ | +0.12***✓ | +0.37***✓ | +0.24***✓ | 13/13, 13/13 |
| Trading activity (active) | +0.07***✓ | +0.07**✓ | +0.07***✓ | +0.05**✓ | +0.07***✓ | +0.05**✓ | +0.06***✓ | +0.04**✓ | +0.07***✓ | +0.05* | +0.11***✓ | +0.04 | +0.07***✓ | 13/13, 11/13 |
| Memory: trade log | +0.05***✓ | +0.05*✓ | +0.05***✓ | +0.04***✓ | +0.05***✓ | +0.04***✓ | +0.05***✓ | +0.07***✓ | +0.05***✓ | — | — | — | +0.03**✓ | 10/10, 10/10 |
| Memory: reflection | -0.13***✓ | -0.13***✓ | -0.13***✓ | -0.13***✓ | -0.12***✓ | -0.12***✓ | -0.12***✓ | -0.13***✓ | -0.13***✓ | — | — | — | -0.09***✓ | 10/10, 10/10 |

## Joint tests (F; denominator df = clusters - 1)

| Specification | Clusters | RQ1: all 11 d_k = 0, p | RQ3: f_log = f_reflect = 0, p |
|---|---|---|---|
| S1 Main: clustered by path | 20 | 5.0e-12 | 2.2e-11 |
| S2 Two-way clustered by path and persona | 20 | 2.7e-09 | 6.8e-05 |
| S3 Matched-set clustering (persona x path) | 717 | 5.9e-116 | 1.8e-48 |
| S4 Without ret | 20 | 3.1e-09 | 3.9e-10 |
| S5 Excluding period 15 | 20 | 7.4e-12 | 1.8e-10 |
| S6 Without ret and excluding period 15 | 20 | 1.2e-08 | 1.1e-09 |
| S7 Excluding duplicate persona P39 | 20 | 5.8e-12 | 6.3e-11 |
| S8 Logit (average marginal interaction effect), clustered by path | 20 | 2.0e-11 | 2.8e-08 |

## Do attribute effects differ by memory arm? (interaction model)

- d_k equal in the trade-log and no-memory arms (11 restrictions): F = 20.83, p = 2.7e-08
- d_k equal in the reflection and no-memory arms (11 restrictions): F = 29.08, p = 1.5e-09
- All 22 restrictions jointly are not testable: with 20 path clusters the clustered covariance matrix has rank at most 19, so a Wald test of more than 19 restrictions is not defined (the computed F = 2.18e+13 is an artefact).
