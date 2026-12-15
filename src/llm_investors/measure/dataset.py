"""`build-dataset`: analysis tables from the .jsonl run logs (free; no API calls).

    build-dataset final_gpt-6-luna_A

Writes results/<name>/ (CSV + Parquet):
  runs       one row per run: ids, batch, persona, kind, 19 attr_* columns, belief, arm,
             reflection goal, path, regime, replicate, model, status, call / token / cost
             counts, invalid / fallback / incomplete / rejected counts, RG RL PG PL PGR PLR DE
             Ratio (Odean, sale months only) and the same with suffix _allmonths (Barber)
  positions  one row per position observation (plan §5.1) with the run's identifiers
  decisions  one row per period x stock order
  reasoning  one row per decision (period)
  lessons    one row per reflection
Runs whose status is not `complete` stay in `runs` with their status; the analysis uses only
complete runs (`run_status` in the other tables).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from llm_investors.agents.personas import FACTOR_KEYS
from llm_investors.sim.common import RESULTS, read_jsonl, run_log_files

from . import odean

GOAL = {"reflect": "free", "reflect_performance": "performance", "reflect_persona": "persona"}
ID_COLS = ["run_id", "dataset", "stage", "batch", "persona", "kind", "belief", "arm", "goal",
           "path", "regime", "replicate", "model", "attempt", "run_status"]


def dataset_batch(name: str) -> str:
    parts = name.split("_")
    return parts[2] if len(parts) > 2 else ""


def run_ids(start: dict, end: dict | None, name: str) -> dict:
    return {"run_id": start["run_id"], "dataset": name, "stage": start.get("stage"),
            "batch": dataset_batch(name), "persona": start["persona"], "kind": start["kind"],
            "belief": start.get("belief") or "none", "arm": start["arm"],
            "goal": GOAL.get(start["arm"], "none"), "path": start["path"],
            "regime": start["regime"], "replicate": start.get("replicate"),
            "model": start["model"], "attempt": start.get("attempt", 0),
            "run_status": (end or {}).get("status", "crashed"),
            **{f"attr_{k}": int(start["levels"].get(k, 0)) for k in FACTOR_KEYS}}


def build(name: str) -> dict[str, pd.DataFrame]:
    runs, positions, decisions, reasoning, lessons = [], [], [], [], []
    for path in run_log_files(name):
        ev = read_jsonl(path)
        start = next((e for e in ev if e["type"] == "run_start"), None)
        if start is None:
            continue
        end = next((e for e in ev if e["type"] == "run_end"), None)
        ids = run_ids(start, end, name)
        obs = []
        fallback_periods = {e["period"] for e in ev
                            if e["type"] == "fallback" and e.get("kind") == "decision"}
        for e in ev:
            if e["type"] == "period_end":
                t = e["period"]
                obs += [{**ids, **o} for o in e["observations"]]
                reasoning.append({**ids, "period": t, "reasoning": e.get("reasoning"),
                                  "fallback": t in fallback_periods,
                                  "n_sells": sum(o["action"] == "sell" for o in e["orders"]),
                                  "n_buys": sum(o["action"] == "buy" for o in e["orders"])})
                for o in e["orders"]:
                    decisions.append({**ids, "period": t, "stock": o["stock"],
                                      "action": o["action"], "quantity": o["quantity"],
                                      "reason": o.get("reason", ""),
                                      "fallback": t in fallback_periods})
            elif e["type"] == "reflection":
                lessons.append({**ids, "period": e["period"],
                                **{f"lesson_{i + 1}": x for i, x in enumerate(e["lessons"])}})
        positions += obs
        calls = [e for e in ev if e["type"] == "llm_call"]
        usage = lambda k: sum((e.get("usage") or {}).get(k, 0) for e in calls)  # noqa: E731
        runs.append({
            **ids, "status": ids["run_status"],
            "calls": len(calls), "cache_hits": sum(bool(e.get("cached")) for e in calls),
            "input_tokens": usage("input_tokens"), "output_tokens": usage("output_tokens"),
            "reasoning_tokens": usage("reasoning_tokens"),
            "cost_usd": sum(e.get("cost_usd", 0.0) for e in calls),
            "invalid_replies": sum(not e["valid"] for e in calls),
            "fallbacks": sum(e["type"] == "fallback" for e in ev),
            "incomplete": sum(e.get("incomplete_retries", 0) for e in calls),
            "orders_rejected": sum(e["type"] == "order_rejected" for e in ev),
            "sale_months": len({o["period"] for o in obs if o["sold"]}),
            **odean.disposition(obs, sale_months_only=True),
            **{f"{k}_allmonths": v for k, v in
               odean.disposition(obs, sale_months_only=False).items()},
            "final_value": (end or {}).get("final_value"),
        })
    return {"runs": pd.DataFrame(runs), "positions": pd.DataFrame(positions),
            "decisions": pd.DataFrame(decisions), "reasoning": pd.DataFrame(reasoning),
            "lessons": pd.DataFrame(lessons)}


def save(df: pd.DataFrame, out: Path, name: str):
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / f"{name}.csv", index=False)
    try:
        df.to_parquet(out / f"{name}.parquet", index=False)
    except Exception:  # noqa: BLE001  (mixed-type columns; the CSV is the reference)
        pass


def build_and_save(name: str, verbose: bool = False) -> dict[str, pd.DataFrame]:
    dfs = build(name)
    out = RESULTS / name
    for k, df in dfs.items():
        save(df, out, k)
        if verbose:
            print(f"  {k:<10} {len(df):>8,} rows -> {out / k}.csv")
    return dfs


def load(name: str, table: str) -> pd.DataFrame | None:
    base = RESULTS / name
    for ext, reader in ((".parquet", pd.read_parquet), (".csv", pd.read_csv)):
        p = base / f"{table}{ext}"
        if p.exists():
            try:
                return reader(p)
            except Exception:  # noqa: BLE001
                continue
    return None


def cli():
    for name in sys.argv[1:]:
        print(name)
        build_and_save(name, verbose=True)


if __name__ == "__main__":
    cli()
