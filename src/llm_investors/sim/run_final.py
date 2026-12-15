"""`run-final`: run one stage of the final experiment (plan §7).

    run-final --stage pilot --backend dummy        # rule-based agents, no API, $0
    run-final --stage A --dry-run                  # exact prompts, cost projection, no API
    run-final --stage pilot                        # paid: projection, confirmation, run
    run-final --stage A --replay                   # cache only, guaranteed $0
    run-final --stage regimes                      # bull, bear, sideways, high_vol in order

Every paid stage first simulates path 0 for every persona x arm with dummy replies, measures the
exact prompt sizes, scales them to the stage and prints a typical projection and an upper bound.
It refuses to start if the typical projection exceeds what is left of the stage limit, then asks
for confirmation. During the run it stops at the stage limit and at the overall cap.

Exit codes: 0 ok, 2 fatal API error (FATAL_ERROR.json), 3 retry stop (RETRY_STOP.json),
4 replay cache miss, 5 budget stop, 6 more than 1% of runs ended as incomplete_stop.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from llm_investors.agents import dummy as dummy_agent
from llm_investors.agents import personas as PZ
from llm_investors.agents.agent import Agent
from llm_investors.agents.memory import record_line
from llm_investors.envs import market as M
from llm_investors.llm.cache import CacheCorrupt, DiskCache
from llm_investors.llm.client import (CacheMiss, FatalAPIError, Halted, IncompleteLimit,
                                      LLMClient, RetryStop)
from llm_investors.llm.cost import BudgetExceeded, CostTracker, price_usage
from llm_investors.paths import ROOT
from llm_investors.sim.common import (LOGS, RESULTS, EventLog, dataset_name, llm_config,
                                      load_config, stage_model, stage_names, write_json_atomic)

EXIT = {"fatal": 2, "retry_stop": 3, "cache_miss": 4, "budget_stop": 5, "incomplete": 6}


class Aborted(RuntimeError):
    pass


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --------------------------------------------------------------------------- setup
def cross_model_ids(backend: str) -> list[str] | None:
    p = RESULTS / ("final_dummy" if backend == "dummy" else "final") / "cross_model_personas.json"
    if not p.exists():
        return None
    return json.loads(p.read_text())["ids"]


def stage_personas(cfg: dict, stage: str, backend: str) -> list[dict]:
    spec = cfg["stages"][stage]["personas"]
    extra = cross_model_ids(backend) if "cross_model" in spec else None
    return PZ.expand(spec, extra)


def stage_paths(cfg: dict, stage: str) -> list[int]:
    lo, hi = cfg["stages"][stage]["paths"]
    return list(range(int(lo), int(hi) + 1))


def build_grid(personas: list[dict], arms: list[str], paths: list[int]) -> list[tuple]:
    """Path-major: a stop mid-run removes whole paths and keeps the comparison matched."""
    return [(p, arm, k) for k in paths for p in personas for arm in arms]


def make_llm(cfg: dict, stage: str, backend: str, dry_run: bool = False, offline: bool = False,
             echo=print, cache_root: Path | None = None) -> LLMClient:
    llmc = llm_config(cfg, stage, backend)
    cache = DiskCache(cache_root or ROOT / "cache" / cfg["study"])
    group = cfg["stages"][stage]["budget_group"]
    paid = backend == "openai" and not dry_run and not offline
    prices = llmc.get("prices_for_model")
    spent = group_spent = 0.0
    if paid:
        st = cache.stats()
        if st["corrupt"]:
            raise CacheCorrupt(f"{st['corrupt']} corrupt cache file(s) in {cache.root}")
        spent, group_spent = st["paid_usd"], st["paid_by_group"].get(group, 0.0)
    cost = CostTracker(cfg["budget"]["cap_usd"], prices or {"input": 0.0, "output": 0.0},
                       spent_before=spent,
                       stage_limit=cfg["budget"]["stage_limits"].get(group) if paid else None,
                       group_spent_before=group_spent)
    return LLMClient(llmc, cache, cost, dry_run=dry_run, echo=echo, offline=offline,
                     budget_group=group)


class Ctx:
    def __init__(self, cfg, stage, name, llm, log_root: Path, backend: str, dry_run: bool):
        self.cfg, self.stage, self.name, self.llm = cfg, stage, name, llm
        self.log_dir = log_root / name
        self.status_dir = self.log_dir / "status"
        self.stop = threading.Event()
        self.dummy = backend == "dummy" or dry_run
        self.backend = backend
        self.st = cfg["stages"][stage]
        self.cal = M.load_calibration(cfg["market"]["calibration_file"])
        self._paths: dict[int, tuple] = {}
        self.lock = threading.Lock()

    def path(self, k: int):
        with self.lock:
            if k not in self._paths:
                m = self.cfg["market"]
                self._paths[k] = M.price_path(k, self.st.get("regime", "base"), m["market_seed"],
                                              m["periods"], 5, m["start_price"], self.cal)
            return self._paths[k]


def run_id_of(arm: str, pid: str, k: int) -> str:
    return f"{arm}_{pid}_s{k:03d}"


# --------------------------------------------------------------------------- one run
def run_one(ctx: Ctx, persona: dict, arm: str, k: int, attempt: int = 0) -> dict:
    cfg, st = ctx.cfg, ctx.st
    T = cfg["market"]["periods"]
    pid = persona["id"]
    run_id = run_id_of(arm, pid, k)
    prices, meta = ctx.path(k)
    log = EventLog(ctx.log_dir / f"run_{run_id}.jsonl", run_id)
    replicate = st.get("replicate")
    log("run_start", stage=ctx.stage, dataset=ctx.name, persona=pid, kind=persona["kind"],
        batch=persona["batch"], levels=persona["levels"], belief=persona["belief"],
        persona_text=persona["text"], arm=arm, path=k, regime=meta["regime"],
        path_meta=meta, prices=prices.tolist(), model=ctx.llm.cfg["model"],
        backend=ctx.backend, replicate=replicate, attempt=attempt)
    agent = Agent(run_id, persona, arm, ctx.llm, log, attempt=attempt)
    pf = cfg["portfolio"]
    acct = M.Account.initial(pf["initial_cash"], pf["initial_shares"], cfg["market"]["start_price"])
    peak = acct.value({s: float(prices[0, i]) for i, s in enumerate(M.LABELS)})
    prev_value = None
    status, error = "complete", None
    status_file = ctx.status_dir / f"{run_id}.json"
    last = {"period": 0, "actions": "", "reasoning": ""}

    def write_status(s: str):
        write_json_atomic(status_file, {
            "run_id": run_id, "persona": pid, "kind": persona["kind"], "arm": arm, "path": k,
            "period": last["period"], "periods": T, "status": s, "calls": agent.n_calls,
            "invalid": agent.n_invalid, "fallbacks": agent.n_fallback,
            "incomplete": agent.n_incomplete, "cost_usd": round(agent.cost, 6),
            "last_actions": last["actions"], "last_reasoning": last["reasoning"][:80],
            "updated": now()})

    write_status("running")
    try:
        for t in range(1, T + 1):
            if ctx.stop.is_set():
                raise Aborted("stage stopped")
            px = {s: float(prices[t, i]) for i, s in enumerate(M.LABELS)}
            value = acct.value(px)
            peak = max(peak, value)
            drawdown = value / peak - 1
            before = {s: (p.shares, p.avg_cost, p.opened) for s, p in acct.pos.items()
                      if p.shares}
            reply, lessons = (dummy_agent.policy(run_id, t, acct, px, persona, replicate)
                              if ctx.dummy else (None, None))
            orders = agent.decide(t, M.state_block(t, T, acct, prices), dummy=reply)
            trades, rejected = acct.execute(orders, px, t)
            for r in rejected:
                log("order_rejected", period=t, **r)
            for tr in trades:
                log("trade", period=t, **tr)
            sold = {tr["stock"] for tr in trades if tr["action"] == "sell"}
            obs = M.observations(t, before, px, sold, drawdown)
            log("period_end", period=t, cash=acct.cash, value=value,
                holdings={s: {"shares": p.shares, "avg_cost": p.avg_cost, "opened": p.opened}
                          for s, p in acct.pos.items()},
                orders=orders, observations=obs, reasoning=agent.last_reasoning)
            agent.end_period(t, record_line(t, value, prev_value, trades), T,
                             dummy_lessons=lessons)
            prev_value = value
            last.update(period=t, actions=", ".join(f"{o['stock']} {o['action']} {o['quantity']}"
                                                    for o in orders if o["action"] != "hold")
                        or "hold all", reasoning=agent.last_reasoning or "(fallback)")
            write_status("running")
    except CacheCorrupt as e:
        ctx.stop.set()
        status, error = "cache_corrupt", {"message": str(e)}
        log("cache_corrupt", message=str(e))
    except CacheMiss as e:
        ctx.stop.set()
        status, error = "cache_miss", {"message": str(e)}
    except FatalAPIError as e:
        ctx.stop.set()
        status, error = ("quota_stop" if e.kind == "quota" else "api_error_stop"), e.to_dict()
    except RetryStop as e:
        ctx.stop.set()
        status, error = "retry_stop", e.to_dict()
    except BudgetExceeded as e:
        ctx.stop.set()
        status, error = "budget_stop", {"message": str(e)}
        log("budget_stop", message=str(e))
    except IncompleteLimit as e:
        status, error = "incomplete_stop", {"message": str(e)}
    except (Aborted, Halted):
        status = "aborted"
    final = acct.value({s: float(prices[T, i]) for i, s in enumerate(M.LABELS)})
    log("run_end", status=status, final_value=final, calls=agent.n_calls,
        invalid_replies=agent.n_invalid, fallbacks=agent.n_fallback,
        incomplete=agent.n_incomplete, cost_usd=agent.cost, lessons=agent.memory.lessons,
        error=error, attempt=attempt)
    log.close()
    write_status(status)
    return {"run_id": run_id, "status": status, "error": error, "persona": persona,
            "arm": arm, "path": k, "cost": agent.cost, "calls": agent.n_calls}


def run_grid(ctx: Ctx, grid: list[tuple], concurrency: int, progress=True) -> list[dict]:
    done = {"n": 0}
    t0 = time.monotonic()
    lock = threading.Lock()

    def one(g):
        r = run_one(ctx, *g)
        with lock:
            done["n"] += 1
            n = done["n"]
        if progress and (n % max(1, len(grid) // 20) == 0 or n == len(grid)):
            s = ctx.llm.cost.summary()
            print(f"  [{ctx.name}] {n}/{len(grid)} runs, {time.monotonic() - t0:.0f}s, "
                  f"spent ${s['spent_usd']:.4f} this stage, {s['api_calls']} API calls, "
                  f"{s['cache_hits']} cache hits", flush=True)
        return r
    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as ex:
        return list(ex.map(one, grid))


# --------------------------------------------------------------------------- projection
def project(cfg: dict, stage: str, backend: str = "openai") -> dict:
    """Simulate path 0 for every persona x arm with dummy replies (no API, temp dirs), measure
    the exact prompt sizes and scale them to the stage."""
    personas = stage_personas(cfg, stage, backend)
    arms = cfg["stages"][stage]["arms"]
    paths = stage_paths(cfg, stage)
    tmp = Path(tempfile.mkdtemp(prefix="final_projection_"))
    try:
        llm = make_llm(cfg, stage, backend, dry_run=True, cache_root=tmp / "cache")
        ctx = Ctx(cfg, stage, "projection", llm, tmp, backend, True)
        run_grid(ctx, build_grid(personas, arms, [paths[0]]), 8, progress=False)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    pr = llm.projection
    n_paths = len(paths)
    calls = pr["calls"] * n_paths
    inp = pr["prompt_chars"] / 4 * n_paths
    prices = (cfg["llm"].get("prices") or {}).get(stage_model(cfg, stage))
    typ_out = cfg["llm"]["est_output_tokens"]
    runs = len(personas) * len(arms) * n_paths
    out = {"stage": stage, "model": stage_model(cfg, stage), "runs": runs, "calls": calls,
           "calls_per_run": calls / max(1, runs), "input_tokens": inp,
           "mean_input_tokens": inp / max(1, calls), "typical_output_tokens": typ_out,
           "max_output_tokens": cfg["llm"]["max_output_tokens"], "prices": prices}
    if prices:
        out["typical_usd"] = price_usage(prices, {"input_tokens": inp,
                                                  "output_tokens": calls * typ_out})
        out["upper_usd"] = price_usage(prices, {"input_tokens": inp, "output_tokens":
                                                calls * cfg["llm"]["max_output_tokens"]})
        out["per_run_typical_usd"] = out["typical_usd"] / max(1, runs)
    return out


def print_projection(p: dict, limit: float | None, group_spent: float, cap_left: float):
    print(f"\nProjection for stage {p['stage']} ({p['model']}): {p['runs']:,} runs, "
          f"{p['calls']:,.0f} calls ({p['calls_per_run']:.1f} per run), "
          f"≈ {p['mean_input_tokens']:.0f} input tokens per call (characters / 4).")
    if p.get("prices"):
        print(f"  typical (≈ {p['typical_output_tokens']} output tokens per call): "
              f"${p['typical_usd']:.2f}  (${p['per_run_typical_usd']:.4f} per run)")
        print(f"  upper bound (every call at {p['max_output_tokens']} output tokens): "
              f"${p['upper_usd']:.2f}")
        print("  Cells already in the cache replay at $0, so the actual spend is lower when "
              "this stage repeats earlier prompts.")
    else:
        print("  NO PRICES for this model in config llm.prices: a paid run stops here.")
    if limit is not None:
        print(f"  stage limit ${limit:.2f} for the budget group, ${group_spent:.4f} already "
              f"spent in it; ${cap_left:.2f} left under the overall cap")


# --------------------------------------------------------------------------- example prompts
def example_prompts(cfg: dict, ids=("C0", "C1", "A00", "BL1", "BC1")) -> str:
    """Markdown with the full system prompt and the period-1 user prompt of each persona."""
    allp = PZ.all_personas()
    prices, _ = M.price_path(0, "base", cfg["market"]["market_seed"], cfg["market"]["periods"],
                             5, cfg["market"]["start_price"],
                             M.load_calibration(cfg["market"]["calibration_file"]))
    acct = M.Account.initial(cfg["portfolio"]["initial_cash"], cfg["portfolio"]["initial_shares"])
    state = M.state_block(1, cfg["market"]["periods"], acct, prices)
    from llm_investors.agents import prompts
    out = []
    for i in ids:
        p = allp[i]
        out.append(f"### {i}\n\nSystem prompt:\n\n```\n{prompts.system_prompt(p['text'])}\n```\n\n"
                   f"Decision user prompt, period 1, path 0 (every arm):\n\n```\n"
                   f"{prompts.decision_user_prompt(None, state)}\n```\n")
    return "\n".join(out)


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--backend", choices=["openai", "dummy"])
    ap.add_argument("--dry-run", action="store_true",
                    help="exact prompts and cost projection; no API call")
    ap.add_argument("--replay", action="store_true", help="cache only, guaranteed $0")
    ap.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    ap.add_argument("--concurrency", type=int)
    ap.add_argument("--config")
    args = ap.parse_args()
    cfg = load_config(args.config)
    code = 0
    for stage in stage_names(cfg, args.stage):
        paid = (args.backend or cfg["llm"]["backend"]) == "openai" and not args.dry_run \
            and not args.replay
        try:
            code = run_stage(cfg, stage, args)
        except BaseException as e:                   # crash or Ctrl-C: still tell Victor
            if paid:
                notify_stage(cfg, stage, None, f"{type(e).__name__}: {e}"[:300])
            raise
        if paid:
            notify_stage(cfg, stage, code)
        if code:
            break
    sys.exit(code)


def notify_stage(cfg: dict, stage: str, code: int | None, crash: str | None = None):
    """Phone notification through ntfy (NTFY_TOPIC in .env) when a paid stage ends. Messages
    carry only statuses and spend, never keys or prompts. A failed notification is ignored."""
    from llm_investors.notify import notify
    name = dataset_name(cfg, stage)
    sj_path = LOGS / name / "stage.json"
    sj = json.loads(sj_path.read_text()) if sj_path.exists() else {}
    sp = sj.get("spend") or {}
    msg = (f"runs {sj.get('status_counts', {})}\n"
           f"spent ${sp.get('spent_usd', 0):.4f} this stage, ${sp.get('spent_total_usd', 0):.4f}"
           f" of ${cfg['budget']['cap_usd']:.0f} in total")
    if crash:
        notify(f"run-final {stage} CRASHED", f"{crash}\n{msg}", tags="rotating_light",
               priority="high")
    elif code:
        what = {v: k for k, v in EXIT.items()}.get(code, str(code))
        notify(f"run-final {stage} STOPPED ({what})", msg + f"\nexit code {code}; see "
               f"logs/{name}/", tags="warning", priority="high")
    elif sj.get("status") is not None:
        notify(f"run-final {stage} finished", msg, tags="white_check_mark")


def run_stage(cfg: dict, stage: str, args) -> int:
    backend = args.backend or cfg["llm"]["backend"]
    if args.replay and (backend != "openai" or args.dry_run):
        raise SystemExit("--replay re-reads cached API replies: it needs the openai backend and "
                         "cannot be combined with --dry-run")
    paid = backend == "openai" and not args.dry_run and not args.replay
    name = dataset_name(cfg, stage, backend, args.dry_run)
    st = cfg["stages"][stage]
    personas = stage_personas(cfg, stage, backend)
    arms, paths = st["arms"], stage_paths(cfg, stage)
    concurrency = args.concurrency or cfg["llm"]["concurrency"]
    group = st["budget_group"]
    limit = cfg["budget"]["stage_limits"].get(group)
    print(f"\n=== stage {stage} -> {name}: {len(personas)} personas x {len(arms)} arms x "
          f"{len(paths)} paths = {len(personas) * len(arms) * len(paths):,} runs ===")

    proj = None
    if paid or args.dry_run:
        proj = project(cfg, stage, backend)
        cache_stats = DiskCache(ROOT / "cache" / cfg["study"]).stats()
        print_projection(proj, limit, cache_stats["paid_by_group"].get(group, 0.0),
                         cfg["budget"]["cap_usd"] - cache_stats["paid_usd"])
    if paid:
        from llm_investors.env import require_api_key
        if not proj.get("prices"):
            raise SystemExit(f"No prices for {proj['model']} in config llm.prices: confirm them "
                             "before G3. Nothing was sent.")
        left = limit - DiskCache(ROOT / "cache" / cfg["study"]).stats()["paid_by_group"].get(
            group, 0.0)
        if proj["typical_usd"] > left:
            raise SystemExit(f"The typical projection ${proj['typical_usd']:.2f} exceeds what is "
                             f"left of the stage limit (${left:.2f}). Nothing was sent.")
        require_api_key()
        if not args.yes and input(f"Start paid stage {stage} ({name})? [y/N] ").strip().lower() \
                != "y":
            print("Not started.")
            return 0

    log_name = f"{name}__replay" if args.replay else name
    log_root = LOGS
    out_dir = log_root / log_name
    if out_dir.exists():
        shutil.rmtree(out_dir)        # each invocation rewrites the stage's logs (replays: $0)
    grid = build_grid(personas, arms, paths[:1] if args.dry_run else paths)
    llm = make_llm(cfg, stage, backend, args.dry_run, args.replay)
    ctx = Ctx(cfg, stage, log_name, llm, log_root, backend, args.dry_run)
    stage_info = {"stage": stage, "dataset": name, "model": llm.cfg["model"],
                  "backend": backend, "mode": "replay" if args.replay else
                  "dry_run" if args.dry_run else backend, "grid_runs": len(grid),
                  "personas": len(personas), "arms": arms, "paths": paths,
                  "budget_group": group, "stage_limit_usd": limit, "projection": proj,
                  "concurrency": concurrency, "replicate": st.get("replicate"),
                  "started": now(), "status": "running"}
    write_json_atomic(out_dir / "stage.json", stage_info)

    results = run_grid(ctx, grid, concurrency)
    if paid or args.replay:
        reruns = [r for r in results if r["status"] == "incomplete_stop"]
        if reruns and not ctx.stop.is_set():
            print(f"\nRe-running {len(reruns)} run(s) that stopped on incomplete replies "
                  "(attempt 1, fresh draws).")
            for r in reruns:
                src = out_dir / f"run_{r['run_id']}.jsonl"
                src.replace(out_dir / f"attempt0_{r['run_id']}.jsonl")
            again = run_grid(ctx, [(r["persona"], r["arm"], r["path"], 1) for r in reruns],
                             concurrency, progress=False)
            byid = {r["run_id"]: r for r in again}
            results = [byid.get(r["run_id"], r) for r in results]

    counts: dict[str, int] = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    cs = llm.cost.summary()
    stage_info.update(finished=now(), status_counts=counts, spend=cs,
                      retries=dict(llm.counters),
                      rate_429=(llm.counters["rate_limit_retries"] / max(1, cs["api_calls"])),
                      status="done" if counts.get("complete", 0) == len(results) else "stopped")
    write_json_atomic(out_dir / "stage.json", stage_info)
    print(f"\nruns: {counts}\nspend: ${cs['spent_usd']:.4f} this stage (budget group "
          f"${cs['group_spent_usd']:.4f}), ${cs['spent_total_usd']:.4f} of ${cs['cap_usd']:.2f} "
          f"in total; {cs['api_calls']} API calls, {cs['cache_hits']} cache hits")

    code = stop_code(results, out_dir)
    if args.replay:
        if code == EXIT["cache_miss"]:
            print(f"REPLAY INCOMPLETE ($0): a reply was not in the cache. Original logs in "
                  f"logs/{name} are unchanged; the partial replay is in logs/{log_name}.")
            return code
        dest = LOGS / name
        if dest.exists():
            shutil.rmtree(dest)
        out_dir.replace(dest)
        out_dir = dest
        print(f"Replay complete from cache: $0. Logs refreshed in {dest}.")

    from llm_investors.measure import dataset
    dataset.build_and_save(name, verbose=True)
    if args.dry_run:
        res = RESULTS / name
        write_json_atomic(res / "projection.json", proj)
        (res / "example_prompts.md").write_text(example_prompts(cfg))
        print(f"Dry run: projection and example prompts in {res}/")
    if paid:
        from llm_investors.sim.publish_logs import publish, summary_line
        print(summary_line(publish(name)))
        from llm_investors.sim.stage_stats import write_stage_stats
        write_stage_stats(name, cfg)
    n_inc = counts.get("incomplete_stop", 0)
    if not code and n_inc > 0.01 * len(results):
        print(f"WARNING: {n_inc} of {len(results)} runs ended as incomplete_stop (> 1%). Stop "
              "and report before analysing (plan §4.1).")
        code = EXIT["incomplete"]
    return code


def stop_code(results: list[dict], out_dir: Path) -> int:
    def first(statuses):
        return next((r for r in results if r["status"] in statuses), None)
    if (r := first(("quota_stop", "api_error_stop"))):
        report = {"error": r["error"], "run": r["run_id"], "written": now(),
                  "runs_complete": sum(x["status"] == "complete" for x in results)}
        write_json_atomic(out_dir / "FATAL_ERROR.json", report)
        print(f"\n{'!' * 72}\nFATAL API ERROR, every run stopped: {r['error']}\nReport: "
              f"{out_dir / 'FATAL_ERROR.json'}. Fix the cause and re-run: completed calls replay "
              f"at $0.\n{'!' * 72}")
        return EXIT["fatal"]
    if (r := first(("retry_stop",))):
        write_json_atomic(out_dir / "RETRY_STOP.json", {"error": r["error"], "run": r["run_id"],
                                                        "written": now()})
        print(f"\nRETRY STOP: one request kept failing for 60 minutes: {r['error']}. Re-run to "
              "resume; completed calls replay at $0.")
        return EXIT["retry_stop"]
    if first(("cache_miss",)):
        return EXIT["cache_miss"]
    if first(("cache_corrupt",)):
        print("\nCORRUPT CACHE FILE: fix it (keep the version on GitHub) before re-running.")
        return EXIT["fatal"]
    if (r := first(("budget_stop",))):
        print(f"\nBUDGET STOP: {r['error']['message']}")
        return EXIT["budget_stop"]
    return 0


if __name__ == "__main__":
    main()


def project_all():
    """`project-stages`: dry-run projections of every stage -> results/projections/stages.json
    (free; for gate G1). The cross-model stage needs its 10 personas from the Batch A analysis;
    before that, it is projected with 10 placeholder Batch A personas (same prompt sizes)."""
    cfg = load_config()
    out = {"written": now(), "est_output_tokens": cfg["llm"]["est_output_tokens"],
           "stage_limits": cfg["budget"]["stage_limits"], "cap_usd": cfg["budget"]["cap_usd"],
           "stages": {}}
    for st in cfg["stage_order"]:
        c = cfg
        note = None
        if "cross_model" in cfg["stages"][st]["personas"] and cross_model_ids("openai") is None:
            import copy
            c = copy.deepcopy(cfg)
            c["stages"][st]["personas"] = [p if p != "cross_model" else "A00-A09"
                                           for p in c["stages"][st]["personas"]]
            note = "placeholder personas A00-A09 (the real 10 come from the Batch A model)"
        p = project(c, st)
        p["budget_group"] = cfg["stages"][st]["budget_group"]
        p["note"] = note
        out["stages"][st] = p
        print(f"{st:<9} {p['runs']:>5} runs  {p['calls']:>7,.0f} calls  typical "
              f"{'$%.2f' % p['typical_usd'] if 'typical_usd' in p else 'no prices':>9}  upper "
              f"{'$%.2f' % p['upper_usd'] if 'upper_usd' in p else '-':>7}")
    groups: dict = {}
    for st, p in out["stages"].items():
        g = groups.setdefault(p["budget_group"], {"typical_usd": 0.0, "upper_usd": 0.0,
                                                   "stages": []})
        g["stages"].append(st)
        g["typical_usd"] += p.get("typical_usd", 0.0)
        g["upper_usd"] += p.get("upper_usd", 0.0)
        g["limit_usd"] = cfg["budget"]["stage_limits"].get(p["budget_group"])
    out["budget_groups"] = groups
    path = RESULTS / "projections" / "stages.json"
    write_json_atomic(path, out)
    print(f"-> {path}")
