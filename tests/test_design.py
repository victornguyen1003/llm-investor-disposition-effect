"""Balanced design (plan §5.5), persona texts (§5.4) and banned terms (§5.3)."""
import itertools
import re

import numpy as np
import pandas as pd
import pytest

from llm_investors.agents import personas as PZ
from llm_investors.agents import prompts
from llm_investors.paths import ROOT

AGES = {"younger_age": 32, "older_age": 59}


@pytest.mark.parametrize("batch", ["A", "B"])
def test_balance_orthogonality_resolution(batch):
    X = PZ.design_matrix(batch)
    assert X.shape == (64, 19)
    assert ((X + 1) // 2).sum(0).tolist() == [32] * 19                 # 1. balance
    assert np.array_equal(X.T @ X, 64 * np.eye(19, dtype=int))         # 2. orthogonal
    cols = [X[:, j] for j in range(19)]
    for i, j in itertools.combinations(range(19), 2):                   # 3. resolution IV
        prod = cols[i] * cols[j]
        for c in cols:
            assert not np.array_equal(prod, c) and not np.array_equal(prod, -c)
    assert len({tuple(r) for r in X}) == 64                             # 4. distinct rows


def test_batches_disjoint():
    a = {tuple(r) for r in PZ.design_matrix("A")}
    b = {tuple(r) for r in PZ.design_matrix("B")}
    assert not a & b


def _plan_tables():
    txt = (ROOT / "docs" / "final-run-plan.md").read_text()
    rows = {}
    for line in txt.splitlines():
        m = re.match(r"^\| ([AB]\d\d) \|(.*)\|\s*$", line)
        if m:
            rows[m.group(1)] = [int(x) for x in m.group(2).split("|")]
    return rows


def test_design_equals_plan_tables():                                   # 6.
    rows = _plan_tables()
    assert len(rows) == 128
    for batch in "AB":
        for r in PZ.design_levels(batch):
            assert [r["levels"][k] for k in PZ.FACTOR_KEYS] == rows[r["id"]], r["id"]


def test_design_csv_matches_code():
    p = ROOT / PZ.DESIGN_CSV
    assert p.exists()
    saved = pd.read_csv(p)
    assert saved.equals(PZ.design_table(AGES)) or saved.astype(str).equals(
        PZ.design_table(AGES).astype(str))
    for pre in ("BL", "BC", "NL", "NC"):
        assert set(saved[saved["id"].str.startswith(pre)]["belief"]) == \
            set(PZ.BELIEF_KEY.values())
    assert (saved[~saved["id"].str.match(r"(B[LC]|N[LC])\d")]["belief"] == "none").all()
    assert saved.set_index("id").loc[["C1", "BC1", "BC5", "N1", "NC1"], "c1_cue"].tolist() == \
        [1, 1, 1, 1, 1]
    assert saved.set_index("id").loc[["N0", "NL1", "C0"], "c1_cue"].tolist() == [0, 0, 0]
    assert saved.set_index("id").loc[["N0", "N1", "NL3", "NC5", "C0"], "bare"].tolist() == \
        [1, 1, 1, 1, 0]
    assert len(saved) == 152


def test_no_banned_terms_anywhere():                                    # 5.
    for p in PZ.all_personas(AGES).values():
        assert not prompts.banned_in(p["text"]), (p["id"], prompts.banned_in(p["text"]))
        assert not prompts.banned_in(prompts.system_prompt(p["text"]))
        assert not prompts.banned_in(prompts.reflect_system_prompt(p["text"]))
    for name, t in prompts.templates().items():
        assert not prompts.banned_in(t), name


def test_fixed_personas():
    allp = PZ.all_personas(AGES)
    c0 = allp["C0"]["text"]
    assert c0 == allp["A00"]["text"]
    assert c0.startswith(PZ.INTRO + " You are 32 years old. You are a man.")
    assert "Kaohsiung" in c0 and "Taipei" not in c0
    assert allp["C1"]["text"] == c0 + " " + PZ.C1_CUE
    for i, (bid, key, sentence) in enumerate(PZ.BELIEFS, 1):
        assert allp[bid]["text"] == c0 + " " + sentence
        assert allp[bid]["belief"] == key
        bc = allp[f"BC{i}"]
        assert bc["text"] == c0 + " " + sentence + " " + PZ.C1_CUE    # belief, then the cue
        assert bc["belief"] == key and bc["kind"] == "belief_c1"
        assert allp[f"NL{i}"]["text"] == PZ.INTRO + " " + sentence           # bare backgrounds
        assert allp[f"NC{i}"]["text"] == PZ.INTRO + " " + sentence + " " + PZ.C1_CUE
    assert allp["N0"]["text"] == PZ.INTRO
    assert allp["N1"]["text"] == PZ.INTRO + " " + PZ.C1_CUE


def test_all_ones_text_has_every_level1_sentence():
    t = PZ.all_personas(AGES)["A63"]["text"]
    for key, _, s1, _ in PZ.FACTORS:
        assert s1.format(**AGES) in t
    assert "59 years old" in t


def test_feelings_only_sentences_have_no_trading_words():
    words = re.compile(r"stock|buy|sell|sold|gain|loss|cost|NT\$", re.I)
    for key, group, s1, _ in PZ.FACTORS:
        if group == "Preference, feelings only":
            assert not words.search(s1), key


def test_expand_ranges():
    ids = [p["id"] for p in PZ.expand(["A00-A07", "C0", "C1", "BL1-BL5"], age_levels=AGES)]
    assert ids == [f"A0{i}" for i in range(8)] + ["C0", "C1", "BL1", "BL2", "BL3", "BL4", "BL5"]
    with pytest.raises(ValueError):
        PZ.expand(["cross_model"], age_levels=AGES)
