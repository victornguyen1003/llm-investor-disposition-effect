"""Loaders for the raw calibration inputs (plan §5.6). Nothing here is written back.

TEJ export `data/raw/allcompany_20y.csv`: daily, UTF-8 with BOM, English headers: CO_ID, Name,
Date (YYYYMMDD), Unadj Close Price, ROI_D% (daily simple return in percent), YYYY/MM (unused),
Market (each company's CURRENT market), TSE ID, TSE Industry.

Universe: every common stock with a TSE Industry, TSE and OTC, listed or delisted, whatever its
`Market` value (delisted companies show UNPUB / PUB today, so filtering on Market would drop
them). Rows with `TSE Industry` = N.A. (ETFs, indices, funds, REITs) and TDRs (`W91 TDR`) are
dropped.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import numpy as np
import pandas as pd

from llm_investors.paths import ROOT

TEJ_COLS = {"CO_ID": "co_id", "Date": "date", "Unadj Close Price": "close", "ROI_D%": "roi",
            "Market": "market", "TSE Industry": "industry"}
EXCLUDED_INDUSTRIES = {"N.A.", "", "W91 TDR"}
TAIEX_ID = "Y9999-TSE Taiex"


def resolve(path: str | Path) -> Path:
    p = Path(path)
    return p if p.is_absolute() else ROOT / p


def load_tej(path: str | Path, chunksize: int = 500_000) -> tuple[pd.DataFrame, pd.DataFrame,
                                                                   dict]:
    """(universe rows, TAIEX rows, counts). Universe rows: stock (4-digit code), date, close,
    ret_ln (daily log return ln(1 + ROI_D%/100)). Each chunk is reduced to compact numeric
    columns at once, so the 0.9 GB export fits in a few hundred MB."""
    p = resolve(path)
    if not p.exists():
        raise FileNotFoundError(f"TEJ export not found at {p} (calibration.tej_path)")
    keep, taiex = [], []
    n_rows = 0
    all_ids: set[str] = set()
    excluded: dict[str, set] = {}
    market_of: dict[str, str] = {}
    for chunk in pd.read_csv(p, encoding="utf-8-sig", dtype=str, usecols=list(TEJ_COLS),
                             chunksize=chunksize):
        chunk = chunk.rename(columns=TEJ_COLS)
        n_rows += len(chunk)
        chunk["industry"] = chunk["industry"].fillna("").str.strip()
        all_ids.update(chunk["co_id"].unique())
        tx = chunk[chunk["co_id"] == TAIEX_ID]
        if len(tx):
            taiex.append(pd.DataFrame({
                "date": pd.to_datetime(tx["date"].str.strip(), format="%Y%m%d"),
                "ret_ln": np.log1p(pd.to_numeric(tx["roi"], errors="coerce") / 100.0),
                "close": pd.to_numeric(tx["close"], errors="coerce")}))
        bad = chunk["industry"].isin(EXCLUDED_INDUSTRIES)
        for ind, g in chunk[bad].groupby("industry"):
            excluded.setdefault(ind or "(blank)", set()).update(g["co_id"].unique())
        c = chunk[~bad]
        stock = c["co_id"].str.split("-", n=1).str[0].str.strip()
        for sid, mk in zip(stock.drop_duplicates(), c.loc[stock.drop_duplicates().index,
                                                          "market"]):
            market_of.setdefault(sid, (mk or "").strip())
        keep.append(pd.DataFrame({
            "stock": stock.astype("category"),
            "date": pd.to_datetime(c["date"].str.strip(), format="%Y%m%d"),
            "close": pd.to_numeric(c["close"], errors="coerce").astype("float32"),
            "ret_ln": np.log1p(pd.to_numeric(c["roi"], errors="coerce") / 100.0)}))
        del chunk, c
    d = pd.concat(keep, ignore_index=True)
    del keep
    d["stock"] = d["stock"].astype(str).astype("category")
    d = (d.drop_duplicates(["stock", "date"]).sort_values(["stock", "date"])
         .reset_index(drop=True))
    tx = pd.concat(taiex, ignore_index=True).sort_values("date") if taiex else \
        pd.DataFrame(columns=["date", "ret_ln", "close"])
    stocks = d["stock"].cat.categories if hasattr(d["stock"], "cat") else d["stock"].unique()
    mk = pd.Series({s: market_of.get(s, "") for s in stocks})
    counts = {"rows_in_file": int(n_rows), "ids_in_file": len(all_ids),
              "ids_excluded_by_industry": {k: len(v) for k, v in excluded.items()},
              "rows_universe": int(len(d)), "stocks_universe": int(d["stock"].nunique()),
              "universe_current_market_counts": {k: int(v) for k, v in
                                                 mk.value_counts().items()},
              "non_4_digit_codes_in_universe": int((~pd.Series(list(stocks))
                                                    .str.fullmatch(r"\d{4}")).sum())}
    return d, tx, counts


def _num(s: str) -> float | None:
    s = (s or "").replace(",", "").replace("%", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def load_tdcc_age(path: str | Path) -> dict:
    """TWSE "Investors with Trading Accounts by Age" table (the name says TDCC for history).

    {title, brackets: [{label, lo, hi, male, female, total}], institutions}. Bracket ages are
    inclusive: "20--30 Years" -> lo 20, hi 30; "61Years & Over" -> hi None."""
    p = resolve(path)
    rows = list(csv.reader(p.read_text(encoding="utf-8-sig").splitlines()))
    title = rows[0][0].strip() if rows and rows[0] else ""
    header = next(r for r in rows if r and r[0].strip().lower() == "age")
    by_sex = {}
    for r in rows:
        if len(r) > 1 and r[1].strip() in ("Male", "Female", "Total"):
            by_sex[r[1].strip().lower()] = r
    brackets, inst = [], None
    for j, lab in enumerate(header):
        lab = lab.strip()
        if j < 2 or not lab or lab.lower() == "total":
            continue
        if "institution" in lab.lower():
            inst = _num(by_sex["total"][j])
            continue
        nums = [int(x) for x in re.findall(r"\d+", lab)]
        lo, hi = (nums[0], None) if "over" in lab.lower() else (nums[0], nums[1])
        brackets.append({"label": lab, "lo": lo, "hi": hi,
                         **{s: _num(by_sex[s][j]) for s in ("male", "female", "total")
                            if s in by_sex}})
    return {"title": title, "brackets": brackets, "institutions": inst}
