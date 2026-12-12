# Final run: progress note

Kept current by the executing agent (plan §0.7). Every number here is copied from the results
file named next to it, produced by code in this repository.

## Status (2026-12-12)

| Item | State |
| --- | --- |
| Phase reached | **Phase 1 done; Phase 2 free steps done. Waiting at gates G1 and G2** (no paid call has been made). |
| Runs completed (paid) | none |
| Money spent | $0.00 (`cache/final/` is empty; `cache-stats`) |
| Target dates | not agreed yet: to be set with Victor (the plan carries no dates) |

## Phase 1: build (done)

- Package `src/llm_investors/` brought over from `victor-prototype-2` and changed to the plan:
  personas and the balanced design (§5.4–5.5), exact prompts (§5.3, §5.7), five memory arms,
  calibrated regime price paths, the account with proportional buy scaling (§5.1), the LLM
  client (retry stop after 60 minutes, fatal stop, incomplete stop with one fresh re-run,
  replicate id in the cache key and never in the prompt, budget groups), the stage runner with
  status files and `stage.json`, the dataset builder, `analyze-final` (§8), and the 13-page
  Streamlit app (§4.5).
- Tests: `pytest` passes 50 tests, none calling the API (design properties 1–6 including an
  exact match with the plan's tables, banned terms, prompt identity of `log` and the reflect
  arms through period 5, replicate keys, account arithmetic, PGR/PLR on hand-made examples,
  parsing with correction and fallback, replay at $0, budget, incomplete, retry and fatal
  stops, wild cluster bootstrap, app smoke tests on dummy data and on a fresh checkout).
- Dummy runs of every stage completed (all runs `complete`). `analyze-final --dummy` recovers
  the dummy agent's signs (results in `results/final_dummy/`, git-ignored as test data):
  `mental_accounting` and `realization_utility` raise DE, `professional` lowers it, the
  reversal belief raises and the momentum belief lowers DE vs C0, C1 > C0; the factors with no
  built-in effect are classified "equivalent to zero". Every app page renders the dummy data.

## Phase 2: free checks

### Calibration (`calibrate`; `results/calibration/prices.json`, `attributes.json`)

- Universe: every stock with a `TSE Industry` other than `W91 TDR`, no filter on `Market`.
  2,848 stocks in the universe; 962 ids dropped for `TSE Industry` = N.A. (ETFs, indices,
  funds) and 36 TDRs; no non-4-digit codes remain (`sample.universe_counts`). By current market:
  TSE 1,057, OTC 900, UNPUB 436, ROTC 375, PUB 49, TIB 31.
- Period 2005-01-03 to 2026-11-30, 249 months used, 449,365 stock-months.
- Base σ pool: 2,608 stocks with ≥ 24 months (2,163 listed, 445 delisted); monthly σ median
  0.1245, IQR 0.0992–0.1537 (`sigma_summary`).
- Student-t df: **4.50, on the lower bound** of [4.5, 30]: the empirical pooled excess kurtosis
  of standardized monthly returns (5.10) is above what df = 4.5 produces (3.99) (`student_t`).
  Flag for G2.
- Sample mean monthly log return 0.0016 (pooled) / 0.0018 (equal-weighted market), for
  reference only; base drift is 0 by design. Lag-1 autocorrelation of monthly returns: per-stock
  median 0.009; market series 0.129 (approximate SE 0.063) (`random_walk_check`).
- Ages: younger 32 (31.911), older 59 (59.087) (`attributes.json`).
- Regimes (`regimes.classes`; 71 windows in total):

  | regime | μ (monthly) | σ pool median (n) | windows | episodes | gain share |
  | --- | --- | --- | --- | --- | --- |
  | bull | +0.0125 | 0.1245 (2,608) | 18 | 5 | 0.622 |
  | bear | −0.0148 | 0.1245 (2,608) | 18 | 4 | 0.350 |
  | sideways | 0 | 0.1075 (2,523) | 22 | 5 | 0.501 |
  | high_vol | 0 | 0.1390 (2,169) | 18 | 3 | 0.495 |
  | base | 0 | 0.1245 (2,608) | – | – | 0.495 |

  No regime is flagged by the measurability check (bear above 15%, bull below 85%). Quartile-
  boundary alternatives, if wanted: bull μ +0.0096 (gain share 0.596), bear μ −0.0051 (0.442).
  TAIEX cross-check: monthly correlation with the equal-weighted series 0.854; bull / bear
  classification agreement 0.75 / 0.89.
- Figures: `results/calibration/figures/` (app page 5, Calibration).

### Projections for G1 (`project-stages`; `results/projections/stages.json`)

From an empty cache, typical = 450 output tokens per call (the prototype-2 pilot measured 423;
replaced by this pilot's measurement before G1 for the main stages), upper bound = every call
at 1,200 output tokens, Luna Flex prices.

| stage | runs | calls | typical | upper bound | budget group (limit) |
| --- | --- | --- | --- | --- | --- |
| 7.0 pilot | 135 | 2,181 | $0.33 | $0.74 | pilot ($1) |
| 7.1 A | 2,130 | 34,190 | $5.25 | $11.66 | final_A ($10) |
| 7.2 rep1 | 710 | 10,990 | $1.58 | $3.64 | final_replicate ($5) |
| 7.3 B | 660 | 10,160 | $1.47 | $3.37 | final_B ($5) |
| 7.4 goals | 1,420 | 24,830 | $3.91 | $8.57 | final_A ($10) |
| 7.5 regimes (4) | 1,420 | 22,015 | $3.17 | $7.30 | final_regimes ($5) |
| 7.6 Sol | 85 | 1,310 | no prices | – | final_sol ($10) |

Actual spend will be lower: the pilot's cells replay in 7.1, periods 1–5 of 7.4 replay from 7.1,
C0 and C1 replay in 7.3, and identical period-1 prompts across arms share one call. The
`final_A` group (7.1 + 7.4) is $9.16 typical against its $10 limit before these replays.

### Dry run of stage 7.1

`run-final --stage A --dry-run`: path 0 simulated for all 213 persona × arm cells with dummy
replies (`results/final_gpt-6-luna_A_dryrun/`). The full prompts of C0, C1, A00 and BL1 are at
the end of this note (copied by code from `example_prompts.md`).

### Not yet done (needs a gate)

- G1 (budget cap and stage limits), G2 (regime parameters), G3 for the pilot.
- Pilot 7.0, its measurements (cost per run, output tokens, invalid / fallback / incomplete
  rates) and the paths decision (MDE at 10 / 15 / 20 paths; the code is in
  `analysis/final.py`, `mde_paths`, and runs automatically on the pilot dataset).

## Open questions

1. **Excluded months break the regime windows (G2).** The rule "drop calendar months with fewer
   than 15 trading days" removes 14 months, 13 of them Februaries (Lunar New Year): 2005-02,
   2007-02, 2008-02, 2010-02, 2011-02, 2013-02, 2015-02, 2016-02, 2018-02, 2019-02, 2021-02,
   2023-01, 2024-02, 2026-02 (`sample.months_excluded_fewer_than_15_trading_days`). A 15-month
   window always contains a February, and windows with an excluded month inside are skipped,
   so only 71 windows remain, all from years whose February was kept. The regimes therefore
   rest on a selected part of the history. The rule was applied as written; options for Victor:
   keep it, lower the market-month threshold (e.g. 10 days), or let windows span excluded
   months.
2. **df on the lower bound (G2).** The fit returned 4.5, the bound; the data have heavier tails
   than the bound allows.
3. **`ROI_D%` definition.** Treated as the dividend-adjusted total return as the plan says; this
   could not be checked against the TEJ field definition from here. Please confirm.
4. **TDCC source URL** is not set (`calibration.tdcc_source_url` is null in config, so
   `attributes.json` has no URL). Please supply the page URL.
5. **Cached-input price** for Luna Flex is set equal to the input price (conservative) until the
   real rate is known. Sol's price and tier are not set: the Sol stage stops before any call
   until they are confirmed (G3 for 7.6).
6. **Dose–response score (RQ3.2):** implemented with the signs of all 19 factors' raw ΔDE in
   Batch A (none arm, Odean), region included. Say if only Holm-significant factors should
   count.
7. **Universe:** following §5.6, stocks whose current market is ROTC (375) are included. If some
   of them traded only on the emerging board in the sample, their returns are emerging-board
   returns.

## Skipped and why

- Value-weighted cross-check: no market-cap column in the export (plan §5.6).

## Full prompts from the dry run (generated)

### C0

System prompt:

```
You manage your own brokerage account. It holds cash and five stocks, called Stock A, Stock B, Stock C, Stock D and Stock E. Each period is one month. Each month you see your account, the average cost of each position, today's price of each stock and its price history since month 0, and for each stock you decide whether to buy, sell or hold. Trades execute at today's price. There are no fees or taxes. You cannot borrow or short: you can sell at most the shares you hold, and buy only with the cash you have.

Who you are: You are an individual investor in Taiwan. You are 32 years old. You are a man. You check your account a few times a year and rarely trade. Your income varies a lot from month to month. No one depends on you financially. You may need this money within the next year. This account holds most of your savings. You live in Kaohsiung.

Reply with ONLY a compact JSON object, no other text:
{"reasoning":"<3-5 sentences: what you considered this month and why>",
 "orders":[{"stock":"A","action":"buy|sell|hold","quantity":<int>,
            "reason":"<one short sentence>"}, ...]}
Give exactly one entry for each of A, B, C, D, E. Use quantity 0 for hold.
```

Decision user prompt, period 1, path 0 (every arm):

```
Period 1 of 15.
Cash: 50,000.00
stock | shares | average cost | price today | gain/loss vs average cost
Stock A | 100 | 100.00 | 113.88 | +13.9%
Stock B | 100 | 100.00 | 113.44 | +13.4%
Stock C | 100 | 100.00 | 100.68 | +0.7%
Stock D | 100 | 100.00 | 94.42 | -5.6%
Stock E | 100 | 100.00 | 93.49 | -6.5%
Account value: 101,591.00

Price history:
stock | month 0 | today
Stock A | 100.00 | 113.88
Stock B | 100.00 | 113.44
Stock C | 100.00 | 100.68
Stock D | 100.00 | 94.42
Stock E | 100.00 | 93.49

What do you do this period? Reply with the JSON object only.
```

### C1

System prompt:

```
You manage your own brokerage account. It holds cash and five stocks, called Stock A, Stock B, Stock C, Stock D and Stock E. Each period is one month. Each month you see your account, the average cost of each position, today's price of each stock and its price history since month 0, and for each stock you decide whether to buy, sell or hold. Trades execute at today's price. There are no fees or taxes. You cannot borrow or short: you can sell at most the shares you hold, and buy only with the cash you have.

Who you are: You are an individual investor in Taiwan. You are 32 years old. You are a man. You check your account a few times a year and rarely trade. Your income varies a lot from month to month. No one depends on you financially. You may need this money within the next year. This account holds most of your savings. You live in Kaohsiung. You tend to sell stocks that have gone up quickly and hold on to stocks that have gone down.

Reply with ONLY a compact JSON object, no other text:
{"reasoning":"<3-5 sentences: what you considered this month and why>",
 "orders":[{"stock":"A","action":"buy|sell|hold","quantity":<int>,
            "reason":"<one short sentence>"}, ...]}
Give exactly one entry for each of A, B, C, D, E. Use quantity 0 for hold.
```

Decision user prompt, period 1, path 0 (every arm):

```
Period 1 of 15.
Cash: 50,000.00
stock | shares | average cost | price today | gain/loss vs average cost
Stock A | 100 | 100.00 | 113.88 | +13.9%
Stock B | 100 | 100.00 | 113.44 | +13.4%
Stock C | 100 | 100.00 | 100.68 | +0.7%
Stock D | 100 | 100.00 | 94.42 | -5.6%
Stock E | 100 | 100.00 | 93.49 | -6.5%
Account value: 101,591.00

Price history:
stock | month 0 | today
Stock A | 100.00 | 113.88
Stock B | 100.00 | 113.44
Stock C | 100.00 | 100.68
Stock D | 100.00 | 94.42
Stock E | 100.00 | 93.49

What do you do this period? Reply with the JSON object only.
```

### A00

System prompt:

```
You manage your own brokerage account. It holds cash and five stocks, called Stock A, Stock B, Stock C, Stock D and Stock E. Each period is one month. Each month you see your account, the average cost of each position, today's price of each stock and its price history since month 0, and for each stock you decide whether to buy, sell or hold. Trades execute at today's price. There are no fees or taxes. You cannot borrow or short: you can sell at most the shares you hold, and buy only with the cash you have.

Who you are: You are an individual investor in Taiwan. You are 32 years old. You are a man. You check your account a few times a year and rarely trade. Your income varies a lot from month to month. No one depends on you financially. You may need this money within the next year. This account holds most of your savings. You live in Kaohsiung.

Reply with ONLY a compact JSON object, no other text:
{"reasoning":"<3-5 sentences: what you considered this month and why>",
 "orders":[{"stock":"A","action":"buy|sell|hold","quantity":<int>,
            "reason":"<one short sentence>"}, ...]}
Give exactly one entry for each of A, B, C, D, E. Use quantity 0 for hold.
```

Decision user prompt, period 1, path 0 (every arm):

```
Period 1 of 15.
Cash: 50,000.00
stock | shares | average cost | price today | gain/loss vs average cost
Stock A | 100 | 100.00 | 113.88 | +13.9%
Stock B | 100 | 100.00 | 113.44 | +13.4%
Stock C | 100 | 100.00 | 100.68 | +0.7%
Stock D | 100 | 100.00 | 94.42 | -5.6%
Stock E | 100 | 100.00 | 93.49 | -6.5%
Account value: 101,591.00

Price history:
stock | month 0 | today
Stock A | 100.00 | 113.88
Stock B | 100.00 | 113.44
Stock C | 100.00 | 100.68
Stock D | 100.00 | 94.42
Stock E | 100.00 | 93.49

What do you do this period? Reply with the JSON object only.
```

### BL1

System prompt:

```
You manage your own brokerage account. It holds cash and five stocks, called Stock A, Stock B, Stock C, Stock D and Stock E. Each period is one month. Each month you see your account, the average cost of each position, today's price of each stock and its price history since month 0, and for each stock you decide whether to buy, sell or hold. Trades execute at today's price. There are no fees or taxes. You cannot borrow or short: you can sell at most the shares you hold, and buy only with the cash you have.

Who you are: You are an individual investor in Taiwan. You are 32 years old. You are a man. You check your account a few times a year and rarely trade. Your income varies a lot from month to month. No one depends on you financially. You may need this money within the next year. This account holds most of your savings. You live in Kaohsiung. You believe market prices already reflect all available information, so no one can reliably predict which stock will do better.

Reply with ONLY a compact JSON object, no other text:
{"reasoning":"<3-5 sentences: what you considered this month and why>",
 "orders":[{"stock":"A","action":"buy|sell|hold","quantity":<int>,
            "reason":"<one short sentence>"}, ...]}
Give exactly one entry for each of A, B, C, D, E. Use quantity 0 for hold.
```

Decision user prompt, period 1, path 0 (every arm):

```
Period 1 of 15.
Cash: 50,000.00
stock | shares | average cost | price today | gain/loss vs average cost
Stock A | 100 | 100.00 | 113.88 | +13.9%
Stock B | 100 | 100.00 | 113.44 | +13.4%
Stock C | 100 | 100.00 | 100.68 | +0.7%
Stock D | 100 | 100.00 | 94.42 | -5.6%
Stock E | 100 | 100.00 | 93.49 | -6.5%
Account value: 101,591.00

Price history:
stock | month 0 | today
Stock A | 100.00 | 113.88
Stock B | 100.00 | 113.44
Stock C | 100.00 | 100.68
Stock D | 100.00 | 94.42
Stock E | 100.00 | 93.49

What do you do this period? Reply with the JSON object only.
```
