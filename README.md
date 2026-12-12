# LLM investors and the disposition effect: final run

Can prompts make LLM trading agents show the disposition effect (selling winners more readily
than losers), stably and controllably? The full specification is
[docs/final-run-plan.md](docs/final-run-plan.md); progress, spend and open questions are in
[docs/final-run-progress.md](docs/final-run-progress.md).

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -e .
pytest                       # no API calls
```

## The API key

Paid runs read `OPENAI_API_KEY` from a git-ignored `.env` file at the repository root (or the
environment). It is never logged or cached. Dummy runs, dry runs and `--replay` need no key.

```bash
echo 'OPENAI_API_KEY=sk-...' > .env && chmod 600 .env
```

## Data inputs

| File | What | In git |
| --- | --- | --- |
| `data/raw/allcompany_20y.csv` | TEJ daily export, 2005-01 to 2026-11 (licensed, about 0.9 GB) | no |
| `data/investor_statistics.csv` | TDCC "Investors with Trading Accounts by Age", 2026/11 | yes |
| `data/benchmarks/barber_2007_table3_panelB.csv` | Barber et al. (2007) Table 3 Panel B | yes |
| `data/design/personas_final.csv` | the 135 personas, written by code | yes |

`calibrate` reads the raw files once and writes `results/calibration/` (committed); the price
generator and the persona builder read only those JSON files.

## Commands, in order

| Step | Command | Cost |
| --- | --- | --- |
| Calibration | `calibrate` | free |
| Pipeline check | `run-final --stage <stage> --backend dummy`, then `analyze-final --dummy` | free |
| Projections for gate G1 | `project-stages` (all stages) or `run-final --stage A --dry-run` | free |
| A paid stage | `run-final --stage pilot` (then `A`, `rep1`, `B`, `goals`, `regimes`, `sol`) | paid |
| Rebuild a dataset | `build-dataset <dataset>` | free |
| Call statistics of a stage | `stage-stats <dataset>` | free |
| Analysis | `analyze-final` | free |
| Reply cache | `cache-stats` | free |
| Publish logs for the app | `publish-logs` (paid stages do it automatically) | free |
| Documentation app | `final-viewer` (or `streamlit run src/llm_investors/app/streamlit_app.py`) | free |

Stages and their datasets (`final_<model>_<batch>[_<regime>][_rep<k>][_goals][_pilot]`) are in
`config/final.yaml`. Dummy and dry runs add `_dummy` / `_dryrun` and never mix with real data.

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

## Replay at $0

Every completed reply is cached in `cache/final/` (one JSON per request, committed). Anyone can
rebuild every log, dataset and result without a key:

```bash
run-final --stage A --replay && analyze-final
```

`--replay` never creates an API client; a missing reply stops the replay instead of paying.
Commit the cache after every paid stage (`cache-stats` shows what is not yet committed). One
person runs each paid stage: pull before, commit the cache after.

## Layout

```
src/llm_investors/  agents/ envs/ calibration/ llm/ measure/ analysis/ sim/ app/
config/final.yaml   data/   results/   cache/   logs/ (git-ignored)   published/logs/
```
