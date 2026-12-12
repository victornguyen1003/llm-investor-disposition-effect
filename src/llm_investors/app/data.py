"""Read-only data access for the Streamlit app. Never calls the API, never writes files."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

from llm_investors.paths import ROOT
from llm_investors.sim.common import (LOGS, PUBLISHED_LOGS, RESULTS, dataset_name, is_test_dataset,
                                      load_config, read_jsonl)


def mtime(p: Path) -> str:
    return datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")


def rel(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT))
    except ValueError:
        return str(p)


def datasets(show_test: bool) -> list[str]:
    names = set()
    for base in (LOGS, PUBLISHED_LOGS, RESULTS):
        if base.is_dir():
            for d in base.iterdir():
                if d.is_dir() and d.name.startswith("final_") and not d.name.endswith("__replay") \
                        and d.name not in ("final_dummy",):
                    names.add(d.name)
    real = sorted(n for n in names if not is_test_dataset(n))
    test = sorted(n for n in names if is_test_dataset(n)) if show_test else []
    return real + test


def log_dir(name: str) -> Path | None:
    for d in (LOGS / name, PUBLISHED_LOGS / name):
        if d.is_dir():
            return d
    return None


def run_files(name: str) -> list[Path]:
    d = log_dir(name)
    if d is None:
        return []
    return sorted([*d.glob("run_*.jsonl"), *d.glob("run_*.jsonl.gz")])


def read_run(path: Path) -> list[dict]:
    return read_jsonl(path)


def stage_json(name: str) -> dict | None:
    d = log_dir(name)
    p = d / "stage.json" if d else None
    return json.loads(p.read_text()) if p and p.exists() else None


def statuses(name: str) -> list[dict]:
    d = LOGS / name / "status"
    out = []
    if d.is_dir():
        for p in d.glob("*.json"):
            try:
                out.append(json.loads(p.read_text()))
            except (json.JSONDecodeError, OSError):
                pass                       # being rewritten right now
    return out


def results_dir(test: bool) -> Path:
    return RESULTS / ("final_dummy" if test else "final")


def table(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    try:
        return pd.read_csv(path)
    except Exception:  # noqa: BLE001
        return None


def stage_rows(cfg: dict, test: bool) -> list[dict]:
    rows = []
    for st in cfg["stage_order"]:
        name = dataset_name(cfg, st, "dummy" if test else "openai")
        sj = stage_json(name)
        if sj is None:
            status = "not started"
        elif sj.get("status") == "running":
            status = "running"
        else:
            status = "done" if sj.get("status") == "done" else "stopped"
        s = cfg["stages"][st]
        lo, hi = s["paths"]
        rows.append({"stage": st, "dataset": name, "personas": ", ".join(s["personas"]),
                     "arms": ", ".join(s["arms"]), "regime": s.get("regime", "base"),
                     "paths": f"{lo}-{hi}", "budget group": s["budget_group"],
                     "status": status,
                     "spend (USD)": (sj or {}).get("spend", {}).get("spent_usd")})
    return rows


def plan_section(heading_prefix: str) -> str:
    """A section of docs/final-run-plan.md by its heading (rendered, not retyped)."""
    txt = (ROOT / "docs" / "final-run-plan.md").read_text()
    m = re.search(rf"^## {re.escape(heading_prefix)}.*?$(.*?)(?=^## |\Z)", txt, re.M | re.S)
    return m.group(0) if m else ""


def readme_section(title: str) -> str | None:
    p = ROOT / "README.md"
    if not p.exists():
        return None
    return p.read_text()


__all__ = ["load_config"]
