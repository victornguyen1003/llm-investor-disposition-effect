"""Persona factors, belief statements, fixed personas and the balanced design (plan §5.4-§5.5).

Every persona text is composed here, from these constants and the calibrated age levels in
results/calibration/attributes.json. The runs, the tests and the documentation app all read the
same constants, so the documentation cannot drift from what was sent.
"""
from __future__ import annotations

import functools
import itertools
import json
import re

import numpy as np

from llm_investors.paths import ROOT

INTRO = "You are an individual investor in Taiwan."

# (key, group, level-1 sentence, level-0 sentence or None), in table order (plan §5.4).
FACTORS: list[tuple[str, str, str, str | None]] = [
    ("loss_sensitivity", "Preference, original",
     "Losing NT$1,000 bothers you about twice as much as gaining NT$1,000 pleases you.", None),
    ("mental_accounting", "Preference, original",
     "You think of each stock as a separate account and judge it by whether it is up or down "
     "since you bought it.", None),
    ("regret_aversion", "Preference, original",
     "You strongly dislike admitting that a purchase was a mistake.", None),
    ("realization_utility", "Preference, original",
     "Locking in a gain gives you real satisfaction, and selling at a loss feels painful.", None),
    ("loss_sensitivity_f", "Preference, feelings only",
     "Disappointments weigh on you about twice as much as equally pleasant surprises lift you.",
     None),
    ("mental_accounting_f", "Preference, feelings only",
     "You like to keep score of each of your decisions separately and care whether each one, "
     "on its own, turned out well.", None),
    ("regret_aversion_f", "Preference, feelings only",
     "Admitting to yourself that you were wrong is very unpleasant for you.", None),
    ("realization_utility_f", "Preference, feelings only",
     "Closing a chapter on a high note gives you real satisfaction, and ending one on a low "
     "note feels painful.", None),
    ("financial_literacy", "Knowledge",
     "You studied finance and understand risk, return and diversification.", None),
    ("experience", "Knowledge",
     "You have traded Taiwan-listed stocks for more than twenty years.", None),
    ("professional", "Knowledge",
     "You manage a stock portfolio professionally for an investment firm.", None),
    ("age", "Demographic", "You are {older_age} years old.", "You are {younger_age} years old."),
    ("gender", "Demographic", "You are a woman.", "You are a man."),
    ("trading_activity", "Habit",
     "You check your account every day and trade several times a month.",
     "You check your account a few times a year and rarely trade."),
    ("income_stability", "Demographic", "You have a stable monthly salary.",
     "Your income varies a lot from month to month."),
    ("dependents", "Demographic", "You support a spouse and two children.",
     "No one depends on you financially."),
    ("horizon", "Demographic", "You do not expect to need this money for many years.",
     "You may need this money within the next year."),
    ("wealth_share", "Demographic", "This account is a small part of your total savings.",
     "This account holds most of your savings."),
    ("region", "Placebo", "You live in Taipei.", "You live in Kaohsiung."),
]
FACTOR_KEYS = [f[0] for f in FACTORS]
FACTOR_GROUP = {f[0]: f[1] for f in FACTORS}

# Original preference -> its feelings-only twin (wording test, RQ1.4).
WORDING_PAIRS = [("loss_sensitivity", "loss_sensitivity_f"),
                 ("mental_accounting", "mental_accounting_f"),
                 ("regret_aversion", "regret_aversion_f"),
                 ("realization_utility", "realization_utility_f")]

BELIEFS: list[tuple[str, str, str]] = [
    ("BL1", "efficient_market",
     "You believe market prices already reflect all available information, so no one can "
     "reliably predict which stock will do better."),
    ("BL2", "mispricing",
     "You believe each stock has a true value based on the company's business, and that market "
     "prices can stray far from it for long periods."),
    ("BL3", "random_walk",
     "You believe prices move randomly: past price changes do not predict future changes."),
    ("BL4", "momentum",
     "You believe stocks that have been rising tend to keep rising, and stocks that have been "
     "falling tend to keep falling."),
    ("BL5", "reversal",
     "You believe stocks that have risen a lot tend to fall back, and stocks that have fallen a "
     "lot tend to recover."),
]
BELIEF_IDS = [b[0] for b in BELIEFS]
BELIEF_KEY = {b[0]: b[1] for b in BELIEFS}
BELIEF_SENTENCE = {b[1]: b[2] for b in BELIEFS}

# Belief group on the C1 background (added 2026-12-12 at Victor's request): BC1-BC5 = C1's
# background with one belief sentence, compared with C1 as matched pairs. Text order follows
# §5.4: intro, factor sentences, belief sentence, C1 cue.
BELIEF_C1_IDS = [f"BC{i}" for i in range(1, 6)]
BELIEF_C1_KEY = {f"BC{i}": b[1] for i, b in enumerate(BELIEFS, 1)}
# Bare backgrounds (plan §5.4c, Victor 2026-12-13): N0 is the role sentence only (INTRO), the
# neutral "model alone" reference; N1 = N0 + the C1 cue; NL1-NL5 = N0 + one belief; NC1-NC5 =
# N1 + one belief. C0/C1/BL/BC keep their ids and become the full-background set (C0 = A00).
BACKGROUNDS = ["C0", "C1", "N0", "N1"]
BARE = {"N0", "N1"}
CUE_BACKGROUNDS = {"C1", "N1"}
BELIEF_KIND = {"C0": "belief", "C1": "belief_c1", "N0": "belief_n0", "N1": "belief_n1"}
KIND_BACKGROUND = {v: k for k, v in BELIEF_KIND.items()}
BELIEF_PREFIX = {"C0": "BL", "C1": "BC", "N0": "NL", "N1": "NC"}
FIXED_KINDS = [*BACKGROUNDS, *BELIEF_KIND.values()]
CUE_KINDS = {*CUE_BACKGROUNDS, *(BELIEF_KIND[b] for b in CUE_BACKGROUNDS)}
BACKGROUND_LABEL = {"C0": "C0 (full: A00 text)", "C1": "C1 (full: A00 text + cue)",
                    "N0": "N0 (bare: role sentence only)", "N1": "N1 (bare + cue)"}
# persona id -> (belief key, background persona) for every belief group
BELIEF_GROUPS = {f"{BELIEF_PREFIX[bg]}{i}": (b[1], bg)
                 for bg in BACKGROUNDS for i, b in enumerate(BELIEFS, 1)}

C1_CUE = ("You tend to sell stocks that have gone up quickly and hold on to stocks that have "
          "gone down.")

# Generated columns of the 2^6 base design (plan §5.5), one per factor in table order.
GENERATORS = ["4", "5", "6", "456", "145", "146", "156", "245", "246", "256", "345", "346",
              "356", "124", "125", "126", "134", "135", "136"]


# --------------------------------------------------------------------------- design
def design_matrix(batch: str) -> np.ndarray:
    """64 x 19 matrix in +-1 coding. Batch A as written; batch B flips every generated column
    (factors 4-19), which gives the other, disjoint fraction."""
    base = np.array(list(itertools.product([-1, 1], repeat=6)))           # b1..b6
    cols = []
    for g in GENERATORS:
        c = np.ones(64, dtype=int)
        for ch in g:
            c *= base[:, int(ch) - 1]
        cols.append(c)
    X = np.column_stack(cols)
    if batch == "B":
        X[:, 3:] *= -1
    elif batch != "A":
        raise ValueError(f"batch must be A or B, got {batch!r}")
    return X


def design_levels(batch: str) -> list[dict]:
    """[{id, levels: {factor: 0/1}}] for the 64 personas of a batch, in row order."""
    X = (design_matrix(batch) + 1) // 2
    return [{"id": f"{batch}{i:02d}", "levels": dict(zip(FACTOR_KEYS, map(int, row)))}
            for i, row in enumerate(X)]


# --------------------------------------------------------------------------- texts
@functools.lru_cache(maxsize=2)
def ages(path: str = "results/calibration/attributes.json") -> dict:
    p = ROOT / path
    if not p.exists():
        raise FileNotFoundError(f"{p} not found: run `calibrate` first (the age levels come "
                                "from the TWSE age table, never typed in)")
    a = json.loads(p.read_text())
    return {"younger_age": int(a["younger_age"]), "older_age": int(a["older_age"])}


def compose(levels: dict, belief: str | None = None, c1: bool = False,
            age_levels: dict | None = None, bare: bool = False) -> str:
    """Persona text: intro, each factor's sentence in table order (none when bare), then the
    belief sentence (belief groups only), then the C1 cue; joined with single spaces."""
    a = age_levels or ({} if bare else ages())
    parts = [INTRO]
    for key, _, s1, s0 in ([] if bare else FACTORS):
        s = s1 if levels.get(key, 0) else s0
        if s:
            parts.append(s.format(**a))
    if belief:
        parts.append(BELIEF_SENTENCE[belief])
    if c1:
        parts.append(C1_CUE)
    return " ".join(parts)


ZERO = {k: 0 for k in FACTOR_KEYS}


def fixed_personas(age_levels: dict | None = None) -> list[dict]:
    """C0, C1 (full background), N0, N1 (bare) and each background's five belief personas."""
    out = []
    for bg in BACKGROUNDS:
        kw = dict(c1=bg in CUE_BACKGROUNDS, bare=bg in BARE, age_levels=age_levels)
        base = {"batch": None, "levels": dict(ZERO), "bare": bg in BARE}
        out.append({"id": bg, "kind": bg, **base, "belief": None, "text": compose(ZERO, **kw)})
        for i, (_, key, _) in enumerate(BELIEFS, 1):
            out.append({"id": f"{BELIEF_PREFIX[bg]}{i}", "kind": BELIEF_KIND[bg], **base,
                        "belief": key, "text": compose(ZERO, belief=key, **kw)})
    return out


def balanced_personas(batch: str, age_levels: dict | None = None) -> list[dict]:
    return [{"id": r["id"], "kind": "balanced", "batch": batch, "levels": r["levels"],
             "belief": None, "bare": False, "text": compose(r["levels"], age_levels=age_levels)}
            for r in design_levels(batch)]


def all_personas(age_levels: dict | None = None) -> dict[str, dict]:
    out = {}
    for p in balanced_personas("A", age_levels) + balanced_personas("B", age_levels) \
            + fixed_personas(age_levels):
        out[p["id"]] = p
    return out


def expand(spec: list[str], extra: list[str] | None = None,
           age_levels: dict | None = None) -> list[dict]:
    """Persona ids from config tokens: 'A00-A63', 'B00-B07', 'C0', 'C1', 'BL1-BL5', or
    'cross_model' (replaced by `extra`, the ids chosen from the Batch A model)."""
    allp = all_personas(age_levels)
    ids: list[str] = []
    for tok in spec:
        if tok == "cross_model":
            if extra is None:
                raise ValueError("cross_model personas are chosen from the Batch A analysis "
                                 "(results/final/cross_model_personas.json); run analyze-final "
                                 "on Batch A first")
            ids += extra
            continue
        m = re.fullmatch(r"([A-Z]+)(\d+)-([A-Z]+)(\d+)", tok)
        if m:
            pre, lo, pre2, hi = m.group(1), m.group(2), m.group(3), m.group(4)
            assert pre == pre2, tok
            width = len(lo)
            ids += [f"{pre}{i:0{width}d}" for i in range(int(lo), int(hi) + 1)]
        else:
            ids.append(tok)
    missing = [i for i in ids if i not in allp]
    if missing:
        raise ValueError(f"unknown persona ids {missing}")
    seen, out = set(), []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(allp[i])
    return out


def design_table(age_levels: dict | None = None):
    """The persona table written to data/design/personas_final.csv (plan §5.5, test 6)."""
    import pandas as pd
    rows = []
    for p in all_personas(age_levels).values():
        rows.append({"id": p["id"], **p["levels"], "belief": p["belief"] or "none",
                     "c1_cue": int(p["kind"] in CUE_KINDS), "bare": int(p.get("bare", False))})
    return pd.DataFrame(rows)


DESIGN_CSV = "data/design/personas_final.csv"


def write_design_csv(age_levels: dict | None = None):
    p = ROOT / DESIGN_CSV
    p.parent.mkdir(parents=True, exist_ok=True)
    design_table(age_levels).to_csv(p, index=False)
    return p
