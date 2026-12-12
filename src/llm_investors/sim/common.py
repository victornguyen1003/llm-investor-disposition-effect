"""Shared plumbing: config, dataset names, event logs, atomic JSON writes."""
from __future__ import annotations

import copy
import json
import os
import threading
import time
from pathlib import Path

import yaml

from llm_investors.paths import ROOT

LOGS = ROOT / "logs"
RESULTS = ROOT / "results"
PUBLISHED_LOGS = ROOT / "published" / "logs"


def load_config(path: str | Path | None = None) -> dict:
    p = Path(path) if path else ROOT / "config" / "final.yaml"
    return yaml.safe_load(p.read_text())


def stage_names(cfg: dict, stage: str) -> list[str]:
    groups = cfg.get("stage_groups") or {}
    if stage in groups:
        return list(groups[stage])
    if stage not in cfg["stages"]:
        raise SystemExit(f"unknown stage {stage!r}; choose from "
                         f"{sorted(cfg['stages']) + sorted(groups)}")
    return [stage]


def stage_model(cfg: dict, stage: str) -> str:
    return cfg["stages"][stage].get("model") or cfg["llm"]["model"]


def dataset_name(cfg: dict, stage: str, backend: str = "openai", dry_run: bool = False) -> str:
    """final_<model>_<batch>[_<regime>][_rep<k>][_goals][_pilot][_<suffix>], plus _dummy / _dryrun."""
    st = cfg["stages"][stage]
    name = f"final_{stage_model(cfg, stage)}_{st['dataset_batch']}"
    if st.get("regime", "base") != "base":
        name += f"_{st['regime']}"
    if st.get("replicate") is not None:
        name += f"_rep{int(st['replicate'])}"
    if st.get("goals"):
        name += "_goals"
    if st.get("pilot"):
        name += "_pilot"
    if st.get("suffix"):
        name += f"_{st['suffix']}"
    if dry_run:
        return name + "_dryrun"
    if backend == "dummy":
        return name + "_dummy"
    return name


def is_test_dataset(name: str) -> bool:
    return name.endswith("_dummy") or name.endswith("_dryrun")


def llm_config(cfg: dict, stage: str, backend: str) -> dict:
    """The llm block for a stage: model, tier and replicate id applied."""
    c = copy.deepcopy(cfg["llm"])
    st = cfg["stages"][stage]
    c["backend"] = backend
    c["model"] = stage_model(cfg, stage)
    tier = (cfg["llm"].get("service_tiers") or {}).get(c["model"])
    if tier:
        c["service_tier"] = tier
    c["replicate_id"] = st.get("replicate")
    c["prices_for_model"] = (cfg["llm"].get("prices") or {}).get(c["model"])
    return c


def write_json_atomic(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=_json_default))
    tmp.replace(path)


def _json_default(o):
    try:
        return o.item()
    except AttributeError:
        return str(o)


class EventLog:
    """Append-only .jsonl log; every event is flushed, so a crashed run keeps its record."""

    def __init__(self, path: Path, run_id: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path, self.run_id = path, run_id
        self.f = open(path, "w", encoding="utf-8")

    def __call__(self, type_: str, **fields):
        rec = {"type": type_, "ts": round(time.time(), 3), "run_id": self.run_id, **fields}
        self.f.write(json.dumps(rec, ensure_ascii=False, default=_json_default) + "\n")
        self.f.flush()

    def close(self):
        self.f.close()


def read_jsonl(path: Path) -> list[dict]:
    import gzip
    opener = gzip.open if str(path).endswith(".gz") else open
    out = []
    with opener(path, "rt", encoding="utf-8") as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass            # a crashed run can leave a partial last line
    return out


def log_dir(name: str) -> Path | None:
    """logs/<name>/ if it exists, else the published gzipped copy, else None."""
    for d in (LOGS / name, PUBLISHED_LOGS / name):
        if d.is_dir():
            return d
    return None


def run_log_files(name: str) -> list[Path]:
    d = log_dir(name)
    if d is None:
        return []
    return sorted([*d.glob("run_*.jsonl"), *d.glob("run_*.jsonl.gz")])
