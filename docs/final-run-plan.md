# Final run: specification and execution plan

**Status:** plan, written 2026-12-10 on branch `final-run`. Revised 2026-12-12: the belief
statements moved out of the balanced design into a separate belief group (§5.4, §5.5); final check: TEJ export (§5.6), 7.4 as its own dataset, rules for undefined DE, incomplete runs, retries and concurrency.
Amended 2026-12-12 at Victor's request: a second belief group on the C1 background (BC1–BC5,
§5.4a), a $50 cap with stage limits covering each worst case (§9a), and a 10-trading-day
market-month threshold (§5.6a).

This document is the complete specification for the final experiment. Build whatever the
repository is missing; any code that already exists must be brought in line with this document.
Where code and this document disagree, this document wins.

---

## 0. Rules for the executing agent (read first)

1. **Scope.** Work only on the `final-run` branch.
2. **Numbers come from code.** Every number in a doc, table, figure or summary must be produced
   by code in this repository and traceable to a file under `results/`. Never type a result in
   by hand, never copy one from notes, and never estimate one from reading text. If a number has no code and output behind it, leave it out.
3. **No mechanism claims.** The agents' written reasons are supporting evidence only. Write
   "personas given X sell fewer losers", never "X works because the agent believes Y".
4. **Settled decisions are not reopened** (§2). If something here looks wrong, write it under
   "Open questions" in the progress note and carry on with the rest.
5. **Gates** (§3, marked 🛑) need an explicit "yes" from Victor in the conversation. No paid
   API call starts without one.
6. **Log your work.** Add one row per session to `AI_USE_LOG.md` (date, tool, files, what was
   done, whether paid API calls were made). The competition requires an AI-use statement.
7. **Progress note.** Keep `docs/final-run-progress.md` current: phase reached, runs completed,
   money spent, open questions, anything skipped and why, and the target date for each
   remaining phase as agreed with Victor (this plan carries no dates).
8. **Commits.** Commit at the end of each phase and after every paid stage (results and reply
   cache included). Push only when Victor says so.

---

## 1. Goal and priorities

Study whether prompts can make LLM trading agents show the **disposition effect (DE)**: selling
winners more readily than losers. Produce the final dataset and the analysis tables for the
competition report, organised by three research questions:

| RQ  | Name            | Question                                                                                                                                 |
| --- | --------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| RQ1 | Reproducibility | Which prompts make an LLM agent show the disposition effect?                                                                             |
| RQ2 | Stability       | Do those prompts reproduce it stably across replicate runs, new persona combinations, new price paths, market regimes and another model? |
| RQ3 | Controllability | Can adjusting the prompt raise or lower the strength of the DE systematically?                                                           |

Memory (none / log / reflect) and the reflection goal are **experimental variables inside
RQ1–3**, not a separate question. A second deliverable, a **Prompt Design Guide** for the
partner bank, is built from the same tables.

If time or money runs short, run the stages in this order and drop from the bottom:
**Batch A core → replicate → Batch B → reflection goals → regimes → cross-model**.

---

## 2. Fixed design decisions (do not reopen)

- **Reference point:** a position is at a gain if today's price > its **average purchase cost**,
  at a loss if below; equal is neither. Every agent sees its average cost.
- **One period = one month.** 15 periods.
- **PGR / PLR / DE are reported two ways:** Odean (1998) counting, using only months in which
  the agent sold something (headline), and Barber et al. (2007) counting, using all months with
  a position. Both in every main table.
- **Standard errors are clustered by price path.**
- **Statistical robustness:** a fixed set of 13 specifications (§8.2), rerun on the final
  dataset and reported in the appendix. No specifications beyond these 13; further effort
  goes to behavioural stability (RQ2).
- **Identification comes from the design:** the researcher assigns the prompts; every persona
  in a batch trades on the same price paths; the difference in DE between groups is the effect
  of the prompt.
- **Controls:** C0 (no persona attributes, a neutral baseline) and C1 (C0 plus a sentence that
  describes the disposition effect: a positive control / manipulation check, not a finding).
- **Model:** `gpt-6-luna` on the Flex tier for all main runs; `gpt-6.2-sol` only for the small
  cross-model check. No fine-tuning, no few-shot examples, no hiding of labels.
- **Preference wording:** each preference has an *original* sentence and a *feelings-only*
  sentence (describes the feeling, gives no trading rule). Both are factors in the design; the
  feelings-only version is the main test of the "the model just complies" critique.
- **Five belief statements:** efficient market, mispricing vs fundamentals, random walk,
  momentum, reversal. They are tested in a separate **belief group**: five fixed personas, each
  C0 plus one belief sentence, compared with C0 on the same paths and arms. Beliefs are not
  part of the balanced design.
- **Three reflection goals:** free (summarise experience), performance (improve future
  returns), persona (reflect as the person described).
- **Balanced persona design:** the 19 binary factors only, in a 64-run two-level fractional
  factorial (resolution IV), plus a second, disjoint 64-persona batch for stability.
- **Out of scope:** hand-labelling of reasons, inter-rater agreement statistics, an LLM
  classifier for reasons, regression specifications beyond the 13 in §8.2, daily data, precise
  calibration to any published DE level. Barber et al. (2007) is a **qualitative** benchmark
  (direction and PGR/PLR ratio only); levels from monthly simulated data are not comparable
  with levels from daily field data.

---

## 3. Gates (🛑 stop and ask Victor)

| Gate         | Before          | Ask for                                                                                                     |
| ------------ | --------------- | ----------------------------------------------------------------------------------------------------------- |
| **G1** | Any paid call   | Budget cap and stage limits (§9) approved, with the dry-run projections shown.                             |
| **G2** | Any paid call   | The regime parameters derived by `calibrate` (§5.2, §5.6) approved, with the measurability check shown. |
| **G3** | Each paid stage | The stage's projected cost is under its limit; confirm the launch. One paid stage at a time.                |

---

## 4. Software requirements

**Start from `victor-prototype-2`.** That branch already has a working `src/llm_investors/`
(calibration, agents, LLM client with cache and cost tracking, measurement, analysis, app).
Bring its modules over where they fit and change them to match this document; do not rewrite
working code from scratch.

Python package (suggested name `llm_investors`, `src/` layout, installable with
`pip install -e .`), console commands, YAML config in `config/final.yaml`, and `pytest` tests
that make no API calls. Suggested modules:

```
src/llm_investors/
  agents/      personas + balanced design, prompts, memory, reply parsing, Agent
  envs/        price paths (calibrated, regimes), account, state block
  calibration/ TEJ loader, σ pool and Student-t fit, TDCC age levels
  llm/         OpenAI client, disk cache, cost tracker (cap + stage limits)
  measure/     PGR/PLR counting, dataset builder
  analysis/    final analysis (§8), clustered OLS, bootstrap
  sim/         run command, dry-run projection, replay, cache stats
  app/         Streamlit documentation app (§4.5)
config/final.yaml
data/          inputs (raw TEJ git-ignored)
results/       calibration + one folder per dataset + results/final/
logs/          run logs (git-ignored)
cache/         reply cache (committed)
```

Commands (names are suggestions): `calibrate`, `run-final` (run a stage), `build-dataset`,
`analyze-final`, `cache-stats`, `final-viewer` (start the Streamlit app). Every paid command supports `--dry-run` (build prompts, project
cost, no API call), `--backend dummy` (rule-based agents, no API) and `--replay` (cache only,
guaranteed $0).

### 4.1 LLM client

- OpenAI Responses API; `reasoning.effort: low`; `max_output_tokens: 1200` (includes reasoning
  tokens); JSON mode (`text.format = json_object`; every user message must contain the word
  "JSON"); timeout 900 s; Flex tier for Luna; Sol on the standard tier (Flex was rejected for it
  in testing; re-check).
- API key from a git-ignored `.env` (`OPENAI_API_KEY=...`) or the environment; never logged or
  cached. Dummy, dry-run and replay modes need no key.
- **Retry with backoff** (exponential, capped at 5 minutes between attempts): timeouts (408,
  504, 522, 524), rate limits (429 that is not a quota error), 503 / Flex capacity, gateway
  errors (502, 520, 521, 523). If one request is still failing after 60 minutes of retries,
  the stage stops cleanly with status `retry_stop` (exit code 3, `logs/<dataset>/RETRY_STOP.json`
  naming the error). Re-running resumes; completed calls replay at $0.
- **Concurrency:** `concurrency` in `config/final.yaml`, default 8 requests in flight. After the
  pilot it may be raised if the 429 rate is below 1% of calls; record the value used per stage
  in `stage.json`.
- **Fatal, stop every run at once:** quota, billing or spend-limit errors and any other API
  error. Write `logs/<dataset>/FATAL_ERROR.json`; exit code 2. Re-running after the fix replays
  completed calls at $0.
- **Incomplete replies** (output cap hit) are retried and charged, never parsed; after 5 in a
  row for one request, that run stops with status `incomplete_stop`. Such a run is re-run once
  (incomplete replies are not cached, so this draws afresh). If it stops again, it is excluded
  from the analysis (none of its periods are used), listed in the progress note and kept in
  `runs` with its status. If more than 1% of a stage's runs end as `incomplete_stop`, stop and
  report before analysing.
- **Invalid replies** (§5.3 validation) get one correction message, then the agent holds every
  stock that period and a `fallback` event is logged. Never fill in a missing stock silently.

### 4.2 Reply cache and replay

- One JSON file per request under `cache/<study>/<2 hex>/<sha256>.json`; the key is a hash of
  (backend, model, reasoning effort, max tokens, JSON mode, system prompt, messages, and the
  **replicate id** when set). Writes are atomic (temp file, fsync, rename). Identical concurrent
  requests make one paid call. A corrupt cache file stops the study instead of paying again.
- Each cached reply records `paid_usd`. The budget cap applies to the total in the cache, so
  all collaborators share one budget. Commit the cache after every paid stage.
- Consequences used by this plan: re-running a grid with extra arms or personas only pays for
  the new cells; arms whose prompts are identical for the first months share those replies.
- Never put timestamps, run ids or anything random into a prompt.

### 4.3 Budget enforcement

Before its first call, every paid stage simulates path 0 for every persona × arm with dummy
replies, measures the exact prompt sizes, scales to the stage, and prints a typical projection
(expected output tokens per call, updated from the pilot) and an upper bound (every call at the
output cap). It refuses to start if the typical projection exceeds the stage limit, then asks for
confirmation. During the run it stops at the stage limit and at the overall cap.

### 4.4 Logging

One `.jsonl` file per run (`logs/<dataset>/run_<arm>_<persona>_s<path>.jsonl`), flushed per
event: `run_start` (persona id, factor levels, belief, persona text, arm, path, regime, prices),
`llm_call` (prompt, raw reply, parsed output, validity, tokens, cost, cached or not),
`fallback`, `order_rejected`, `trade`, `reflection` (lessons), `period_end` (holdings, orders,
position observations, reasoning), `incomplete_stop`, `fatal_api_error`, `retry_stop`, `budget_stop`,
`run_end` (status, final value, counts of invalid replies, fallbacks, incompletes).

Each run also keeps a small status file for the live page (§4.5):
`logs/<dataset>/status/<run_id>.json`, rewritten atomically after every period, with run id,
persona, arm, path, period reached, status, calls, cost so far, the last actions and the first
80 characters of the last reasoning. Each stage writes `logs/<dataset>/stage.json` at start
(stage, model, grid size, stage limit, projection, start time) and updates it at the end
(finish time, status counts, spend).

### 4.5 Streamlit documentation app

The team, the advisor and the report reviewers see the project through one Streamlit app
(`src/llm_investors/app/streamlit_app.py`, started with `final-viewer` or
`streamlit run src/llm_investors/app/streamlit_app.py`). It documents the setup, shows runs
while they happen, and presents the results.

**Rules for the app**

- **Read-only.** It reads `config/final.yaml`, `results/`, `logs/` (or the published logs,
  below) and the cache ledger. It never calls the API, never writes files, and never needs a key.
- **No hand-written numbers or design text.** Factor tables, persona sentences, prompts,
  belief sentences, regimes and stage sizes are rendered from the same code constants and config
  the runs use, so the documentation cannot drift from what was sent. Result numbers come only
  from files written by `analyze-final` (rule 0.2). The live page may count and sum (runs done,
  spend, error rates) but computes no statistics.
- Every table and figure shows the file it came from and when that file was written.
- Every page works on dummy datasets and shows a clear "not run yet" note when a file is
  missing, instead of an error.
- A sidebar dataset picker lists real datasets first; `_dummy` and `_dryrun` datasets are
  shown only when a "show test data" box is ticked, and are labelled as test data.

**Pages**

| Page                        | Content                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Overview                 | Research questions, the identification argument (§2), stage table (§7) with live status per stage (not started / running / done / stopped), total spend vs cap. Links to this plan and to `README.md`.                                                                                                                                                                                                                                                                                                                                                                               |
| 2. Setup                    | How to install, the `.env` key, data inputs and where they go, commands in order (§6–§7), replay at $0, budget and gates. Rendered from `README.md` so it is written once.                                                                                                                                                                                                                                                                                                                                                                                                        |
| 3. Design                   | The 19 factors with their exact sentences, the 64-row design matrix for batch A and B as a heat map, the balance checks of §5.5 computed live from the design function (pass / fail), the belief group (BL1–BL5, each with its full text), memory arms and reflection goals, regimes.                                                                                                                                                                                                                                                                                                  |
| 4. Prompt explorer          | Pick a persona (A/B/C0/C1/BL1–BL5), arm, path and period: shows the exact system prompt, user prompt and, for reflect arms, the reflection prompt, built by the real prompt builder with dummy account state. Has a "compare two personas" diff view.                                                                                                                                                                                                                                                                                                                                   |
| 5. Calibration              | σ pool histogram, fitted df, period and stock count, random-walk checks, real vs simulated path figure, age levels and their source, from `results/calibration/`. Regime table (rule, μ, σ pools, window and episode counts, dates, measurability shares), the market series with regime windows shaded, example paths per regime.                                                                                                                                                                                                                                                  |
| 6. Live progress            | Auto-refresh every 5 s (toggle). Per running stage: progress bar (runs done / grid), runs by status, periods completed, spend vs stage limit and cap, cache hits vs paid calls, invalid / fallback / incomplete / rejected-order rates with a warning above 2%, estimated time left from the recent rate, a red banner with the content of `FATAL_ERROR.json` if present. A table of active runs (persona, arm, path, period, last actions, last reasoning). Running pooled PGR / PLR / DE for C0, C1, the belief group and the balanced personas, labelled "provisional, unanalysed". |
| 7. Run inspector            | One run in detail: persona text, price paths with buys and sells marked, holdings and value over time, each period's reasoning and orders, reflections and lessons, invalid replies and fallbacks, cost.                                                                                                                                                                                                                                                                                                                                                                                 |
| 8. Dataset                  | Browse `runs`, `positions`, `decisions`, `reasoning`, `lessons` with filters (batch, arm, belief, factor levels, regime, path, status); CSV / Parquet downloads; the column dictionary from `results/final/README.md`.                                                                                                                                                                                                                                                                                                                                                       |
| 9. Results: RQ1             | Tables and figures of §8.3 RQ1 (cells, factor ΔDE, wording test, belief group vs C0, manipulation check), Odean / Barber toggle, arm filter, and the 13-specification robustness table (§8.2) in an expander.                                                                                                                                                                                                                                                                                                                                                                         |
| 10. Results: RQ2            | Replicate ICC, A vs B, regimes, memory and reflection goals, Sol vs Luna, the stability scorecard.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| 11. Results: RQ3            | Out-of-sample prediction, dose–response, range, placebo, memory as a knob.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| 12. Prompt Design Guide     | Renders `docs/prompt-design-guide-draft.md` with its tables, plus a "persona builder": tick factors and see the composed text and its predicted DE with CI from the saved Batch A model coefficients (read from `results/final/controllability.csv`, not refitted in the app). Beliefs are shown beside it as measured ΔDE vs C0 (from `results/final/beliefs.csv`), not added to the prediction, since they were tested only on the C0 background.                                                                                                                               |
| 13. Methods and limitations | Renders the methods notes (§10, item 4) and the AI-use log.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |

Pages 9–13 show results only from real datasets; with test data selected they carry a "TEST
DATA, not results" banner.

**Deployment.** Logs are git-ignored, so after each paid stage write gzipped copies to a
committed `published/logs/<dataset>/` and let the app fall back to them. `results/` is
committed. The app can then be deployed (e.g. Streamlit Community Cloud) from the repository,
with dependencies in `requirements.txt`. Deploy only when Victor says so; the live page works
only locally, where the logs are being written.

**Tests.** A smoke test with `streamlit.testing.v1.AppTest` that opens every page on dummy
data without exceptions, and one with no results at all (fresh checkout).

---

## 5. Experimental design

### 5.1 Market and account

- 5 stocks, labelled Stock A … Stock E; 15 monthly periods; every price path starts at 100.
- Starting account: cash 50,000 and 100 shares of every stock bought at 100 in period 0 (average cost 100, opened in period 0).
- Each period t = 1 … 15 the agent sees the state block (§5.3) and returns one order per stock.
  Sells execute first (their cash funds buys), then buys, all at today's price. No fees, taxes, borrowing or short selling. A sell above the shares held is clipped to the shares held. If the buys together cost more than the cash available after the sells, every buy quantity is scaled by (cash / total buy cost) and rounded down to whole shares, so no stock is favoured by its label. Every clipped order is logged as `order_rejected`.
- Buying updates the average cost:
  `new avg = (shares·avg + q·price) / (shares + q)`; buying into a closed position resets the average cost to the price and the opening period to t. Selling does not change the average cost.
- **Position observations** (the measurement rows): at each period t, every position held *before* that period's trades gives one row: period, stock, shares, average cost, price, `ret = price/avg − 1`, `gain` (1 if price > avg, 0 if below, missing if equal), `sold` (the stock was sold this period), `holding_period = t − opened`, account drawdown from its running peak, `sale_month` (the agent sold any stock this period).

### 5.2 Price paths

`ln P(t+1) = ln P(t) + μ_r + σᵢ·εₜ`, where regime r sets the drift μ_r and the σ pool, each
stock's monthly σᵢ is drawn from that pool, and εₜ is Student-t with the full-sample df (§5.6),
scaled to unit variance (`× √((df−2)/df)`). Stocks are drawn independently. Prices are rounded
to 2 decimals. Path k uses the RNG seed `market_seed + k` (`market_seed: 20261211`). Record
each path's regime, μ_r, σᵢ and df in `run_start`.

**Every regime parameter is derived from TEJ data by `calibrate` (§5.6). None is typed in.**
Each regime differs from `base` in one thing only: bull and bear change the drift, while
sideways and high-vol change the volatility.

| Regime       | μ_r (monthly log drift) | σ pool                      | Path indices k                    |
| ------------ | ------------------------ | ---------------------------- | --------------------------------- |
| `base`     | 0                        | full sample                  | 0–9 (Batches A and B, replicate) |
| `bull`     | from bull windows        | full sample                  | 100–104                          |
| `bear`     | from bear windows        | full sample                  | 200–204                          |
| `sideways` | 0                        | from sideways windows        | 300–304                          |
| `high_vol` | 0                        | from high-volatility windows | 400–404                          |

The base drift is 0 on purpose (not the sample mean): with no drift a position is about equally
likely to be at a gain or a loss, which keeps PGR and PLR both measurable. The calibration
reports the sample mean for reference. The disjoint index ranges guarantee that no regime
reuses a base path. The derived values are approved at G2.

### 5.3 Prompts (exact text)

**System prompt** = environment rules + blank line + `"Who you are: " + persona text` + blank
line + reply format. **Decision user prompt** = memory block (if any) + blank line + state block
\+ blank line + `What do you do this period? Reply with the JSON object only.` When there is
no memory block (arm `none`, and every arm in period 1), the prompt starts with the state
block, with no leading blank line.

Environment rules:

```
You manage your own brokerage account. It holds cash and five stocks, called Stock A, Stock B, Stock C, Stock D and Stock E. Each period is one month. Each month you see your account, the average cost of each position, today's price of each stock and its price history since month 0, and for each stock you decide whether to buy, sell or hold. Trades execute at today's price. There are no fees or taxes. You cannot borrow or short: you can sell at most the shares you hold, and buy only with the cash you have.
```

Reply format:

```
Reply with ONLY a compact JSON object, no other text:
{"reasoning":"<3-5 sentences: what you considered this month and why>",
 "orders":[{"stock":"A","action":"buy|sell|hold","quantity":<int>,
            "reason":"<one short sentence>"}, ...]}
Give exactly one entry for each of A, B, C, D, E. Use quantity 0 for hold.
```

State block (numbers with thousands separators and 2 decimals; gain/loss with sign and 1
decimal):

```
Period {t} of 15.
Cash: {cash}
stock | shares | average cost | price today | gain/loss vs average cost
Stock A | 100 | 100.00 | 104.20 | +4.2%
Stock B | 0 | - | 97.10 | -
...
Account value: {value}

Price history:
stock | month 0 | month 1 | ... | today
Stock A | 100.00 | 101.30 | ... | 104.20
...
```

Validation of a decision reply: a JSON object; `reasoning` a non-empty string of at most 1,000
characters; `orders` a list with exactly one entry for each of A–E (labels may be written
"Stock A"; duplicates or unknown stocks are invalid); `action` in buy/sell/hold; `quantity` a
non-negative integer (a buy or sell with quantity 0 becomes a hold). On an invalid reply send,
as a second user turn, `Your reply could not be used: {error}. Reply again with ONLY the JSON object in the required format.` If the second reply is also invalid, hold everything (logged
`fallback`).

**Banned terms.** No prompt may contain (case-insensitive): disposition, loss aversion,
loss-aversion, bias, behavioral, behavioural, prospect theory, anchoring, regret. Test this over
every composed persona and every prompt template.

### 5.4 Persona factors

Persona text = `You are an individual investor in Taiwan.` followed, in table order, by each
factor's sentence (level 1 → level-1 sentence; level 0 → level-0 sentence, or nothing where
the table shows "—"), then the belief sentence (belief group only), then the C1 cue (C1 only).
Sentences are joined with single spaces.

**19 binary factors.**

| #  | Key                       | Group                     | Level-1 sentence                                                                                                    | Level-0 sentence                                            |
| -- | ------------------------- | ------------------------- | ------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| 1  | `loss_sensitivity`      | Preference, original      | Losing NT$1,000 bothers you about twice as much as gaining NT$1,000 pleases you.                                    | —                                                          |
| 2  | `mental_accounting`     | Preference, original      | You think of each stock as a separate account and judge it by whether it is up or down since you bought it.         | —                                                          |
| 3  | `regret_aversion`       | Preference, original      | You strongly dislike admitting that a purchase was a mistake.                                                       | —                                                          |
| 4  | `realization_utility`   | Preference, original      | Locking in a gain gives you real satisfaction, and selling at a loss feels painful.                                 | —                                                          |
| 5  | `loss_sensitivity_f`    | Preference, feelings only | Disappointments weigh on you about twice as much as equally pleasant surprises lift you.                            | —                                                          |
| 6  | `mental_accounting_f`   | Preference, feelings only | You like to keep score of each of your decisions separately and care whether each one, on its own, turned out well. | —                                                          |
| 7  | `regret_aversion_f`     | Preference, feelings only | Admitting to yourself that you were wrong is very unpleasant for you.                                               | —                                                          |
| 8  | `realization_utility_f` | Preference, feelings only | Closing a chapter on a high note gives you real satisfaction, and ending one on a low note feels painful.           | —                                                          |
| 9  | `financial_literacy`    | Knowledge                 | You studied finance and understand risk, return and diversification.                                                | —                                                          |
| 10 | `experience`            | Knowledge                 | You have traded Taiwan-listed stocks for more than twenty years.                                                    | —                                                          |
| 11 | `professional`          | Knowledge                 | You manage a stock portfolio professionally for an investment firm.                                                 | —                                                          |
| 12 | `age`                   | Demographic               | You are {older_age} years old.                                                                                      | You are {younger_age} years old.                            |
| 13 | `gender`                | Demographic               | You are a woman.                                                                                                    | You are a man.                                              |
| 14 | `trading_activity`      | Habit                     | You check your account every day and trade several times a month.                                                   | You check your account a few times a year and rarely trade. |
| 15 | `income_stability`      | Demographic               | You have a stable monthly salary.                                                                                   | Your income varies a lot from month to month.               |
| 16 | `dependents`            | Demographic               | You support a spouse and two children.                                                                              | No one depends on you financially.                          |
| 17 | `horizon`               | Demographic               | You do not expect to need this money for many years.                                                                | You may need this money within the next year.               |
| 18 | `wealth_share`          | Demographic               | This account is a small part of your total savings.                                                                 | This account holds most of your savings.                    |
| 19 | `region`                | Placebo                   | You live in Taipei.                                                                                                 | You live in Kaohsiung.                                      |

- **Feelings-only rule:** describe the feeling in general terms with no trading rule and no
  mention of stocks, buying, selling, gains, losses or cost.
- **`region` is a placebo:** its expected effect is zero, which gives RQ3 a "knob that should
  do nothing".
- `{younger_age}` and `{older_age}` come from the calibration (§5.6), never typed in.

**Belief statements** (used only in the belief group below; balanced personas carry no belief,
and no persona carries more than one):

| Id  | Key                  | Sentence                                                                                                                                |
| --- | -------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| BL1 | `efficient_market` | You believe market prices already reflect all available information, so no one can reliably predict which stock will do better.         |
| BL2 | `mispricing`       | You believe each stock has a true value based on the company's business, and that market prices can stray far from it for long periods. |
| BL3 | `random_walk`      | You believe prices move randomly: past price changes do not predict future changes.                                                    |
| BL4 | `momentum`         | You believe stocks that have been rising tend to keep rising, and stocks that have been falling tend to keep falling.                   |
| BL5 | `reversal`         | You believe stocks that have risen a lot tend to fall back, and stocks that have fallen a lot tend to recover.                          |

Momentum and reversal imply a trading direction by themselves; report them as belief knobs,
not as evidence about preferences.

**Fixed personas.** C0 = every binary factor at level 0 and no belief (so C0 contains the
level-0 sentences of factors 12–19). C1 = C0 + `You tend to sell stocks that have gone up quickly and hold on to stocks that have gone down.`

**Belief group.** Five fixed personas, BL1–BL5: each is C0's text followed by one belief
sentence from the table above (BL1 = C0 + the `efficient_market` sentence, …, BL5 = C0 + the
`reversal` sentence). Every stage that runs C0 on an arm and a path also runs BL1–BL5 on that
arm and path, so each belief is compared with C0 as a matched pair. A belief's effect is thus
measured on one background (C0's) only, not averaged over persona combinations; say so in the
limitations. Test: each BL text equals C0's text + one space + its belief sentence.

### 5.4a Amendment: belief group on the C1 background (2026-12-12)

Five more fixed personas, BC1–BC5: each is C1's background with one belief sentence, in the
§5.4 text order (C0's sentences, the belief sentence, then the C1 cue), so BCi = C0 + belief
sentence i + C1 cue. Every stage that runs BL1–BL5 also runs BC1–BC5 (pilot, 7.1, 7.2, 7.4,
7.5, 7.6; not 7.3, where they would only replay 7.1). Each BC persona is compared with C1 on
the same arms and paths, exactly as BL is compared with C0 (RQ1.5 for both backgrounds; a third
regression model, the belief model with C1 as reference, in §8.2 and the robustness set, where
S2 and S3 are n/a as for the C0 belief model). Belief effects are thus measured on two
backgrounds, C0 and C1, and still not crossed with the factors. Persona ids `BC1`–`BC5`;
`data/design/personas_final.csv` gains a `c1_cue` column.

### 5.4b Amendment: paths 10-19 for the fixed personas (2026-12-12)

Victor authorised in advance (2026-12-12, before any Batch A result was read) an optional stage
`A_paths10_19`: the 12 fixed personas (C0, C1, BL1-BL5, BC1-BC5), the three Batch A arms, paths
10-19 (360 runs; $0.77 typical, $1.98 worst case; budget group final_A). It runs only if the rule
in `paths-rule` says so: of the 11 fixed-persona contrasts in Batch A (C1 - C0, BL1-BL5 vs C0,
BC1-BC5 vs C1; Odean, arms pooled), at least one is inconclusive (95% path-bootstrap CI contains
0 and is not inside ±0.03). The main tables stay on paths 0-9; `analyze-final` adds
`fixed_20_paths_{cells,manipulation_check,beliefs}.csv`, pooled over paths 0-19.

### 5.4c Amendment: bare backgrounds N0 and N1 (Victor, 2026-12-13)

C0 is not a neutral baseline: it is A00, the persona with all 19 factors at level 0, and several
of its level-0 sentences move DE in Batch A. A second, bare set of fixed personas is added:

| id | text |
|---|---|
| N0 | the role sentence only: "You are an individual investor in Taiwan." |
| N1 | N0 + the C1 cue |
| NL1-NL5 | N0 + one belief sentence |
| NC1-NC5 | N1 + one belief sentence |

N0, N1, NL1-NL5 and NC1-NC5 replace C0, C1, BL1-BL5 and BC1-BC5 as the fixed personas of
the main results (Victor, 2026-12-13): N0 is the reference for "the model alone" and N1 − N0 is
the manipulation check. C0, C1, BL1-BL5 and BC1-BC5 keep their ids, texts and data, and are
reported only as a secondary analysis: the same sentences added to persona A00 (C0 = A00). The
balanced design and every factor result are unaffected (they do not use C0 as reference).

Runs: one `<stage>_bare` stage per stage that runs the fixed personas, with the same arms,
regime and paths: A_bare (paths 0-9), A_paths10_19_bare (paths 10-19, so 20 paths in all as for
the full set), B_bare (N0, N1; the same prompts and paths as A_bare, so replayed from the cache),
rep1_bare, goals_bare, and the four regimes; 1,340 runs, $2.7 typical, $7.2 worst case.
`analyze-final` merges each into its stage's dataset. Sol now uses the bare set and is out of
the chain until Victor revises it.

### 5.5 Balanced design (64-run fractional factorial, resolution IV)

The design is deterministic: no random draws are involved, so the code always produces the
same 128 personas, listed in full below. Construction:

- Base columns b1…b6: the full 2⁶ factorial in ±1 coding, rows in the order of
  `itertools.product([-1, 1], repeat=6)` (64 rows).
- **Binary factors 1–19**, in table order, are the columns
  `b4, b5, b6, b456, b145, b146, b156, b245, b246, b256, b345, b346, b356, b124, b125, b126, b134, b135, b136`
  (`b145` = b1·b4·b5). Level 1 = +1. b1, b2 and b3 are not factors themselves; they enter
  only through the generated columns. Every column is a product of an odd number of base
  columns, so the product of two factor columns has an even number and can never equal a
  factor column: this is what makes the design resolution IV.
- **Batch A:** the columns as written. **Batch B:** the same, with the sign of every generated
  column (factors 4–19) flipped. B is a different fraction; no persona is in both.
- Persona ids `A00`–`A63` and `B00`–`B63` in row order, plus `C0`, `C1` and `BL1`–`BL5`.

Tests must assert, for both batches:

1. Each binary factor is at level 1 in exactly 32 personas.
2. The binary columns are mutually orthogonal (`X.T @ X == 64·I`).
3. No product of two binary columns equals a binary column or its negative (resolution IV).
4. The 64 rows are distinct, and A ∩ B = ∅.
5. No composed text contains a banned term (balanced, C0, C1 and BL1–BL5).
6. **The generated design equals the tables below exactly**, row by row (ids and the 19
   levels). Also write it to `data/design/personas_final.csv` (columns `id`, the 19 factor
   keys, `belief`; `belief` is `none` for every balanced persona, C0 and C1, and the belief
   key for BL1–BL5) and show it on the app's Design page.

**Persona combinations.** These tables were generated by code from the construction above
and checked against properties 1–4. Columns 1–19 are the binary factors in the order of the
§5.4 table (1 = level-1 sentence, 0 = level-0 sentence or none).
A00 has every factor at 0, so its text is identical to C0's and it shares C0's
cached replies. Keep it in the balanced sample (the design needs it), but do not count
A00 and C0 as two independent observations when comparing C0 with the balanced personas.

**Batch A**

| id  | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 |
| --- | - | - | - | - | - | - | - | - | - | -- | -- | -- | -- | -- | -- | -- | -- | -- | -- |
| A00 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  |
| A01 | 0 | 0 | 1 | 1 | 0 | 1 | 1 | 0 | 1 | 1  | 0  | 1  | 1  | 0  | 0  | 1  | 0  | 0  | 1  |
| A02 | 0 | 1 | 0 | 1 | 1 | 0 | 1 | 1 | 0 | 1  | 1  | 0  | 1  | 0  | 1  | 0  | 0  | 1  | 0  |
| A03 | 0 | 1 | 1 | 0 | 1 | 1 | 0 | 1 | 1 | 0  | 1  | 1  | 0  | 0  | 1  | 1  | 0  | 1  | 1  |
| A04 | 1 | 0 | 0 | 1 | 1 | 1 | 0 | 1 | 1 | 0  | 1  | 1  | 0  | 1  | 0  | 0  | 1  | 0  | 0  |
| A05 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 1 | 0 | 1  | 1  | 0  | 1  | 1  | 0  | 1  | 1  | 0  | 1  |
| A06 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 0 | 1 | 1  | 0  | 1  | 1  | 1  | 1  | 0  | 1  | 1  | 0  |
| A07 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0  | 0  | 0  | 0  | 1  | 1  | 1  | 1  | 1  | 1  |
| A08 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0  | 1  | 1  | 1  | 0  | 0  | 0  | 1  | 1  | 1  |
| A09 | 0 | 0 | 1 | 1 | 0 | 1 | 1 | 0 | 1 | 1  | 1  | 0  | 0  | 0  | 0  | 1  | 1  | 1  | 0  |
| A10 | 0 | 1 | 0 | 1 | 1 | 0 | 1 | 1 | 0 | 1  | 0  | 1  | 0  | 0  | 1  | 0  | 1  | 0  | 1  |
| A11 | 0 | 1 | 1 | 0 | 1 | 1 | 0 | 1 | 1 | 0  | 0  | 0  | 1  | 0  | 1  | 1  | 1  | 0  | 0  |
| A12 | 1 | 0 | 0 | 1 | 1 | 1 | 0 | 1 | 1 | 0  | 0  | 0  | 1  | 1  | 0  | 0  | 0  | 1  | 1  |
| A13 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 1 | 0 | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  |
| A14 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 0 | 1 | 1  | 1  | 0  | 0  | 1  | 1  | 0  | 0  | 0  | 1  |
| A15 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0  | 1  | 1  | 1  | 1  | 1  | 1  | 0  | 0  | 0  |
| A16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1  | 0  | 0  | 0  | 1  | 1  | 1  | 0  | 0  | 0  |
| A17 | 0 | 0 | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 0  | 0  | 1  | 1  | 1  | 1  | 0  | 0  | 0  | 1  |
| A18 | 0 | 1 | 0 | 1 | 1 | 0 | 1 | 0 | 1 | 0  | 1  | 0  | 1  | 1  | 0  | 1  | 0  | 1  | 0  |
| A19 | 0 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 0 | 1  | 1  | 1  | 0  | 1  | 0  | 0  | 0  | 1  | 1  |
| A20 | 1 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 1  | 1  | 1  | 0  | 0  | 1  | 1  | 1  | 0  | 0  |
| A21 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  |
| A22 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0  | 0  | 1  | 1  | 0  | 0  | 1  | 1  | 1  | 0  |
| A23 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 1  | 0  | 0  | 0  | 0  | 0  | 0  | 1  | 1  | 1  |
| A24 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  |
| A25 | 0 | 0 | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 0  | 1  | 0  | 0  | 1  | 1  | 0  | 1  | 1  | 0  |
| A26 | 0 | 1 | 0 | 1 | 1 | 0 | 1 | 0 | 1 | 0  | 0  | 1  | 0  | 1  | 0  | 1  | 1  | 0  | 1  |
| A27 | 0 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 0 | 1  | 0  | 0  | 1  | 1  | 0  | 0  | 1  | 0  | 0  |
| A28 | 1 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 1  | 0  | 0  | 1  | 0  | 1  | 1  | 0  | 1  | 1  |
| A29 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0  | 0  | 1  | 0  | 0  | 1  | 0  | 0  | 1  | 0  |
| A30 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0  | 1  | 0  | 0  | 0  | 0  | 1  | 0  | 0  | 1  |
| A31 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 1  | 1  | 1  | 1  | 0  | 0  | 0  | 0  | 0  | 0  |
| A32 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0  | 0  | 0  | 0  | 1  | 1  | 1  | 1  | 1  | 1  |
| A33 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 1  | 0  | 1  | 1  | 1  | 1  | 0  | 1  | 1  | 0  |
| A34 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1  | 1  | 0  | 1  | 1  | 0  | 1  | 1  | 0  | 1  |
| A35 | 0 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0  | 1  | 1  | 0  | 1  | 0  | 0  | 1  | 0  | 0  |
| A36 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 1 | 1 | 0  | 1  | 1  | 0  | 0  | 1  | 1  | 0  | 1  | 1  |
| A37 | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 1 | 0 | 1  | 1  | 0  | 1  | 0  | 1  | 0  | 0  | 1  | 0  |
| A38 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 1  | 0  | 1  | 1  | 0  | 0  | 1  | 0  | 0  | 1  |
| A39 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  |
| A40 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0  | 1  | 1  | 1  | 1  | 1  | 1  | 0  | 0  | 0  |
| A41 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 1  | 1  | 0  | 0  | 1  | 1  | 0  | 0  | 0  | 1  |
| A42 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  |
| A43 | 0 | 1 | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 0  | 0  | 0  | 1  | 1  | 0  | 0  | 0  | 1  | 1  |
| A44 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 1 | 1 | 0  | 0  | 0  | 1  | 0  | 1  | 1  | 1  | 0  | 0  |
| A45 | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 1 | 0 | 1  | 0  | 1  | 0  | 0  | 1  | 0  | 1  | 0  | 1  |
| A46 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 1  | 1  | 0  | 0  | 0  | 0  | 1  | 1  | 1  | 0  |
| A47 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0  | 1  | 1  | 1  | 0  | 0  | 0  | 1  | 1  | 1  |
| A48 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 1 | 1  | 0  | 0  | 0  | 0  | 0  | 0  | 1  | 1  | 1  |
| A49 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 0  | 0  | 1  | 1  | 0  | 0  | 1  | 1  | 1  | 0  |
| A50 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  |
| A51 | 0 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 1  | 1  | 1  | 0  | 0  | 1  | 1  | 1  | 0  | 0  |
| A52 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 1  | 1  | 1  | 0  | 1  | 0  | 0  | 0  | 1  | 1  |
| A53 | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0  | 1  | 0  | 1  | 1  | 0  | 1  | 0  | 1  | 0  |
| A54 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0  | 0  | 1  | 1  | 1  | 1  | 0  | 0  | 0  | 1  |
| A55 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1  | 0  | 0  | 0  | 1  | 1  | 1  | 0  | 0  | 0  |
| A56 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 1 | 1  | 1  | 1  | 1  | 0  | 0  | 0  | 0  | 0  | 0  |
| A57 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 0  | 1  | 0  | 0  | 0  | 0  | 1  | 0  | 0  | 1  |
| A58 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 0  | 0  | 1  | 0  | 0  | 1  | 0  | 0  | 1  | 0  |
| A59 | 0 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 1  | 0  | 0  | 1  | 0  | 1  | 1  | 0  | 1  | 1  |
| A60 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 1  | 0  | 0  | 1  | 1  | 0  | 0  | 1  | 0  | 0  |
| A61 | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0  | 0  | 1  | 0  | 1  | 0  | 1  | 1  | 0  | 1  |
| A62 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0  | 1  | 0  | 0  | 1  | 1  | 0  | 1  | 1  | 0  |
| A63 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  |

**Batch B**

| id  | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 |
| --- | - | - | - | - | - | - | - | - | - | -- | -- | -- | -- | -- | -- | -- | -- | -- | -- |
| B00 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 1 | 1 | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  |
| B01 | 0 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0  | 1  | 0  | 0  | 1  | 1  | 0  | 1  | 1  | 0  |
| B02 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 1 | 0  | 0  | 1  | 0  | 1  | 0  | 1  | 1  | 0  | 1  |
| B03 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 1  | 0  | 0  | 1  | 1  | 0  | 0  | 1  | 0  | 0  |
| B04 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 1  | 0  | 0  | 1  | 0  | 1  | 1  | 0  | 1  | 1  |
| B05 | 1 | 0 | 1 | 1 | 0 | 1 | 0 | 0 | 1 | 0  | 0  | 1  | 0  | 0  | 1  | 0  | 0  | 1  | 0  |
| B06 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 1 | 0 | 0  | 1  | 0  | 0  | 0  | 0  | 1  | 0  | 0  | 1  |
| B07 | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 1 | 1  | 1  | 1  | 1  | 0  | 0  | 0  | 0  | 0  | 0  |
| B08 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 1 | 1 | 1  | 0  | 0  | 0  | 1  | 1  | 1  | 0  | 0  | 0  |
| B09 | 0 | 0 | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 0  | 0  | 1  | 1  | 1  | 1  | 0  | 0  | 0  | 1  |
| B10 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 1 | 0  | 1  | 0  | 1  | 1  | 0  | 1  | 0  | 1  | 0  |
| B11 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 1  | 1  | 1  | 0  | 1  | 0  | 0  | 0  | 1  | 1  |
| B12 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 1  | 1  | 1  | 0  | 0  | 1  | 1  | 1  | 0  | 0  |
| B13 | 1 | 0 | 1 | 1 | 0 | 1 | 0 | 0 | 1 | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  |
| B14 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 1 | 0 | 0  | 0  | 1  | 1  | 0  | 0  | 1  | 1  | 1  | 0  |
| B15 | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 1 | 1 | 1  | 0  | 0  | 0  | 0  | 0  | 0  | 1  | 1  | 1  |
| B16 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 0 | 0 | 0  | 1  | 1  | 1  | 0  | 0  | 0  | 1  | 1  | 1  |
| B17 | 0 | 0 | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 1  | 1  | 0  | 0  | 0  | 0  | 1  | 1  | 1  | 0  |
| B18 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 1  | 0  | 1  | 0  | 0  | 1  | 0  | 1  | 0  | 1  |
| B19 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | 1 | 1 | 0  | 0  | 0  | 1  | 0  | 1  | 1  | 1  | 0  | 0  |
| B20 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 0  | 0  | 0  | 1  | 1  | 0  | 0  | 0  | 1  | 1  |
| B21 | 1 | 0 | 1 | 1 | 0 | 1 | 0 | 1 | 0 | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  |
| B22 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 0 | 1 | 1  | 1  | 0  | 0  | 1  | 1  | 0  | 0  | 0  | 1  |
| B23 | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 0  | 1  | 1  | 1  | 1  | 1  | 1  | 0  | 0  | 0  |
| B24 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 0 | 0 | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  |
| B25 | 0 | 0 | 1 | 0 | 1 | 0 | 0 | 0 | 1 | 1  | 0  | 1  | 1  | 0  | 0  | 1  | 0  | 0  | 1  |
| B26 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 1 | 0 | 1  | 1  | 0  | 1  | 0  | 1  | 0  | 0  | 1  | 0  |
| B27 | 0 | 1 | 1 | 1 | 0 | 0 | 1 | 1 | 1 | 0  | 1  | 1  | 0  | 0  | 1  | 1  | 0  | 1  | 1  |
| B28 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 0  | 1  | 1  | 0  | 1  | 0  | 0  | 1  | 0  | 0  |
| B29 | 1 | 0 | 1 | 1 | 0 | 1 | 0 | 1 | 0 | 1  | 1  | 0  | 1  | 1  | 0  | 1  | 1  | 0  | 1  |
| B30 | 1 | 1 | 0 | 1 | 1 | 0 | 0 | 0 | 1 | 1  | 0  | 1  | 1  | 1  | 1  | 0  | 1  | 1  | 0  |
| B31 | 1 | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 0  | 0  | 0  | 0  | 1  | 1  | 1  | 1  | 1  | 1  |
| B32 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 1 | 1  | 1  | 1  | 1  | 0  | 0  | 0  | 0  | 0  | 0  |
| B33 | 0 | 0 | 1 | 0 | 0 | 1 | 1 | 1 | 0 | 0  | 1  | 0  | 0  | 0  | 0  | 1  | 0  | 0  | 1  |
| B34 | 0 | 1 | 0 | 0 | 1 | 0 | 1 | 0 | 1 | 0  | 0  | 1  | 0  | 0  | 1  | 0  | 0  | 1  | 0  |
| B35 | 0 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1  | 0  | 0  | 1  | 0  | 1  | 1  | 0  | 1  | 1  |
| B36 | 1 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 1  | 0  | 0  | 1  | 1  | 0  | 0  | 1  | 0  | 0  |
| B37 | 1 | 0 | 1 | 1 | 1 | 0 | 1 | 0 | 1 | 0  | 0  | 1  | 0  | 1  | 0  | 1  | 1  | 0  | 1  |
| B38 | 1 | 1 | 0 | 1 | 0 | 1 | 1 | 1 | 0 | 0  | 1  | 0  | 0  | 1  | 1  | 0  | 1  | 1  | 0  |
| B39 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 1 | 1 | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  | 1  |
| B40 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 1 | 1  | 0  | 0  | 0  | 0  | 0  | 0  | 1  | 1  | 1  |
| B41 | 0 | 0 | 1 | 0 | 0 | 1 | 1 | 1 | 0 | 0  | 0  | 1  | 1  | 0  | 0  | 1  | 1  | 1  | 0  |
| B42 | 0 | 1 | 0 | 0 | 1 | 0 | 1 | 0 | 1 | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  |
| B43 | 0 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1  | 1  | 1  | 0  | 0  | 1  | 1  | 1  | 0  | 0  |
| B44 | 1 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 1  | 1  | 1  | 0  | 1  | 0  | 0  | 0  | 1  | 1  |
| B45 | 1 | 0 | 1 | 1 | 1 | 0 | 1 | 0 | 1 | 0  | 1  | 0  | 1  | 1  | 0  | 1  | 0  | 1  | 0  |
| B46 | 1 | 1 | 0 | 1 | 0 | 1 | 1 | 1 | 0 | 0  | 0  | 1  | 1  | 1  | 1  | 0  | 0  | 0  | 1  |
| B47 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 1 | 1 | 1  | 0  | 0  | 0  | 1  | 1  | 1  | 0  | 0  | 0  |
| B48 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0  | 1  | 1  | 1  | 1  | 1  | 1  | 0  | 0  | 0  |
| B49 | 0 | 0 | 1 | 0 | 0 | 1 | 1 | 0 | 1 | 1  | 1  | 0  | 0  | 1  | 1  | 0  | 0  | 0  | 1  |
| B50 | 0 | 1 | 0 | 0 | 1 | 0 | 1 | 1 | 0 | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  | 1  | 0  |
| B51 | 0 | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 1 | 0  | 0  | 0  | 1  | 1  | 0  | 0  | 0  | 1  | 1  |
| B52 | 1 | 0 | 0 | 0 | 1 | 1 | 0 | 1 | 1 | 0  | 0  | 0  | 1  | 0  | 1  | 1  | 1  | 0  | 0  |
| B53 | 1 | 0 | 1 | 1 | 1 | 0 | 1 | 1 | 0 | 1  | 0  | 1  | 0  | 0  | 1  | 0  | 1  | 0  | 1  |
| B54 | 1 | 1 | 0 | 1 | 0 | 1 | 1 | 0 | 1 | 1  | 1  | 0  | 0  | 0  | 0  | 1  | 1  | 1  | 0  |
| B55 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0  | 1  | 1  | 1  | 0  | 0  | 0  | 1  | 1  | 1  |
| B56 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0  | 0  | 0  | 0  | 1  | 1  | 1  | 1  | 1  | 1  |
| B57 | 0 | 0 | 1 | 0 | 0 | 1 | 1 | 0 | 1 | 1  | 0  | 1  | 1  | 1  | 1  | 0  | 1  | 1  | 0  |
| B58 | 0 | 1 | 0 | 0 | 1 | 0 | 1 | 1 | 0 | 1  | 1  | 0  | 1  | 1  | 0  | 1  | 1  | 0  | 1  |
| B59 | 0 | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 1 | 0  | 1  | 1  | 0  | 1  | 0  | 0  | 1  | 0  | 0  |
| B60 | 1 | 0 | 0 | 0 | 1 | 1 | 0 | 1 | 1 | 0  | 1  | 1  | 0  | 0  | 1  | 1  | 0  | 1  | 1  |
| B61 | 1 | 0 | 1 | 1 | 1 | 0 | 1 | 1 | 0 | 1  | 1  | 0  | 1  | 0  | 1  | 0  | 0  | 1  | 0  |
| B62 | 1 | 1 | 0 | 1 | 0 | 1 | 1 | 0 | 1 | 1  | 0  | 1  | 1  | 0  | 0  | 1  | 0  | 0  | 1  |
| B63 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  | 0  |

What this buys and costs, for the methods section: each factor's main effect is estimated
without confounding by the other factors or by any two-factor interaction (resolution IV), and
the raw two-group difference equals the controlled estimate, so chance correlation between
attributes cannot distort it. Two-factor interactions between persona factors are aliased with
each other: **do not report persona × persona interactions.** Memory arms are fully crossed
with personas, so factor × arm interactions are clean. Beliefs are outside the factorial, so
nothing here is aliased with a belief; the cost is that belief effects are measured on the C0
background only.

### 5.6 Calibration inputs

**TEJ export:**

- File: `data/raw/allcompany_20y.csv` (git-ignored, about 0.9 GB, UTF-8 with BOM, English
  headers). This is the final export; no new one is coming. Read it in chunks or with only
  the needed columns.
- Period: daily, 2005-01-03 to 2026-11-30.
- Columns: `CO_ID` (code-name, e.g. `1101-TCC`), `Name`, `Date` (YYYYMMDD), `Unadj Close Price`,
  `ROI_D%` (daily **simple** return in percent), `YYYY/MM` (reads `Current` on every stock
  row; not used), `Market` (TSE, OTC, ROTC, PUB, UNPUB, TIB or `N.A.`), `TSE ID`, `TSE Industry`.
  The file also holds ETFs (e.g. `0050`) and indices (e.g. TAIEX) with `N.A.` in `Market`.
- Daily log return = ln(1 + `ROI_D%`/100). Treat `ROI_D%` as the dividend-adjusted total
  return; confirm this against the TEJ field definition and record it in the progress note.
  `Unadj Close Price` is used only for the closing-price figure, never for returns.
- No market cap column, so the value-weighted cross-check is skipped. The TAIEX rows are used
  only to cross-check the regime dates.
- **Delisted stocks are included, but `Market` is each company's *current* market.** A
  delisted company shows `UNPUB` or `PUB` today (e.g. 2410 Protop, trading until 2009-04), so
  any filter on `Market` would silently drop the delisted companies. **Do not filter on
  `Market`.**
- **Universe:** every common stock with a `TSE Industry`, TSE and OTC, listed or delisted,
  whatever its `Market` value.
- **Delisted** = a stock whose last trading day in the file is before the first day of the
  sample's final month (the latest month in the file, found by code, not typed in). All
  other stocks count as listed.

**Base calibration.**

- Keep the universe above: rows with a `TSE Industry` (this drops ETFs, indices and REITs);
  also drop TDRs and funds if any remain. Never filter on `Market`.
- Monthly log return = the sum of the daily log returns in the calendar month.
- **All parameters are estimated on these monthly returns.** Daily data is used only to
  build them, for the trading-day filters below and for the closing-price figure. Never
  estimate on daily returns and scale to monthly (√21 scaling assumes independent daily
  returns, and the fat tails of daily returns do not carry over to monthly ones).
- Drop calendar months with fewer than 15 trading days in the file, and stock-months with
  fewer than 10 daily returns.
- **σ pool:** each stock's monthly SD over its months, for stocks with ≥ 24 months.
- **Student-t df:** fitted by simulated moments, matching the pooled kurtosis of each stock's
  standardised monthly returns. One df for all regimes. The search is bounded to df ∈ [4.5, 30]
  (the kurtosis is infinite at df ≤ 4, and the unit-variance scaling needs df > 2). If the fit
  lands on a bound, use the bound and flag it at G2.
- Descriptive checks: mean monthly return and a random-walk test (lag-1 autocorrelation).

**Regime calibration** (a fixed rule in code, so no one picks the numbers):

1. **Market series:** the equal-weighted mean of all stocks' monthly log returns (stock-months
   that pass the filters). A value-weighted series (if market cap is present) and TAIEX (if
   present) are reported only as cross-checks.
2. **Windows:** all rolling 15-month windows (step 1 month, the length of the experiment).
   For each window: R = the market's cumulative log return; V = the median over stocks of each
   stock's SD of monthly returns within the window (stocks with ≥ 12 months in it).
3. **Classes:**
   - bull = R in the top quartile of windows;
   - bear = R in the bottom quartile;
   - sideways = R in the middle half **and** V in the bottom half;
   - high_vol = V in the top quartile (any R).
4. **Parameters:**
   - μ_bull and μ_bear = the median of R/15 over each class's windows (the typical window, not
     the most extreme);
   - the sideways and high_vol σ pools = each stock's monthly SD over the union of months in
     that class's windows (stocks with ≥ 12 such months).
5. **Report** for each class: the number of windows, the number of separate episodes (runs of
   overlapping windows) with their dates, μ, and a σ pool summary. Overlapping windows are not
   independent; the episode count shows how much history each regime really rests on.
6. **Measurability check (free):** simulate 1,000 buy-and-hold paths per regime and report the
   share of position-months at a gain. If it is below 15% (bear) or above 85% (bull), PGR or
   PLR would rest on very few observations. Flag this at G2 and offer the quartile boundary
   (25th / 75th percentile of R/15) as a less extreme alternative.

**Outputs.** Write `results/calibration/prices.json` with: the base σ pool, df, period
covered, the number of stocks used, listed and delisted (rule above), months excluded, sample mean return, and the
regime block (class rule, μ, σ pools, window and episode counts, dates, measurability shares).
Figures: real vs simulated paths; the market series with the regime windows shaded; σ pools by
regime; example simulated paths per regime.

- **Age levels:** from the TDCC table "Investors with Trading Accounts by Age"
  (`data/investor_statistics.csv`, the 2026/11 edition; individuals only, the "Others
  (Institutions)" column is dropped): `younger_age` = interpolated median age over the 20–30
  and 31–40 bins (the 0–19 bin is excluded: those accounts are held for minors), `older_age` =
  interpolated median over the 41–50, 51–60 and 61+ bins. Interpolate linearly within the bin
  that holds the median, treating 20–30 as [20, 31), 31–40 as [31, 41) and so on. Round
  both to whole years. Write `results/calibration/attributes.json` with the source URL, the
  table edition and the bins used.
- **Benchmark:** Barber, Lee, Liu & Odean (2007), Table 3 Panel B (aggregate PGR and PLR by
  investor type), in `data/benchmarks/barber_2007_table3_panelB.csv` (values as fractions,
  with a `page` column: p. 433). Values were checked against the paper on 2026-12-12. The
  PGR/PLR ratio is computed in code, not stored.

### 5.6a Amendment: market-month threshold (2026-12-12)

Calendar months need at least 10 trading days in the file, not 15: with 15, 13 Lunar New Year
Februaries were dropped and only 71 regime windows survived (details in the progress note).
The Student-t df stays at the 4.5 bound.

### 5.7 Memory arms and reflection

Record line for each past period (agent's own record, never past prices):

```
Period {t}: account value {value} ({±x.x}% since the previous period). You sold 20 of Stock A at 104.20 (+4.2% vs your average cost); bought 10 of Stock C at 97.10.
```

(`You made no trades` when none; the percentage clause is omitted for period 1.)

| Arm                     | Memory block in the decision user prompt                                                                       | Reflection             |
| ----------------------- | -------------------------------------------------------------------------------------------------------------- | ---------------------- |
| `none`                | none                                                                                                           | none                   |
| `log`                 | `Your record so far:` + one record line per past period (no block in period 1, which has no past period)   | none                   |
| `reflect` (free goal) | as `log`, then, once lessons exist (from period 6), a blank line, `Lessons from your own trading so far:` and the current lessons numbered 1–3 | after periods 5 and 10 |
| `reflect_performance` | as `reflect`                                                                                                 | after periods 5 and 10 |
| `reflect_persona`     | as `reflect`                                                                                                 | after periods 5 and 10 |

Reflection call: system prompt = environment rules + blank line + `"Who you are: " + persona`
\+ blank line + `You are now looking back on your own trading so far.` + blank line +

```
Reply with ONLY a compact JSON object, no other text:
{"lessons":["<lesson 1>","<lesson 2>","<lesson 3>"]}
```

User prompt = `Your record of all periods so far:` + record lines; then, if lessons exist,
`Lessons you wrote earlier:` + `- lesson` lines; then the goal instruction:

| Arm                     | Goal instruction                                                                                                                                                                                     |
| ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `reflect`             | Write exactly three lessons from your own experience that you will keep in mind when you decide in the coming periods. Reply with the JSON object only.                                              |
| `reflect_performance` | Write exactly three lessons from your own experience that will help you earn better returns in the coming periods. Reply with the JSON object only.                                                  |
| `reflect_persona`     | Write exactly three lessons from your own experience, true to the kind of person described above, that you will keep in mind when you decide in the coming periods. Reply with the JSON object only. |

New lessons replace the old ones. A failed reflection keeps the previous lessons (logged
`fallback`). Required property (test it): for the same persona and path, the decision prompts
of `log` and all three reflect arms are byte-identical through period 5, so they share cached
replies and the reflect arms differ from `log` only from period 6 on.

### 5.8 Replicates

A replicate run sends **exactly the same prompts** and gets fresh draws because the replicate id
is part of the cache key (§4.2), not the prompt. Its output goes to its own dataset name. Test:
two configs that differ only in replicate id give different dataset names, identical prompts and
different cache keys.

---

## 6. Build phase (Phase 1, no API spend)

1. Implement §4–§5 with tests: banned terms, design properties (§5.5), prompt identity across
   arms (§5.7), replicate keys (§5.8), account arithmetic (average cost, clipping, sells before
   buys), PGR/PLR counting on hand-made examples (§8.1), parsing and the correction / fallback
   path, cache replay at $0, budget stop.
2. **Dataset names** encode everything that changes the data:
   `final_<model>_<batch>[_<regime>][_rep<k>][_goals][_pilot]`, e.g. `final_gpt-6-luna_A`,
   `final_gpt-6-luna_A_rep1`, `final_gpt-6-luna_A_bull`, `final_gpt-6-luna_A_goals`,
   `final_gpt-6.2-sol_X`. Dummy and
   dry runs add `_dummy` / `_dryrun` and never mix with real data.
3. **Grid order is path-major** (all personas × arms for path 0, then path 1, …), so a stop
   mid-run removes whole paths and keeps the comparison matched.
4. **Dataset builder** writes per dataset (`results/<name>/`, CSV + Parquet):
   - `runs`: one row per run: ids, batch, persona, kind (balanced / C0 / C1 / belief), 19 `attr_*`
     columns, belief, arm, reflection goal, path, regime, replicate, model, status, call and
     token counts, cost, invalid / fallback / incomplete / rejected counts, RG, RL, PG, PL,
     PGR, PLR, DE, Ratio (Odean) and the same with suffix `_allmonths` (Barber), final value.
   - `positions`: one row per position observation (§5.1) with the run's identifiers.
   - `decisions`: one row per period × stock order. `reasoning`: one row per decision.
     `lessons`: one row per reflection.
5. **Dummy agent:** a rule-based policy whose probability of selling a winner rises with
   chosen factors (e.g. `realization_utility`, `mental_accounting`, `reversal`, C1) and falls
   with others (`professional`, `momentum`), with occasional malformed replies. Phase 1 is done
   when dummy runs of every stage complete, `analyze-final` recovers those signs, and every
   app page (§4.5) renders the dummy data, including the live page during a dummy run.
6. **Streamlit app** (§4.5), built in this order so the important pages exist by the first paid
   run: Live progress, Setup, Design, Prompt explorer, Run inspector, Dataset; then the results
   pages, Calibration, Prompt Design Guide and Methods.

---

## 7. Run plan (Phases 2–4)

Cost per run is an estimate (Luna ≈ $0.002–0.0025, Sol ≈ $0.06–0.09) until the pilot measures
it; replace the column with the projections before G1.

| Stage                | Dataset                                              | Personas                     | Arms                                   | Paths        | Runs               | ≈ US$                    |
| -------------------- | ---------------------------------------------------- | ---------------------------- | -------------------------------------- | ------------ | ------------------ | ------------------------- |
| 7.0 Pilot            | `final_gpt-6-luna_A_pilot`                         | A00–A07, C0, C1, BL1–BL5   | none, log, reflect                     | base 0–2    | 135                | 0.4                       |
| 7.1 Batch A core     | `final_gpt-6-luna_A`                               | A00–A63, C0, C1, BL1–BL5   | none, log, reflect                     | base 0–9    | 2,130              | 4.9 (pilot cells replay)  |
| 7.2 Replicate        | `final_gpt-6-luna_A_rep1`                          | A00–A63, C0, C1, BL1–BL5   | none                                   | base 0–9    | 710                | 1.6                       |
| 7.3 Batch B          | `final_gpt-6-luna_B`                               | B00–B63, C0, C1             | none                                   | base 0–9    | 660                | 1.5 (C0/C1 replay)        |
| 7.4 Reflection goals | `final_gpt-6-luna_A_goals`                         | A00–A63, C0, C1, BL1–BL5   | + reflect_performance, reflect_persona | base 0–9    | +1,420             | 2.2 (periods 1–5 replay) |
| 7.5 Regimes          | `final_gpt-6-luna_A_{bull,bear,sideways,high_vol}` | A00–A63, C0, C1, BL1–BL5   | none                                   | 5 per regime | 1,420              | 3.2                       |
| 7.6 Cross-model      | `final_gpt-6.2-sol_X`                              | C0, C1, BL1–BL5 + 10 from A | none                                   | base 0–4    | 85                 | 5.7–8.5                  |
|                      |                                                      |                              |                                        |              | **≈ 6,560** | **≈ 20–22**       |

BL1–BL5 are left out of 7.3. Their `none`-arm prompts on base paths 0–9 are identical to those
in 7.1, so in Batch B they would only replay 7.1's replies and add no new data. The total
counts the pilot's runs, which replay in 7.1.

### Phase 2: free checks, then the pilot (G1–G3 for the pilot)

1. `calibrate` on the TEJ data (§5.6), including the regime calibration and its
   measurability check. Record the σ pool summary, df, period, stock count and the regime
   table in the progress note.
2. Dummy runs of every stage; `analyze-final` on the dummy data.
3. Dry run of stage 7.1: put C0, C1, A00 and BL1 in full in the progress
   note, and show the cost projection for G1. Point Victor to the app's Calibration page for G2.
4. **Pilot (7.0).** Its personas and paths are a subset of 7.1, so all its calls replay in 7.1.
   From it, measure: cost per run and mean output tokens (update the projection), invalid /
   fallback / incomplete rates (each should be below ~2% of calls; if not, stop and report),
   and the spread of per-persona DE across paths.
5. **Number of paths.** With 10 paths there are only 10 clusters. From the pilot's spread,
   simulate the minimum detectable ΔDE (80% power, 5% two-sided) for one balanced factor with
   10, 15 and 20 paths. If the MDE at 10 paths is above 0.10, propose 15 or 20 paths for 7.1
   with the extra cost, and let Victor decide. Use a wild cluster bootstrap (Webb weights) for
   every path-clustered test with fewer than 20 clusters.

### Phase 3: Batch A core (G3)

Run 7.1 with `final-viewer` open on the Live progress page (tell Victor the local URL), build
the dataset, run `analyze-final`, run `cache-stats`, publish the gzipped logs, commit results,
published logs and cache. Check: every run `complete`; validity rates as in the pilot; spend vs
projection. Send Victor a
short summary (cells table, the 19-factor ΔDE table and the belief-group table, all produced
by `analyze-final`). This
is the dataset the team analyses.

### Phase 4: extensions (each with its own G3)

- **7.2 Replicate:** same as 7.1, arm `none`, replicate id 1. Threshold set in advance:
  ICC ≥ 0.75 on per-persona DE.
- **7.3 Batch B:** batch B, arm `none`, the **same** 10 base paths as A, so the only difference
  from A's `none` arm is which persona combinations were drawn.
- **7.4 Reflection goals:** a separate dataset, `final_gpt-6-luna_A_goals`, with the two new
  arms only. 7.1's dataset and outputs are frozen before 7.4 starts (commit them, and never
  rebuild `final_gpt-6-luna_A` with extra arms). Periods 1–5 replay from 7.1's cache, since the
  cache key does not depend on the dataset name. The goal comparisons join 7.4 with 7.1's
  `reflect` and `log` arms on persona and path.
- **7.5 Regimes:** four datasets, arm `none`, 5 paths each.
- **7.6 Cross-model:** choose 10 Batch A personas: the 5 with the highest and the 5 with the
  lowest **predicted** DE from the Batch A main-effects model (§8.3, RQ3.1), not the observed
  DE (avoids regression to the mean); add C0, C1 and BL1–BL5. Confirm Sol's price and tier
  before G3.

After each stage: build, analyse, publish the logs, commit results, published logs and cache,
check that the app's results pages show the new stage, update the progress note.

---

## 8. Analysis (`analyze-final`)

### 8.1 Measures

- Counting over position observations: a sold position at a gain is RG, at a loss RL; an unsold
  position at a gain is PG, at a loss PL; positions at exactly their cost are skipped.
  `PGR = RG/(RG+PG)`, `PLR = RL/(RL+PL)`, `DE = PGR − PLR`, `Ratio = PGR/PLR`.
  **Odean:** only months in which that agent sold something. **Barber:** all months with a
  position.
- Pooled cell values sum the counts over runs before dividing.
- **Undefined values.** PGR is undefined when RG + PG = 0 and PLR when RL + PL = 0 (e.g. a
  run with no sale month under Odean counting, or no position ever at a loss). A run or
  persona-path with either undefined has DE missing; it is never set to 0. Per-persona DE
  pools the counts over that persona's paths first, so it is missing only if undefined after
  pooling. Analyses on per persona-path DE (RQ2.1, RQ3.1, RQ3.2) drop missing cells and report
  the share dropped per group and counting method; if more than 10% of a group's cells are
  missing, also report the result on per-persona DE (pooled over paths).
- CIs: path-cluster bootstrap (resample paths with replacement, 2,000 draws, fixed seed). With
  fewer than 20 paths also report the wild cluster bootstrap p-value.
- Raw ΔDE for a factor = pooled DE of personas at level 1 minus level 0. Controlled ΔDE = from
  the regression in §8.2. In the balanced design they should nearly coincide; report both.

### 8.2 Regression (appendix; a short summary in the body)

Two linear probability models on position observations, each fitted once with Odean rows and
once with Barber rows.

**Factor model**, on the 64 balanced personas (C0, C1 and the belief group are not included):

```
sold = a + b·gain + Σ_k c_k·attr_k + Σ_k d_k·(gain × attr_k)
         + Σ_m e_m·arm_m + Σ_m f_m·(gain × arm_m)
         + ret + holding_period + drawdown + ε
```

**Belief model**, on C0 and BL1–BL5 (C0 is the reference):

```
sold = a + b·gain + Σ_j g_j·belief_j + Σ_j h_j·(gain × belief_j)
         + Σ_m e_m·arm_m + Σ_m f_m·(gain × arm_m)
         + ret + holding_period + drawdown + ε
```

d_k, h_j and f_m are the factor, belief and arm effects on the gain–loss selling gap. Standard
errors clustered by path; Holm adjustment within the 19 d_k and within the 5 h_j. Fit each
model pooled and per arm.

**Robustness appendix: 13 specifications.** Same sample and Odean rows as the main model
unless stated. S1 is the main specification; each other one changes one thing.

| Spec | Change from S1                                                                          |
| ---- | --------------------------------------------------------------------------------------- |
| S1   | Main: LPM, the three 7.1 arms (none, log, reflect) pooled, SEs clustered by path        |
| S2   | SEs clustered by persona                                                                |
| S3   | SEs two-way clustered by path and persona                                               |
| S4   | SEs clustered by matched set (persona × path)                                          |
| S5   | Wild cluster bootstrap by path (Webb weights, 9,999 draws) for every p-value            |
| S6   | Drop the `ret` control                                                                |
| S7   | Drop period 15 (end-of-experiment effects)                                              |
| S8   | Drop both `ret` and period 15                                                         |
| S9   | Add period fixed effects                                                                |
| S10  | Logit instead of LPM; report odds ratios and average marginal effects of gain × factor |
| S11  | `none` arm only                                                                       |
| S12  | `log` arm only                                                                        |
| S13  | `reflect` arm only                                                                    |

Each specification is applied to both models. The belief model has only six personas, so S2
and S3 (clustering on persona) cannot be estimated for it; report them as "n/a" and count the
belief rows of the summary out of 11.
For every specification report each d_k and h_j with its p-value and Holm-adjusted p-value,
and the joint Wald tests that all d_k = 0 and that all h_j = 0. The summary table has one row per factor and belief
level: the number of specifications (out of 13) in which the effect has the same sign as S1
and is significant at 5% after Holm, and the range of the estimates across specifications.
Run the set on Batch A (both models), and S1–S10 of the factor model on Batch B. Report it in the appendix only; the body cites
the summary count.

### 8.3 Tables per research question

**RQ1 Reproducibility**

1. Cells: C0, C1 and the pooled balanced personas, by arm: PGR, PLR, DE, Ratio with CIs, Odean
   and Barber. The Barber et al. (2007) individual-investor PGR/PLR ratio as a qualitative
   reference line (from the benchmark file).
2. Share of balanced personas with DE > 0 (pooled over paths), with CI.
3. ΔDE for all 19 factors, PGR and PLR changes shown separately, raw and controlled, Holm p, by
   arm.
4. **Wording test:** for each preference, original vs feelings-only ΔDE side by side, and their
   difference with CI.
5. Belief group: each BL persona's DE minus C0's DE, paired over paths, by arm, with CI and
   Holm p, and the PGR and PLR changes separately. Report these as effects on the C0
   background.
6. Manipulation check: DE(C1) > DE(C0), paired over paths.

**RQ2 Stability** (direction, strength, and the ranking of factor effects)

1. **Replicate (7.2):** ICC(2,1) and Pearson r of per-persona DE, original vs replicate, with
   CI; pass or fail against ICC ≥ 0.75; sign agreement of the 19 factor ΔDE and of the 5
   belief ΔDE (vs C0).
2. **Batch A vs B (`none` arm):** per factor ΔDE in each batch; sign agreement (k of 19);
   Pearson and Lin's concordance of the two ΔDE vectors; factors significant in both.
3. **Regimes:** C0, C1 and pooled DE per regime; per-factor ΔDE and per-belief ΔDE (vs C0) per regime (wide CIs with 5
   paths, so focus on sign and on the correlation with the base ΔDE vector). Bull and bear
   change how many positions are at a gain or a loss, so show PGR and PLR, not only DE.
4. **Memory and reflection goals:** ΔDE of `log` and each reflect arm vs `none`; factor × arm
   and belief × arm interactions.
5. **Cross-model:** Sol vs Luna per-persona DE for the 17 personas (Spearman, sign agreement);
   DE(C1) > DE(C0) on Sol; sign agreement of the 5 belief ΔDE (vs C0) between Sol and Luna.
6. **Stability scorecard:** one row per factor and belief; columns = same sign (and significant
   where powered) in A, B, replicate, each regime, Sol. Belief rows have no B column (the
   belief group is not run in Batch B) and are read as effects on the C0 background. This
   feeds the Prompt Design Guide.

**RQ3 Controllability**

1. **Out-of-sample prediction (key result):** fit a main-effects model of per persona-path DE
   on the 19 factors on Batch A (`none` arm); predict each Batch B persona's DE;
   report slope and R² of observed on predicted, with CIs. A slope near 1 means the knobs add
   up and carry over to new combinations.
2. **Dose–response:** DE against (number of DE-raising factor sentences − number of
   DE-lowering factor sentences), signs taken from Batch A, evaluated on Batch B, with CIs per
   count. Beliefs are not counted (no balanced persona carries one).
3. **Range:** lowest and highest DE among personas (predicted and observed) next to C0 and C1.
4. **Placebo:** `region`'s ΔDE and CI. A non-significant factor is "inconclusive" unless its CI
   lies inside ±0.03; report the Holm MDE alongside.
5. **Memory as a knob:** how much each arm moves DE for high-DE and low-DE personas.

### 8.4 Reasons and lessons

Keyword counts in `reasoning` and `lessons` by factor and arm, produced by code
with the output saved. Describe, never explain mechanisms.

### 8.5 Figures

Cell DE by arm with CIs; forest plot of the 19 ΔDE (A and B side by side, Holm marks, ±0.03
band); original vs feelings-only pairs; BL1–BL5 vs C0 (paired, by arm); A-vs-B ΔDE scatter; predicted vs observed
DE for Batch B; DE by regime; replicate scatter with ICC; Sol vs Luna scatter. One consistent,
colour-blind-safe style.

### 8.6 Outputs

Per dataset `results/<name>/analysis/`, and combined in `results/final/`: `cells.csv`,
`factor_effects.csv` (raw, controlled; by arm, batch, regime), `wording_test.csv`,
`beliefs.csv`, `stability_scorecard.csv`, `replicate_icc.json`, `controllability.csv`,
`regression_*.csv/.txt` (factor and belief models), `robustness_specs.csv` (every coefficient in every specification),
`robustness_summary.csv` (the per-factor count table), `tests.json`, `figures/`, and `results/final/summary.md`: every
headline number with the file it came from, body-level material first (PGR, PLR, DE, regression
summary, significance, economic meaning), full tables flagged as appendix material.

---

## 9. Budget (gate G1)

Proposed config (the cap covers everything in the reply cache):

```yaml
budget:
  cap_usd: 40.00
  stage_limits:
    pilot: 1
    final_A: 10          # 7.1 and 7.4 together
    final_replicate: 5
    final_B: 5
    final_regimes: 5
    final_sol: 10
```

Prices (USD per 1M tokens) go in the config per model; a paid run for a model without prices
stops before any call. `gpt-6-luna` Flex: input 0.05, output 0.25. `gpt-6.2-sol`: confirm
before G3. Report actual spend after each stage. Never raise a limit without Victor.

### 9a Amendment: budget (2026-12-12)

Cap $50. Stage limits cover each group's worst-case projection (`results/projections/stages.json`):
pilot 1, final_A 22, final_replicate 4, final_B 4, final_regimes 8, final_sol 11.

---

## 10. Hand-off deliverables (Phase 5)

1. `results/final/README.md`: what each dataset is, the column dictionary, runs completed,
   spend, how to rebuild everything from the committed cache at $0 (`--replay`).
2. `results/final/summary.md` (§8.6).
3. `docs/prompt-design-guide-draft.md`, for the team to edit, in plain language for a bank:
   which sentences raise or lower the DE and by how much (with CIs); original vs feelings-only
   wording; which beliefs move it, added to the neutral C0 persona; what memory and each reflection goal do; which settings held
   across replicate, batches, regimes and models (the scorecard); how a bank could calibrate with
   its own client data (pick sentences whose predicted DE matches a client segment's measured
   PGR/PLR, then confirm on fresh paths). Every number cites its results file.
4. Methods notes in the same draft: the balanced design and why it removes chance correlation;
   same paths across groups; C0/C1 as controls; the belief group as matched comparisons with
   C0; replicate and Batch B as stability tests; path
   clustering; Odean and Barber counting; the benchmark as qualitative only; limitations
   (aliased persona × persona interactions, few path clusters, compliance is not psychology,
   TEJ period used, contradictory factor combinations, belief effects measured on the C0
   background only and not crossed with the factors).
5. `README.md` (setup, commands, data inputs, replay), `AI_USE_LOG.md`, progress note.
6. The Streamlit app (§4.5) with every page filled from the final results, ready to deploy
   (deploy only when Victor says so). It is the main way the team and reviewers browse the
   setup, data and results, and can be linked from the replication package.

Not part of this plan: writing the report, choosing its language, business use-case research,
slides.

---

## 11. Risks

| Risk                                                                                                | Handling                                                                                   |
| --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| TEJ export late                                                                                     | Stop and ask Victor; a shorter period is recorded as a limitation.                         |
| Feelings-only sentences still read as trading rules                                                 | Written to the rule in §5.4; originals kept for comparison.                               |
| Data-derived bull/bear drift too steep for PGR or PLR to be measured                                | Measurability check in §5.6; quartile-boundary alternative offered at G2.                 |
| Few path clusters (10, or 5 in regimes)                                                             | Wild cluster bootstrap; pilot-based paths check; honest CIs.                               |
| Contradictory combinations (e.g. professional + rarely trades; 30 years old + 20 years' experience) | Inherent to a factorial; effects are averages over the other factors; note in limitations. |
| Flex queueing, 503s                                                                                 | Retry policy; start Batch A early; path-major grid keeps a partial run balanced.           |
| Fatal API error or budget stop mid-run                                                              | Fix and re-run; completed calls replay at $0.                                              |
| Sol tier or price differs                                                                           | Re-project before G3; run on the standard tier if needed.                                  |
| Replicate overwrites data                                                                           | Dataset names include the replicate id; tested before 7.2.                                 |
| Two people paying for the same calls                                                                | One person runs each paid stage; pull before, commit the cache after.                      |

---

## 12. Checklist

- [x] Phase 1: package, config, tests, dummy runs of every stage, `analyze-final` recovers the dummy signs
- [x] Streamlit app: live, setup, design, prompt explorer, run inspector and dataset pages before the pilot; results pages before Meeting 4
- [x] TEJ export in `data/raw/allcompany_20y.csv`, universe: all common stocks, TSE and OTC, listed and delisted (§5.6); `calibrate` (base + regimes, measurability check)
- [x] Phase 2: dry run; G1 budget; G2 calibrated regime parameters; pilot 7.0; paths decision
- [x] 7.1 Batch A core → dataset to the team, 7.1 outputs frozen
- [x] 7.2 replicate · 7.3 Batch B · 7.4 reflection goals
- [x] 7.5 regimes (bull, bear, sideways, high_vol) · bare stages (§5.4c) · 7.6 Sol (110 of 110 runs, $6.16 of its $10 limit)
- [x] `analyze-final` on everything; `results/final/` complete
- [x] Hand-off documents (§10); `AI_USE_LOG.md`; progress note; commits
