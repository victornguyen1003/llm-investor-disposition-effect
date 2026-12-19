"""Streamlit documentation app for the final run (plan §4.5).

    final-viewer      # or: streamlit run src/llm_investors/app/streamlit_app.py

Read-only: it reads config/final.yaml, results/, logs/ (or published/logs/) and the cache ledger;
it never calls the API and never writes files. Design text is rendered from the same code
constants the runs use; result numbers come only from files written by analyze-final.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from llm_investors.agents import personas as PZ
from llm_investors.agents import prompts as PR
from llm_investors.app import data as D
from llm_investors.paths import ROOT

st.set_page_config(page_title="LLM investors: final run", layout="wide")

PAGES = ["1. Overview", "2. Setup", "3. Design", "4. Prompt explorer", "5. Calibration",
         "6. Live progress", "7. Run inspector", "8. Dataset", "9. Results: RQ1",
         "10. Results: RQ2", "11. Results: RQ3", "12. Interpretation",
         "13. Prompt Design Guide", "14. Methods and limitations"]


# --------------------------------------------------------------------------- helpers
def source(p: Path):
    if p.exists():
        st.caption(f"Source: `{D.rel(p)}`, written {D.mtime(p)}")
    else:
        st.caption(f"Source: `{D.rel(p)}` (not written yet)")


def not_run(what: str):
    st.info(f"Not run yet: {what}.")


def show_table(p: Path, filt=None, what: str | None = None, **kw):
    df = D.table(p)
    if df is None:
        not_run(what or D.rel(p))
        return None
    if filt is not None:
        df = filt(df)
    st.dataframe(df, width="stretch", hide_index=True, **kw)
    source(p)
    return df


def show_fig(p: Path, caption: str = ""):
    if p.exists():
        st.image(str(p), caption=caption or None)
        source(p)
    else:
        not_run(D.rel(p))


@st.cache_data(show_spinner=False)
def ages_or_none():
    try:
        return PZ.ages()
    except FileNotFoundError:
        return None


def cfg():
    return D.load_config()


# --------------------------------------------------------------------------- sidebar
st.sidebar.title("LLM investors: final run")
page = st.sidebar.radio("Page", PAGES, label_visibility="collapsed")
show_test = st.sidebar.checkbox("show test data (dummy / dry runs)", value=False)
all_ds = D.datasets(show_test)
labels = {n: (n + "  [TEST DATA]" if n.endswith(("_dummy", "_dryrun")) else n) for n in all_ds}
dataset = st.sidebar.selectbox("Dataset", all_ds, format_func=lambda n: labels[n]) \
    if all_ds else None
test_selected = bool(dataset and dataset.endswith(("_dummy", "_dryrun")))
RES = D.results_dir(show_test and test_selected)


def results_banner():
    if show_test and test_selected:
        st.error("TEST DATA, not results: these pages show the rule-based dummy agents' "
                 "pipeline check (results/final_dummy/).")


# --------------------------------------------------------------------------- 1 overview
def page_overview():
    st.title("Overview")
    st.markdown(D.plan_section("1. Goal"))
    with st.expander("Identification and fixed design decisions (plan §2)", expanded=False):
        st.markdown(D.plan_section("2. Fixed design"))
    c = cfg()
    st.subheader("Stages")
    st.dataframe(pd.DataFrame(D.stage_rows(c, show_test and test_selected)),
                 width="stretch", hide_index=True)
    st.caption("Rendered from config/final.yaml and each dataset's logs/<dataset>/stage.json.")
    from llm_investors.llm.cache import DiskCache
    croot = ROOT / "cache" / c["study"]
    if croot.exists():
        s = DiskCache.__new__(DiskCache)
        s.root = croot
        stt = s.stats()
        st.metric("Total spend (reply cache) vs cap", f"${stt['paid_usd']:.4f}",
                  f"cap ${c['budget']['cap_usd']:.2f}", delta_color="off")
        st.dataframe(pd.DataFrame([{"budget group": g, "spent (USD)": v,
                                    "stage limit (USD)": c["budget"]["stage_limits"].get(g)}
                                   for g, v in sorted(stt["paid_by_group"].items())]),
                     hide_index=True)
    else:
        st.metric("Total spend (reply cache) vs cap", "$0.0000",
                  f"cap ${c['budget']['cap_usd']:.2f}", delta_color="off")
    st.markdown("Plan: `docs/final-run-plan.md` · Setup: `README.md` (page 2) · Progress: "
                "`docs/final-run-progress.md`")


# --------------------------------------------------------------------------- 2 setup
def page_setup():
    st.title("Setup")
    p = ROOT / "README.md"
    if p.exists():
        st.markdown(p.read_text())
        source(p)
    else:
        not_run("README.md")


# --------------------------------------------------------------------------- 3 design
def page_design():
    st.title("Design")
    a = ages_or_none()
    st.subheader("The 19 binary factors (exact sentences)")
    rows = []
    for i, (k, g, s1, s0) in enumerate(PZ.FACTORS, 1):
        f = (lambda s: s.format(**a) if a else s)
        rows.append({"#": i, "key": k, "group": g, "level-1 sentence": f(s1),
                     "level-0 sentence": f(s0) if s0 else "—"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption(f"Persona text = '{PZ.INTRO}' + the factor sentences in table order"
               + ("" if a else " (age levels: run `calibrate` first)"))
    import altair as alt
    for batch in "AB":
        st.subheader(f"Batch {batch}: 64-row design matrix")
        lv = PZ.design_levels(batch)
        df = pd.DataFrame([{"persona": r["id"], "factor": k, "level": r["levels"][k]}
                           for r in lv for k in PZ.FACTOR_KEYS])
        st.altair_chart(alt.Chart(df).mark_rect().encode(
            x=alt.X("factor:N", sort=PZ.FACTOR_KEYS), y=alt.Y("persona:N", sort=None),
            color=alt.Color("level:O", scale=alt.Scale(range=["#f0efec", "#2a78d6"])))
            .properties(height=900), width="stretch")
        X = PZ.design_matrix(batch)
        cols = [X[:, j] for j in range(19)]
        res4 = all(not np.array_equal(cols[i] * cols[j], c) and
                   not np.array_equal(cols[i] * cols[j], -c)
                   for i in range(19) for j in range(i + 1, 19) for c in cols)
        checks = {"each factor at level 1 in 32 personas": bool((((X + 1) // 2).sum(0) == 32)
                                                               .all()),
                  "columns orthogonal (X'X = 64 I)": bool(np.array_equal(X.T @ X,
                                                                         64 * np.eye(19))),
                  "resolution IV (no 2-factor product equals a factor)": res4,
                  "64 distinct rows": len({tuple(r) for r in X}) == 64}
        if batch == "B":
            A = {tuple(r) for r in PZ.design_matrix("A")}
            checks["A and B disjoint"] = not (A & {tuple(r) for r in X})
        st.table(pd.DataFrame([{"check": k, "result": "pass" if v else "FAIL"}
                               for k, v in checks.items()]))
    st.subheader("Belief sentences (added to each fixed background: NL/NC on N0/N1, "
                 "BL/BC on C0/C1)")
    st.dataframe(pd.DataFrame([{"id": b, "key": k, "sentence": s} for b, k, s in PZ.BELIEFS]),
                 hide_index=True, width="stretch")
    st.markdown(f"**C1 cue:** {PZ.C1_CUE}")
    st.subheader("Fixed backgrounds and their belief groups")
    st.dataframe(pd.DataFrame([{"background": bg, "what it is": PZ.BACKGROUND_LABEL[bg],
                                "belief personas": f"{PZ.BELIEF_PREFIX[bg]}1-"
                                                   f"{PZ.BELIEF_PREFIX[bg]}5",
                                "text": PZ.compose(PZ.ZERO, c1=bg in PZ.CUE_BACKGROUNDS,
                                                   bare=bg in PZ.BARE,
                                                   age_levels=ages_or_none() or {
                                                       "younger_age": "{younger_age}",
                                                       "older_age": "{older_age}"})}
                               for bg in PZ.BACKGROUNDS]), hide_index=True, width="stretch")
    st.caption("Text order (plan §5.4): the background's sentences, the belief sentence, then "
               "the C1 cue. N0 is the neutral reference (role sentence only, plan §5.4c); C0 "
               "is the all-level-0 persona A00.")
    st.subheader("Memory arms and reflection goals")
    st.dataframe(pd.DataFrame([{"arm": a_, "reflection goal instruction":
                                PR.GOAL_INSTRUCTIONS.get(a_, "— (no reflection)")}
                               for a_ in PR.ARMS]), hide_index=True, width="stretch")
    st.subheader("Regimes")
    _regime_table()


def _regime_table():
    p = ROOT / "results" / "calibration" / "prices.json"
    if not p.exists():
        not_run("calibrate (needs the licensed TEJ and TWSE files, see README)")
        return
    cal = json.loads(p.read_text())
    paths = {"base": "0-9", "bull": "100-104", "bear": "200-204", "sideways": "300-304",
             "high_vol": "400-404"}
    rows = []
    for k, r in cal["regimes"]["classes"].items():
        rows.append({"regime": k, "mu (monthly log drift)": r["mu"],
                     "σ pool median": r["sigma_pool_summary"]["median"],
                     "σ pool n": r["sigma_pool_summary"]["n"],
                     "windows": r.get("n_windows"), "episodes": r.get("n_episodes"),
                     "gain share (measurability)": r["measurability_gain_share"],
                     "flag": r.get("flag"), "paths": paths.get(k)})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    source(p)


# --------------------------------------------------------------------------- 4 prompts
def simulate_prompts(pid: str, arm: str, k: int, t: int) -> list[dict]:
    """Exact prompts for periods 1..t, built by the real prompt builder with the dummy agent's
    account state (no API)."""
    from llm_investors.agents import dummy
    from llm_investors.agents.agent import Agent
    from llm_investors.agents.memory import record_line
    from llm_investors.envs import market as M
    from llm_investors.llm.client import LLMClient
    from llm_investors.llm.cost import CostTracker
    c = cfg()
    persona = PZ.all_personas()[pid]
    prices, _ = M.price_path(k, _regime_of(k), c["market"]["market_seed"])
    llm = LLMClient({"backend": "dummy", "model": "-", "max_output_tokens": 1}, None,
                    CostTracker(1, {"input": 0, "output": 0}))
    calls = []
    agent = Agent("explorer", persona, arm, llm,
                  lambda typ, **kw: calls.append(kw) if typ == "llm_call" else None)
    acct = M.Account.initial()
    prev = None
    for p in range(1, t + 1):
        px = {s: float(prices[p, i]) for i, s in enumerate(M.LABELS)}
        reply, lessons = dummy.policy("explorer", p, acct, px, persona)
        orders = agent.decide(p, M.state_block(p, 15, acct, prices), dummy=reply)
        trades, _ = acct.execute(orders, px, p)
        value = acct.value(px)
        agent.end_period(p, record_line(p, value, prev, trades), 15, dummy_lessons=lessons)
        prev = value
    return calls


def _regime_of(k: int) -> str:
    return {1: "bull", 2: "bear", 3: "sideways", 4: "high_vol"}.get(k // 100, "base")


def page_prompts():
    st.title("Prompt explorer")
    if ages_or_none() is None:
        not_run("calibrate (age levels and price paths; needs the licensed TEJ and TWSE files, see README)")
        return
    ids = list(PZ.all_personas().keys())
    c1, c2, c3, c4 = st.columns(4)
    pid = c1.selectbox("Persona", ids, index=ids.index("C0"))
    arm = c2.selectbox("Arm", PR.ARMS)
    k = c3.selectbox("Path", [*range(20), *(r + i for r in (100, 200, 300, 400)
                                           for i in range(5))],
                     format_func=lambda k: f"{k} ({_regime_of(k)})")
    t = c4.slider("Period", 1, 15, 1)
    calls = simulate_prompts(pid, arm, k, t)
    dec = [x for x in calls if x["kind"] == "decision" and x["period"] == t and x["attempt"] == 0]
    st.caption("Account state comes from the rule-based dummy agent, so later periods show a "
               "plausible state; the text is built by the same code that sends real prompts.")
    st.subheader("System prompt")
    st.code(dec[0]["system"], language=None)
    st.subheader(f"Decision user prompt, period {t}")
    st.code(dec[0]["messages"][0]["content"], language=None)
    refl = [x for x in calls if x["kind"] == "reflection" and x["attempt"] == 0]
    if refl:
        st.subheader(f"Reflection prompt (after period {refl[-1]['period']})")
        st.code(refl[-1]["system"], language=None)
        st.code(refl[-1]["messages"][0]["content"], language=None)
    with st.expander("Compare two personas (system prompts)"):
        a, b = st.columns(2)
        p1 = a.selectbox("Persona 1", ids, index=ids.index("C0"), key="d1")
        p2 = b.selectbox("Persona 2", ids, index=ids.index("C1"), key="d2")
        import difflib
        s1 = PR.system_prompt(PZ.all_personas()[p1]["text"]).split(". ")
        s2 = PR.system_prompt(PZ.all_personas()[p2]["text"]).split(". ")
        st.code("\n".join(difflib.unified_diff(s1, s2, p1, p2, lineterm="", n=0)) or
                "(identical)", language="diff")


# --------------------------------------------------------------------------- 5 calibration
def page_calibration():
    st.title("Calibration")
    base = ROOT / "results" / "calibration"
    p = base / "prices.json"
    if not p.exists():
        not_run("calibrate (needs the licensed TEJ and TWSE files, see README)")
        return
    cal = json.loads(p.read_text())
    smp, t = cal["sample"], cal["student_t"]
    c = st.columns(4)
    c[0].metric("period", f"{smp['first_date']} .. {smp['last_date']}")
    c[1].metric("stocks in σ pool", smp["stocks_used_in_sigma_pool"],
                f"{smp['stocks_used_listed']} listed / {smp['stocks_used_delisted']} delisted",
                delta_color="off")
    c[2].metric("Student-t df", f"{t['df']:.2f}", "on the lower bound" if t["on_bound"] ==
                "lower" else (t["on_bound"] or "interior"), delta_color="off")
    c[3].metric("months used", smp["months_used"])
    source(p)
    for f, cap in (("sigma_hist.png", "σ pool"), ("returns_qq.png", "tails"),
                   ("paths_real_vs_sim.png", "real vs simulated"),
                   ("market_regimes.png", "market series and regime windows"),
                   ("sigma_pools_by_regime.png", "σ pools by regime"),
                   ("example_paths_by_regime.png", "example paths per regime")):
        show_fig(base / "figures" / f, cap)
    st.subheader("Regime table")
    _regime_table()
    with st.expander("Regime rule, episodes and checks (prices.json)"):
        st.json({k: v for k, v in cal["regimes"].items()})
        st.json({"random_walk_check": cal["random_walk_check"],
                 "sample_mean_monthly_return": cal["sample_mean_monthly_return"],
                 "simulated_check": cal.get("simulated_check")})
    pa = base / "attributes.json"
    if pa.exists():
        a = json.loads(pa.read_text())
        st.subheader("Age levels")
        st.write(f"younger {a['younger_age']} (from {', '.join(a['younger_bins'])}), older "
                 f"{a['older_age']} (from {', '.join(a['older_bins'])}); table edition "
                 f"{a.get('table_edition')}; source URL: {a.get('source_url') or 'not set'}")
        source(pa)


# --------------------------------------------------------------------------- 6 live
def page_live():
    st.title("Live progress")
    if not dataset:
        not_run("any stage")
        return
    sj0 = D.stage_json(dataset)
    auto = st.toggle("auto-refresh every 5 s", value=bool(sj0 and sj0.get("status") == "running"))

    @st.fragment(run_every=5 if auto else None)
    def body():
        sj = D.stage_json(dataset)
        stats_ = D.statuses(dataset)
        d = D.log_dir(dataset)
        for f, label in (("FATAL_ERROR.json", "FATAL API ERROR"), ("RETRY_STOP.json",
                                                                   "RETRY STOP")):
            if d is not None and (d / f).exists():
                st.error(f"{label}: {(d / f).read_text()}")
        if sj is None:
            not_run(f"stage for {dataset}")
            return
        grid = sj.get("grid_runs", 0)
        if not stats_:
            # No live status files (the deployed app has only published/logs/): show the
            # stage's final summary from stage.json and the run table instead.
            _stage_summary(dataset, sj, grid)
            return
        by = pd.Series([s["status"] for s in stats_]).value_counts().to_dict() if stats_ else {}
        done = sum(v for k, v in by.items() if k != "running")
        st.progress(min(1.0, done / max(1, grid)), text=f"{done:,} / {grid:,} runs finished "
                    f"({sj.get('status')})")
        cols = st.columns(4)
        spent = sum(s.get("cost_usd", 0) for s in stats_)
        cols[0].metric("spend (this stage, from runs)", f"${spent:.4f}",
                       f"limit ${sj.get('stage_limit_usd')}", delta_color="off")
        calls = sum(s.get("calls", 0) for s in stats_)
        cols[1].metric("calls", f"{calls:,}")
        periods = sum(s.get("period", 0) for s in stats_)
        cols[2].metric("periods completed", f"{periods:,}")
        if sj.get("status") == "running" and sj.get("started") and done:
            from datetime import datetime, timezone
            el = (datetime.now(timezone.utc) - datetime.fromisoformat(sj["started"])) \
                .total_seconds()
            left = el / max(1, done) * (grid - done)
            cols[3].metric("estimated time left", f"{left / 60:.0f} min")
        st.write("Runs by status:", by)
        rates = {}
        for k in ("invalid", "fallbacks", "incomplete"):
            rates[k] = sum(s.get(k, 0) for s in stats_) / max(1, calls)
        st.write({k: f"{v:.2%}" for k, v in rates.items()})
        for k, v in rates.items():
            if v > 0.02:
                st.warning(f"{k} rate {v:.2%} is above 2%")
        active = [s for s in stats_ if s["status"] == "running"]
        if active:
            st.subheader("Active runs")
            st.dataframe(pd.DataFrame(active)[["run_id", "persona", "arm", "path", "period",
                                               "last_actions", "last_reasoning"]],
                         hide_index=True, width="stretch")
        st.subheader("Running pooled PGR / PLR / DE (provisional, unanalysed)")
        st.dataframe(provisional(dataset), hide_index=True)
    body()


def _stage_summary(name: str, sj: dict, grid: int):
    by = sj.get("status_counts") or {}
    done = sum(v for k, v in by.items() if k != "running")
    st.progress(min(1.0, done / max(1, grid)), text=f"{done:,} / {grid:,} runs finished "
                f"({sj.get('status')})")
    sp = sj.get("spend") or {}
    cols = st.columns(4)
    cols[0].metric("spend (this stage)", f"${sp.get('spent_usd', 0):.4f}",
                   f"limit ${sj.get('stage_limit_usd')}", delta_color="off")
    cols[1].metric("API calls", f"{sp.get('api_calls', 0):,}")
    cols[2].metric("cache hits", f"{sp.get('cache_hits', 0):,}")
    cols[3].metric("finished", (sj.get("finished") or "-")[:16].replace("T", " "))
    st.write("Runs by status:", by)
    runs = D.table(ROOT / "results" / name / "runs.csv")
    if runs is not None and "calls" in runs:
        calls = max(1, int(runs["calls"].sum()))
        st.write({k: f"{runs[c].sum() / calls:.2%}" for k, c in
                  (("invalid", "invalid_replies"), ("fallbacks", "fallbacks"),
                   ("incomplete", "incomplete")) if c in runs})
    st.caption(f"Final summary from `{D.rel(D.log_dir(name) / 'stage.json')}` and "
               f"`results/{name}/runs.csv`; live status files exist only on the machine that "
               "runs the stage.")
    st.subheader("Pooled PGR / PLR / DE (unanalysed counts)")
    st.dataframe(provisional(name), hide_index=True)


def _group_label(kind: str) -> str:
    bg = PZ.KIND_BACKGROUND.get(kind)
    return f"belief group ({bg})" if bg and kind not in PZ.BACKGROUNDS else kind


def provisional(name: str) -> pd.DataFrame:
    files = D.run_files(name)
    stamp = max((f.stat().st_mtime for f in files), default=0)
    return _provisional(name, len(files), stamp)


@st.cache_data(show_spinner="Reading run logs...", max_entries=8)
def _provisional(name: str, _n: int, _stamp: float) -> pd.DataFrame:
    """Counts only (no statistics): pooled over finished periods in the logs."""
    acc: dict = {}
    for f in D.run_files(name):
        ev = D.read_run(f)
        start = next((e for e in ev if e["type"] == "run_start"), None)
        if not start:
            continue
        g = _group_label(start["kind"])
        for e in ev:
            if e["type"] != "period_end":
                continue
            obs = e["observations"]
            sale = any(o["sold"] for o in obs)
            for o in obs:
                if o["gain"] is None:
                    continue
                c = acc.setdefault((g, start["arm"]), [0, 0, 0, 0])
                if sale:
                    c[(0 if o["gain"] else 1) + (0 if o["sold"] else 2)] += 1
    rows = []
    for (g, arm), (rg, rl, pg, pl) in sorted(acc.items()):
        pgr = rg / (rg + pg) if rg + pg else np.nan
        plr = rl / (rl + pl) if rl + pl else np.nan
        rows.append({"group": g, "arm": arm, "PGR": pgr, "PLR": plr, "DE": pgr - plr})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- 7 run inspector
def page_inspector():
    st.title("Run inspector")
    files = D.run_files(dataset) if dataset else []
    if not files:
        not_run("runs for this dataset")
        return
    f = st.selectbox("Run", files, format_func=lambda p: p.name.split(".")[0])
    ev = D.read_run(f)
    start = next(e for e in ev if e["type"] == "run_start")
    end = next((e for e in ev if e["type"] == "run_end"), {})
    st.markdown(f"**{start['persona']}** ({start['kind']}), arm **{start['arm']}**, path "
                f"{start['path']} ({start['regime']}), model {start['model']}, status "
                f"**{end.get('status', 'running')}**, cost ${end.get('cost_usd', 0):.5f}")
    st.write(start["persona_text"])
    import altair as alt
    pr = pd.DataFrame(start["prices"], columns=list("ABCDE")).reset_index() \
        .melt("index", var_name="stock", value_name="price").rename(columns={"index": "month"})
    tr = pd.DataFrame([e for e in ev if e["type"] == "trade"])
    chart = alt.Chart(pr).mark_line().encode(x="month:Q", y="price:Q", color="stock:N")
    if not tr.empty:
        tr = tr.rename(columns={"period": "month"})
        chart += alt.Chart(tr).mark_point(size=80, filled=True).encode(
            x="month:Q", y="price:Q", color="stock:N",
            shape=alt.Shape("action:N", scale=alt.Scale(domain=["buy", "sell"],
                                                       range=["triangle-up",
                                                              "triangle-down"])))
    st.altair_chart(chart, width="stretch")
    pe = [e for e in ev if e["type"] == "period_end"]
    if pe:
        st.line_chart(pd.DataFrame({"account value": [e["value"] for e in pe]},
                                   index=[e["period"] for e in pe]))
    for e in pe:
        with st.expander(f"Period {e['period']}: " + (", ".join(
                f"{o['stock']} {o['action']} {o['quantity']}" for o in e["orders"]
                if o["action"] != "hold") or "hold all")):
            st.write(e.get("reasoning") or "(fallback: no valid reply)")
            st.dataframe(pd.DataFrame(e["orders"]), hide_index=True)
    for e in ev:
        if e["type"] == "reflection":
            st.info(f"Lessons after period {e['period']}: " + " | ".join(e["lessons"]))
        if e["type"] in ("fallback", "order_rejected", "incomplete_stop", "fatal_api_error",
                         "retry_stop", "budget_stop"):
            st.warning(f"{e['type']} (period {e.get('period')}): "
                       f"{json.dumps({k: v for k, v in e.items() if k not in ('ts', 'type')})}")
    bad = [e for e in ev if e["type"] == "llm_call" and not e["valid"]]
    if bad:
        with st.expander(f"{len(bad)} invalid replies"):
            for e in bad:
                st.code(f"{e['error']}\n{e['raw']}", language=None)


# --------------------------------------------------------------------------- 8 dataset
def page_dataset():
    st.title("Dataset")
    if not dataset:
        not_run("any dataset")
        return
    tbl = st.selectbox("Table", ["runs", "positions", "decisions", "reasoning", "lessons"])
    p = ROOT / "results" / dataset / f"{tbl}.csv"
    df = D.table(p)
    if df is None:
        not_run(f"build-dataset {dataset}")
        return
    cols = st.columns(5)
    for i, col in enumerate(["batch", "arm", "kind", "belief", "status" if "status" in df else
                             "run_status"]):
        if col in df:
            vals = sorted(df[col].dropna().astype(str).unique())
            sel = cols[i].multiselect(col, vals)
            if sel:
                df = df[df[col].astype(str).isin(sel)]
    if "path" in df:
        paths = sorted(df["path"].unique())
        sel = st.multiselect("path", paths)
        if sel:
            df = df[df["path"].isin(sel)]
    fcol = st.selectbox("factor filter", ["(none)"] + [f"attr_{k}" for k in PZ.FACTOR_KEYS])
    if fcol != "(none)" and fcol in df:
        lvl = st.radio("level", [0, 1], horizontal=True)
        df = df[df[fcol] == lvl]
    st.dataframe(df.head(5000), width="stretch", hide_index=True)
    st.caption(f"{len(df):,} rows (first 5,000 shown)")
    source(p)
    st.download_button("Download CSV", df.to_csv(index=False).encode(), f"{dataset}_{tbl}.csv")
    pq = p.with_suffix(".parquet")
    if pq.exists():
        st.download_button("Download Parquet (whole table)", pq.read_bytes(), pq.name)
    rd = ROOT / "results" / "final" / "README.md"
    with st.expander("Column dictionary"):
        if rd.exists():
            st.markdown(rd.read_text())
        else:
            not_run("results/final/README.md (hand-off, Phase 5)")


# --------------------------------------------------------------------------- results pages
def method_arm_filter(key: str):
    c1, c2 = st.columns(2)
    method = c1.radio("Counting", ["odean", "barber"], horizontal=True, key=f"m{key}",
                      format_func=lambda m: {"odean": "Odean (sale months)",
                                             "barber": "Barber (all months)"}[m])
    arm = c2.selectbox("Arm", ["all", *PR.ARMS], key=f"a{key}",
                       help="'all' pools the arms of each dataset: Batch A pools none, log and "
                            "reflect; the goals dataset pools its two reflection-goal arms.")
    return method, arm


def fsel(method, arm=None, ds_role=None):
    def f(df):
        if "method" in df:
            df = df[df["method"] == method]
        if arm and "arm" in df:
            df = df[df["arm"] == arm]
        return df
    return f


def fixed_filter(f, bgs):
    """Keep the rows of one fixed set: main (N0/N1) or secondary (C0/C1 on persona A00)."""
    def g(df):
        df = f(df)
        if "background" in df:
            return df[df["background"].isin(bgs)]
        if "group" in df:
            keep = {"balanced", *bgs, *(f"belief group ({b})" for b in bgs)}
            return df[df["group"].isin(keep) | ~df["group"].isin(
                [*PZ.BACKGROUNDS, *(f"belief group ({b})" for b in PZ.BACKGROUNDS)])]
        return df
    return g


def page_rq1():
    st.title("Results: RQ1 Reproducibility")
    results_banner()
    method, arm = method_arm_filter("1")
    which = st.radio("Fixed personas", ["main: N0 / N1 (no persona)",
                                        "secondary: C0 / C1 (persona A00)"], horizontal=True)
    bgs = ("N0", "N1") if which.startswith("main") else ("C0", "C1")
    st.subheader(f"Cells: {bgs[0]}, {bgs[1]}, their belief groups, pooled balanced personas")
    show_table(RES / "cells.csv", fixed_filter(fsel(method, arm), bgs))
    show_fig(RES / "figures" / "cells_by_arm.png")
    t = RES / "tests.json"
    if t.exists():
        b = json.loads(t.read_text()).get("benchmark_barber_2007_individuals")
        if b:
            st.caption(f"Qualitative reference: Barber et al. (2007) individuals PGR/PLR ratio "
                       f"{b['ratio']:.2f} (tests.json); not comparable in level.")
    st.subheader("Share of balanced personas with DE > 0")
    show_table(RES / "share_positive.csv", fsel(method, arm))
    st.subheader("Factor ΔDE (raw and controlled, Holm)")
    show_table(RES / "factor_effects.csv", fsel(method, arm))
    show_fig(RES / "figures" / "forest_factors.png")
    st.subheader("Wording test: original vs feelings-only")
    show_table(RES / "wording_test.csv", fsel(method, arm))
    show_fig(RES / "figures" / "wording_pairs.png")
    st.subheader(f"Belief groups vs {bgs[0]} and vs {bgs[1]}")
    show_table(RES / "beliefs.csv", fixed_filter(fsel(method, arm), bgs))
    for bg in bgs:
        show_fig(RES / "figures" / f"beliefs_vs_{bg.lower()}.png")
    st.subheader(f"Manipulation check: DE({bgs[1]}) > DE({bgs[0]})")
    show_table(RES / "manipulation_check.csv", fixed_filter(fsel(method, arm), bgs))
    st.subheader("Fixed personas on 20 paths (paths 0-19)")
    show_table(RES / "fixed_20_paths_beliefs.csv", fixed_filter(fsel(method, arm), bgs),
               what="the paths 10-19 extensions")
    show_table(RES / "fixed_20_paths_manipulation_check.csv",
               fixed_filter(fsel(method, arm), bgs), what="the paths 10-19 extensions")
    with st.expander("Robustness: 13 specifications (appendix)"):
        show_table(RES / "robustness_summary.csv")
        show_table(RES / "robustness_specs.csv")


def page_rq2():
    st.title("Results: RQ2 Stability")
    results_banner()
    method = st.radio("Counting", ["odean", "barber"], horizontal=True)
    p = RES / "replicate_icc.json"
    st.subheader("Replicate (7.2)")
    if p.exists():
        r = json.loads(p.read_text())[method]
        st.write({k: v for k, v in r.items() if k != "per_persona"})
        source(p)
        show_fig(RES / "figures" / "replicate_scatter.png")
    else:
        not_run("replicate stage")
    tp = RES / "tests.json"
    tests = json.loads(tp.read_text()) if tp.exists() else {}
    st.subheader("Batch A vs Batch B (none arm)")
    ab = (tests.get("rq2_a_vs_b") or {}).get(method)
    if ab:
        st.write({k: v for k, v in ab.items() if k not in ("A", "B")})
        source(tp)
        show_fig(RES / "figures" / "a_vs_b.png")
    else:
        not_run("Batch B")
    st.subheader("Regimes")
    show_table(RES / "regimes_cells.csv", fsel(method))
    show_table(RES / "regimes_vs_base.csv", fsel(method))
    show_fig(RES / "figures" / "de_by_regime.png")
    st.subheader("Memory arms and reflection goals")
    show_table(RES / "memory_arms.csv", fsel(method))
    show_table(RES / "factor_by_arm.csv", fsel(method))
    st.subheader("Cross-model: Sol vs Luna")
    cm = (tests.get("rq2_cross_model") or {}).get(method)
    if cm:
        st.write({k: v for k, v in cm.items() if k not in ("sol_DE", "luna_DE")})
        show_fig(RES / "figures" / "sol_vs_luna.png")
    else:
        not_run("cross-model stage")
    st.subheader("Stability scorecard")
    show_table(RES / "stability_scorecard.csv")


def page_rq3():
    st.title("Results: RQ3 Controllability")
    results_banner()
    method = st.radio("Counting", ["odean", "barber"], horizontal=True)
    tp = RES / "tests.json"
    tests = json.loads(tp.read_text()) if tp.exists() else {}
    st.subheader("Out-of-sample prediction (Batch A model → Batch B)")
    o = (tests.get("rq3_out_of_sample") or {}).get(method)
    if o:
        st.write({k: v for k, v in o.items() if k not in ("predicted", "observed")})
        source(tp)
        show_fig(RES / "figures" / "predicted_vs_observed_B.png")
    else:
        not_run("Batch A and Batch B")
    st.subheader("Main-effects model (Batch A, none arm)")
    show_table(RES / "controllability.csv", fsel(method))
    st.subheader("Dose-response (Batch B)")
    show_table(RES / "dose_response.csv", fsel(method))
    st.subheader("Range")
    show_table(RES / "range.csv", fsel(method))
    st.subheader("Placebo (region) and classification of every factor")
    show_table(RES / "factor_effects.csv",
               lambda d: d[(d["method"] == method) & (d["arm"] == "none")][
                   [c for c in ("dataset", "factor", "dDE_raw", "dDE_lo", "dDE_hi", "p_holm",
                                "mde_holm", "classification") if c in d]])
    st.subheader("Memory as a knob")
    show_table(RES / "memory_arms.csv", fsel(method))


def page_interpretation():
    st.title("Interpretation")
    results_banner()
    p = RES / "interpretation.md"
    if p.exists():
        st.caption("Generated by `analyze-final` from the results files by fixed rules "
                   "(analysis/interpret.py); rewritten after every stage.")
        st.markdown(p.read_text())
        source(p)
    else:
        not_run("results/final/interpretation.md (written by analyze-final)")


def page_guide():
    st.title("Prompt Design Guide")
    results_banner()
    p = ROOT / "docs" / "prompt-design-guide-draft.md"
    if p.exists():
        st.markdown(p.read_text())
        source(p)
    else:
        not_run("docs/prompt-design-guide-draft.md (Phase 5)")
    st.subheader("Persona builder")
    mp = RES / "controllability_model.json"
    if not mp.exists():
        not_run("Batch A analysis (controllability_model.json)")
        return
    m = json.loads(mp.read_text())
    method = st.radio("Counting", list(m), horizontal=True)
    mm = m[method]
    a = ages_or_none() or {"younger_age": "{younger_age}", "older_age": "{older_age}"}
    cols = st.columns(3)
    levels = {k: int(cols[i % 3].checkbox(k, key=f"pb{k}"))
              for i, k in enumerate(PZ.FACTOR_KEYS)}
    st.write(PZ.compose(levels, age_levels=a))
    x = np.r_[1, [levels[k] for k in PZ.FACTOR_KEYS]]
    b, V = np.array(mm["beta"]), np.array(mm["vcov"])
    pred, se = float(x @ b), float(np.sqrt(x @ V @ x))
    st.metric("predicted DE (Batch A main-effects model)", f"{pred:.3f}",
              f"95% CI [{pred - 1.96 * se:.3f}, {pred + 1.96 * se:.3f}]", delta_color="off")
    source(mp)
    st.caption("Beliefs are not added to the prediction: they were tested only on the fixed "
               "backgrounds (N0, N1, C0, C1). Their measured ΔDE vs each background:")
    show_table(RES / "beliefs.csv", lambda d: d[(d["method"] == method) & (d["arm"] == "none")])


def page_methods():
    st.title("Methods and limitations")
    p = ROOT / "docs" / "prompt-design-guide-draft.md"
    if p.exists():
        txt = p.read_text()
        i = txt.find("## Methods")
        st.markdown(txt[i:] if i >= 0 else txt)
        source(p)
    else:
        not_run("methods notes (Phase 5)")
    st.subheader("AI-use log")
    lp = ROOT / "AI_USE_LOG.md"
    if lp.exists():
        st.markdown(lp.read_text())
        source(lp)


{"1. Overview": page_overview, "2. Setup": page_setup, "3. Design": page_design,
 "4. Prompt explorer": page_prompts, "5. Calibration": page_calibration,
 "6. Live progress": page_live, "7. Run inspector": page_inspector, "8. Dataset": page_dataset,
 "9. Results: RQ1": page_rq1, "10. Results: RQ2": page_rq2, "11. Results: RQ3": page_rq3,
 "12. Interpretation": page_interpretation, "13. Prompt Design Guide": page_guide,
 "14. Methods and limitations": page_methods}[page]()
