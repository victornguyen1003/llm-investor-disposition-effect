# LLM investors and the disposition effect: final run

Can prompts make LLM trading agents show the disposition effect (selling winners more readily than losers), stably and controllably?

## Streamlit app

View the documentation app at [ceteris-paribus.streamlit.app](https://ceteris-paribus.streamlit.app/).

## Replication package

This repository is the replication package for the written report. It is public and can be
downloaded without an account:

- Repository: [https://github.com/victornguyen1003/llm-investor-disposition-effect](https://github.com/victornguyen1003/llm-investor-disposition-effect)
- Download (zip): [https://github.com/victornguyen1003/llm-investor-disposition-effect/archive/refs/heads/main.zip](https://github.com/victornguyen1003/llm-investor-disposition-effect/archive/refs/heads/main.zip)

**What it contains**

| Item                                                                | Where                                                   |
| ------------------------------------------------------------------- | ------------------------------------------------------- |
| All code (simulation, agents, measurement, analysis, app)           | `src/llm_investors/`                                  |
| Experiment design: model, prompts, stages, seeds, budget            | `config/final.yaml`, `docs/final-run-plan.md`       |
| Every LLM reply received (one JSON per request)                     | `cache/final/`                                        |
| Persona table and other non-licensed inputs                         | `data/`                                               |
| Run-level datasets of every stage (decisions, positions, reasoning) | `results/final_<dataset>/`                            |
| All tables and figures in the report                                | `results/final/` (index: `results/final/README.md`) |
| Tests (no API calls)                                                | `tests/`                                              |
| AI use log (basis of the AI use statement)                          | `AI_USE_LOG.md`                                       |

**What it does not contain.** Licensed data is not published, neither raw nor processed: the
TEJ daily stock file, the TWSE investor age table, and the calibration derived from them
(`results/calibration/`). [Data inputs](#data-inputs) lists their sources and the fields used.
With your own copies in place, `calibrate` rebuilds `results/calibration/`; the replay, the
tests, the report assets and the app read only that folder.

**How to reproduce** (after [Install](#install)). Each level is free:

1. **Tables and figures** from the included datasets:
   ```bash
   analyze-final
   review-extras            # fold-over (A+B) estimates, ICC F-based CI, RQ3 targeting example
   cd paper && make assets  # report tables and number macros (needs results/calibration/)
   ```
2. **Datasets and logs** from the cached LLM replies (needs `results/calibration/`), then the tables and figures. `--replay`
   reads only `cache/final/`, never creates an API client, and stops (exit code 4) instead of
   paying if a reply is missing:
   ```bash
   for s in A A_paths10_19 rep1 B goals regimes sol bare B_bare; do
     run-final --stage "$s" --replay || break
   done
   analyze-final
   ```
3. **New LLM calls.** Running a stage without `--replay` needs an `OPENAI_API_KEY` and costs
   money (see [The API key](#the-api-key) and [Budget and gates](#budget-and-gates)). Model
   replies are not deterministic, so new calls give new draws; the cache holds the draws behind
   the report.

Market paths are seeded (`market.market_seed` in `config/final.yaml`; path *k* uses seed + *k*), so prices, personas and prompts are identical on every run.

The report's tables and numbers (`paper/generated/`) are reproduced exactly. The wild cluster
bootstrap p-values in `results/` are seeded but can differ in the third decimal across machines
(floating-point differences decide a few bootstrap draws); no reported number, significance or
classification changes. On macOS, extract the zip with Finder or `ditto -x -k main.zip .`: the
command-line `unzip` garbles the Chinese file names under `paper/submission/`.

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
calibrate                    # only with the licensed files, see Data inputs
pytest                       # no API calls; tests that need results/calibration/ skip without it
```

`analyze-final` and `review-extras` run without `results/calibration/` (`analyze-final` then
skips refreshing the two handoff documents and keeps the committed copies).

## The API key

Paid runs read `OPENAI_API_KEY` from a git-ignored `.env` file at the repository root (or the
environment). It is never logged or cached. Dummy runs, dry runs and `--replay` need no key.

```bash
echo 'OPENAI_API_KEY=sk-...' > .env && chmod 600 .env
```

## Data inputs

| File                                              | What                                                          | In git |
| ------------------------------------------------- | ------------------------------------------------------------- | ------ |
| `data/raw/allcompany_20y.csv`                   | TEJ daily export, 2005-01 to 2026-11 (licensed, about 0.9 GB) | no     |
| `data/investor_statistics.csv`                  | TWSE "Investors with Trading Accounts by Age", 2026/11 (licensed) | no     |
| `data/benchmarks/barber_2007_table3_panelB.csv` | Barber et al. (2007) Table 3 Panel B                          | yes    |
| `data/design/personas_final.csv`                | the 152 personas (64 + 64 balanced, 24 fixed), written by code | yes    |

`calibrate` reads the two licensed files once and writes `results/calibration/` (not in git);
the price generator and the persona builder read only that folder.

**TEJ daily stock data** (`data/raw/allcompany_20y.csv`, path `calibration.tej_path`).
Source: Taiwan Economic Journal (TEJ) database, daily stock prices. Universe: every common stock
on TWSE and TPEx (OTC), listed and delisted, 2005-01 to 2026-11, plus the TAIEX index row
(`CO_ID` = `Y9999-TSE Taiex`). Export as CSV, UTF-8, English headers:

| Field               | Content                                       | Used for                                 |
| ------------------- | --------------------------------------------- | ---------------------------------------- |
| `CO_ID`             | company code and short name                   | stock identifier; TAIEX row              |
| `Date`              | trading date, `YYYYMMDD`                      | monthly aggregation                      |
| `Unadj Close Price` | unadjusted close                              | month-end closes (gain/loss check)       |
| `ROI_D%`            | daily simple return in percent                | monthly returns, volatility, regimes     |
| `Market`            | current market (TSE, OTC, PUB, UNPUB, ...)    | descriptive only (no filter)             |
| `TSE Industry`      | TSE industry classification                   | drops `N.A.` (ETFs, funds) and `W91 TDR` |

`Name`, `YYYY/MM` and `TSE ID` may be present in the export; they are not read.

**TWSE investor age table** (`data/investor_statistics.csv`, path `calibration.tdcc_age_path`).
Source: Taiwan Stock Exchange monthly statistics "Investors with Trading Accounts by Age"
(投資人開戶數年齡分布統計表), edition 2026/11,
<https://www.twse.com.tw/en/statistics/statisticsList?type=02&subType=264>, saved as the CSV
the page offers. Fields: accumulated number of investors with trading accounts, by sex (Male,
Female, Total) and age bracket (0-19, 20-30, 31-40, 41-50, 51-60, 61 and over, Others
(Institutions), Total). `calibrate` uses the Total row to derive the two persona ages.

## Commands, in order

| Step                       | Command                                                                                                                            | Cost |
| -------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- | ---- |
| Calibration                | `calibrate`                                                                                                                      | free |
| Pipeline check             | `run-final --stage <stage> --backend dummy`, then `analyze-final --dummy`                                                      | free |
| Projections for gate G1    | `project-stages` (all stages) or `run-final --stage A --dry-run`                                                               | free |
| A paid stage               | `run-final --stage pilot` (then `A`, `A_paths10_19`, `rep1`, `B`, `goals`, `regimes`, `bare`, `B_bare`, `sol`) | paid |
| Unattended chain           | `scripts/run_chain.sh <stage> ...` with `scripts/auto_update.sh` (analysis, commit, push after each stage)                     | paid |
| Extra-paths rule           | `paths-rule` (plan §5.4b)                                                                                                       | free |
| Rebuild a dataset          | `build-dataset <dataset>`                                                                                                        | free |
| Call statistics of a stage | `stage-stats <dataset>`                                                                                                          | free |
| Analysis                   | `analyze-final` (also writes `results/final/README.md`, `interpretation.md` and `docs/prompt-design-guide-draft.md`)       | free |
| Review extras              | `review-extras` (writes `results/final/foldover.csv`, `rq3_targets.csv`, `review_extras.json`; run after `analyze-final`)  | free |
| Hand-off documents only    | `handoff-docs`                                                                                                                   | free |
| Reply cache                | `cache-stats`                                                                                                                    | free |
| Publish logs for the app   | `publish-logs` (paid stages do it automatically)                                                                                 | free |
| Documentation app          | `final-viewer` (or `streamlit run src/llm_investors/app/streamlit_app.py`)                                                     | free |

Stages and their datasets (`final_<model>_<batch>[_<regime>][_rep<k>][_goals][_pilot][_<suffix>]`)
are in `config/final.yaml`. The fixed personas of the main results are N0 (role sentence only),
N1 (N0 + the habit sentence) and their belief groups NL1-NL5 / NC1-NC5, run in the `*_bare`
stages and merged into their stages by `analyze-final`; C0 (= A00), C1, BL1-BL5 and BC1-BC5 are
a secondary analysis (plan §5.4c). The pilot is never in the results tables. Results:
`results/final/README.md`. Dummy and dry runs add `_dummy` / `_dryrun` and never mix with real data.

## Budget and gates

Every paid stage first simulates path 0 for every persona × arm with dummy replies, measures the
exact prompt sizes and prints a typical projection and an upper bound. It refuses to start if
the typical projection exceeds what is left of its stage limit, and asks before the first call.
It stops at its stage limit (per budget group, `budget.stage_limits`) and at the overall cap
(`budget.cap_usd`), both counted from the `paid_usd` recorded in the shared reply cache. No paid
call starts without Victor's explicit "yes" at gates G1–G3 (plan §3).

Exit codes of `run-final`: 2 fatal API error (`logs/<dataset>/FATAL_ERROR.json`), 3 retry stop
(`RETRY_STOP.json`), 4 replay cache miss, 5 budget stop, 6 more than 1% of runs ended as
`incomplete_stop`. Re-running after any stop replays completed calls at $0.

## Sharing the reply cache

Every completed reply is cached in `cache/final/` (one JSON per request, committed), which is
what makes the replay in [Replication package](#replication-package) free. Commit the cache
after every paid stage (`cache-stats` shows what is not yet committed). One
person runs each paid stage: pull before, commit the cache after.

## Layout

```
src/llm_investors/  agents/ envs/ calibration/ llm/ measure/ analysis/ sim/ app/
config/final.yaml   data/   results/   cache/   logs/ (git-ignored)   published/logs/
```

The written report for the competition is in `paper/` (see `paper/README.md`); `make` in `paper/` exports it to `report.pdf`.

**How `report.pdf` was rendered.** The committed `report.pdf` is the reference copy. It was built
with `make` in `paper/` on macOS 27 with TeX Live 2025 (XeTeX 0.999997, biber 2.20, latexmk 4.86a),
using the macOS system fonts Kaiti TC (STKaiti TC) for Chinese and Times New Roman for Latin text.
All fonts are embedded, so the PDF looks the same on any system. `paper/preamble.tex` falls back to
other fonts when these are missing (the build log line `CJK font:` names the one used); such builds
differ in glyph shapes and line breaks, and may fail where no listed Chinese font is installed.
Results, tables and figures do not depend on fonts.

## License and data use

**Code.** The source code is released under the MIT License (`LICENSE`).

**Our own content.** The report (`paper/`, `report.pdf`), the persona design (`data/design/`),
the simulation datasets and analysis results (`results/`, `published/logs/`) and the cached
model replies (`cache/`) are released under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): reuse is allowed with attribution.
The model replies were generated by OpenAI models (GPT-6 Luna, GPT-6.2 Sol) through the API for
this research; reuse of them is also subject to OpenAI's usage policies.

**Third-party data, not covered by the licenses above.**

| Data | Source and terms |
| ---- | ---------------- |
| TEJ daily stock data (`data/raw/`, not in git) | Taiwan Economic Journal (TEJ) database, used under National Taiwan University's academic subscription. TEJ subscriptions limit use to members of the subscribing institution for teaching and research and do not allow redistribution, so it is not included. Obtain it from TEJ under your own licence. |
| TEJ-derived calibration (`results/calibration/`, not in git) | Statistics computed from the TEJ data and the TWSE table by `calibrate`: per-stock monthly volatilities, an equal-weighted monthly market return series, rolling-window regime statistics, summary moments and the persona ages. Not published because it is derived from licensed data; rebuild it with `calibrate`. |
| Investor age table (`data/investor_statistics.csv`, not in git) | Taiwan Stock Exchange (TWSE) monthly statistics "Investors with Trading Accounts by Age" (投資人開戶數年齡分布統計表), 2026/11, <https://www.twse.com.tw/en/statistics/statisticsList?type=02&subType=264>. Not redistributed; download it from TWSE, subject to the [TWSE terms of use](https://www.twse.com.tw/zh/terms/use.html). |
| Benchmark (`data/benchmarks/`) | PGR and PLR of Taiwanese investors from Barber, Lee, Liu & Odean (2007), *European Financial Management* 13(3), Table 3 Panel B, p. 433. Cite the original paper. |

**Disclaimer.** This repository is academic research prepared for a student competition. The
agents, personas and price paths are simulated; the personas are synthetic combinations of
sentences and describe no real person, and no customer or personal data was used. Nothing here
is investment advice or a recommendation to buy or sell any security. Companies and products
named in the report (for example SinoPac, DAWHO and 大戶投) are cited from public sources; this
project is not affiliated with or endorsed by them, by TEJ, or by OpenAI. The data and code are
provided as is, without warranty.
