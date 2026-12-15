"""Measured call statistics of a stage, from its logs (plan §7 Phase 2.4): tokens and cost per
call and per run, invalid / fallback / incomplete / rejected-order rates, 429 rate, service
tiers. Written to results/<name>/stage_stats.json; the pilot's values replace the projection's
assumptions before G1.

    stage-stats final_gpt-6-luna_A_pilot
"""
from __future__ import annotations

import json
import sys

from llm_investors.llm.cost import price_usage
from llm_investors.sim.common import RESULTS, load_config, log_dir, read_jsonl, run_log_files


def stage_stats(name: str, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    files = run_log_files(name)
    runs = calls = invalid = fallbacks = rejected = decisions = inc = 0
    inp = out = reas = 0
    usd = 0.0
    tiers: dict[str, int] = {}
    statuses: dict[str, int] = {}
    model = None
    for f in files:
        ev = read_jsonl(f)
        start = next((e for e in ev if e["type"] == "run_start"), None)
        if start is None:
            continue
        model = model or start.get("model")
        prices = (cfg["llm"].get("prices") or {}).get(start.get("model"))
        runs += 1
        end = next((e for e in ev if e["type"] == "run_end"), {})
        statuses[end.get("status", "crashed")] = statuses.get(end.get("status", "crashed"), 0) + 1
        for e in ev:
            t = e["type"]
            if t == "llm_call":
                calls += 1
                invalid += not e["valid"]
                inc += e.get("incomplete_retries", 0)
                decisions += e["kind"] == "decision" and e["attempt"] == 0
                u = e.get("usage") or {}
                inp += u.get("input_tokens", 0)
                out += u.get("output_tokens", 0)
                reas += u.get("reasoning_tokens", 0)
                tier = str(u.get("service_tier"))
                tiers[tier] = tiers.get(tier, 0) + 1
                if prices and u:
                    usd += price_usage(prices, u) + price_usage(prices,
                                                                e.get("incomplete_usage") or {})
            elif t == "fallback":
                fallbacks += 1
            elif t == "order_rejected":
                rejected += 1
    stage = {}
    d = log_dir(name)
    if d is not None and (d / "stage.json").exists():
        stage = json.loads((d / "stage.json").read_text())
    n = max(1, calls)
    return {"dataset": name, "model": model, "runs": runs, "status_counts": statuses,
            "calls": calls, "calls_per_run": calls / max(1, runs),
            "mean_input_tokens": inp / n, "mean_output_tokens": out / n,
            "mean_reasoning_tokens": reas / n,
            "usage_priced_usd_total": usd, "cost_per_run_usd": usd / max(1, runs),
            "cost_per_call_usd": usd / n,
            "invalid_rate": invalid / n, "fallback_rate": fallbacks / n,
            "incomplete_rate": inc / n, "rejected_orders_per_decision": rejected / max(1, decisions),
            "rate_429": stage.get("rate_429"), "concurrency": stage.get("concurrency"),
            "service_tiers": tiers,
            "note": ("Usage-priced cost counts every call in the logs, cached or not, so it is "
                     "what the stage costs from an empty cache. Rates are per call attempt.")}


def write_stage_stats(name: str, cfg: dict | None = None) -> dict:
    s = stage_stats(name, cfg)
    out = RESULTS / name / "stage_stats.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s, indent=2))
    print(f"stage stats -> {out}")
    return s


def main():
    for name in sys.argv[1:]:
        s = write_stage_stats(name)
        print(json.dumps({k: v for k, v in s.items() if k != "note"}, indent=2))


if __name__ == "__main__":
    main()
