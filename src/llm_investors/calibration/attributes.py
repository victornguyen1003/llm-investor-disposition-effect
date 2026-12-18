"""Age levels from the TWSE table "Investors with Trading Accounts by Age" (plan §5.6; the plan
calls it TDCC, and the tdcc_* names in code and config are kept from then).

younger_age = interpolated median age over the 20-30 and 31-40 brackets (0-19 excluded: those
accounts are held for minors); older_age = interpolated median over 41-50, 51-60 and 61+.
Interpolation is linear within the bracket that holds the median, treating 20-30 as [20, 31),
31-40 as [31, 41) and so on. Individuals only (the institutions column is dropped). Both are
rounded to whole years.
"""
from __future__ import annotations

from . import sources

YOUNGER = ("20", "31")          # bracket lower bounds
OLDER = ("41", "51", "61")
TOP_AGE = 90                    # upper end of the open 61+ bracket (only used if the median
                                # fell inside it)


def bracket_median(brackets: list[dict]) -> float:
    total = sum(b["total"] for b in brackets)
    half, cum = total / 2, 0.0
    for b in brackets:
        lo = b["lo"]
        hi = b["hi"] + 1 if b["hi"] is not None else TOP_AGE
        if cum + b["total"] >= half:
            return lo + (half - cum) / b["total"] * (hi - lo)
        cum += b["total"]
    raise ValueError("empty brackets")


def calibrate_attributes(cal_cfg: dict) -> dict:
    tdcc = sources.load_tdcc_age(cal_cfg["tdcc_age_path"])
    br = tdcc["brackets"]
    young = [b for b in br if str(b["lo"]) in YOUNGER]
    old = [b for b in br if str(b["lo"]) in OLDER]
    if len(young) != 2 or len(old) != 3:
        raise ValueError(f"unexpected age-table brackets: {[b['label'] for b in br]}")
    y, o = bracket_median(young), bracket_median(old)
    return {
        "younger_age": int(round(y)), "older_age": int(round(o)),
        "younger_age_exact": round(y, 3), "older_age_exact": round(o, 3),
        "younger_bins": [b["label"] for b in young], "older_bins": [b["label"] for b in old],
        "excluded_bins": [b["label"] for b in br if b not in young and b not in old]
        + ["Others (Institutions)"],
        "method": ("Median age within each group of bins by linear interpolation inside the "
                   "bin that holds the median ([20, 31), [31, 41), ...); individuals only; "
                   "rounded to whole years."),
        "source_title": tdcc["title"], "table_edition": cal_cfg.get("tdcc_edition"),
        "source_url": cal_cfg.get("tdcc_source_url"), "file": str(cal_cfg["tdcc_age_path"]),
        "brackets": br,
    }
