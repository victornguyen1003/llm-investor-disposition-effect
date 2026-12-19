"""Account arithmetic, state block, memory lines, prompt identity across arms, PGR/PLR."""
import numpy as np
import pytest

from llm_investors.agents import prompts
from llm_investors.agents.memory import Memory, record_line
from llm_investors.analysis import stats as S
from llm_investors.envs import market as M
from llm_investors.measure import odean
from llm_investors.paths import ROOT

# results/calibration/ is derived from licensed data and not in git; `calibrate` builds it.
needs_calibration = pytest.mark.skipif(
    not (ROOT / "results" / "calibration" / "prices.json").exists(),
    reason="results/calibration/ not found (run `calibrate` with the licensed data)")


def px(**kw):
    base = {s: 100.0 for s in M.LABELS}
    base.update(kw)
    return base


def order(s, a, q):
    return {"stock": s, "action": a, "quantity": q, "reason": ""}


def test_average_cost_and_reopen():
    acct = M.Account.initial()
    acct.execute([order("A", "buy", 100)], px(A=120.0), 1)
    assert acct.pos["A"].shares == 200 and acct.pos["A"].avg_cost == pytest.approx(110.0)
    acct.execute([order("A", "sell", 50)], px(A=90.0), 2)
    assert acct.pos["A"].avg_cost == pytest.approx(110.0)              # selling keeps avg
    acct.execute([order("A", "sell", 150)], px(A=90.0), 3)
    acct.execute([order("A", "buy", 10)], px(A=80.0), 4)
    assert acct.pos["A"].avg_cost == 80.0 and acct.pos["A"].opened == 4


def test_sells_first_fund_buys_and_sell_clipping():
    acct = M.Account(0.0, {s: M.Position(100, 100.0, 0) for s in M.LABELS})
    trades, rej = acct.execute([order("B", "buy", 50), order("A", "sell", 150)], px(), 1)
    assert [t["action"] for t in trades] == ["sell", "buy"]
    assert acct.pos["A"].shares == 0 and acct.pos["B"].shares == 150
    assert rej == [{"stock": "A", "action": "sell", "requested": 150, "executed": 100,
                    "reason": "sell exceeds shares held"}]
    assert acct.cash == pytest.approx(10_000 - 5_000)


def test_buys_scaled_proportionally():
    acct = M.Account(1000.0, {s: M.Position(0, 0.0, 0) for s in M.LABELS})
    trades, rej = acct.execute([order("A", "buy", 10), order("E", "buy", 10)], px(), 1)
    # cost 2,000 for 1,000 cash: both scaled by 0.5, no stock favoured by its label
    assert {t["stock"]: t["quantity"] for t in trades} == {"A": 5, "E": 5}
    assert len(rej) == 2 and acct.cash == pytest.approx(0.0)


def test_buy_scaling_rounds_down():
    acct = M.Account(1000.0, {s: M.Position(0, 0.0, 0) for s in M.LABELS})
    trades, _ = acct.execute([order("A", "buy", 7), order("B", "buy", 7)], px(), 1)
    assert sum(t["quantity"] * 100 for t in trades) <= 1000
    assert {t["quantity"] for t in trades} == {5}


def test_state_block_format():
    prices = np.full((16, 5), 100.0)
    prices[1] = [104.2, 97.1, 100, 100, 100]
    acct = M.Account.initial()
    acct.pos["B"] = M.Position(0, 0.0, 0)
    s = M.state_block(1, 15, acct, prices)
    assert s.startswith("Period 1 of 15.\nCash: 50,000.00\n")
    assert "Stock A | 100 | 100.00 | 104.20 | +4.2%" in s
    assert "Stock B | 0 | - | 97.10 | -" in s
    assert "stock | month 0 | today" in s
    assert "Stock A | 100.00 | 104.20" in s


def test_record_line():
    trades = [{"stock": "A", "action": "sell", "quantity": 20, "price": 104.2, "avg_cost": 100.0},
              {"stock": "C", "action": "buy", "quantity": 10, "price": 97.1, "avg_cost": 100.0}]
    assert record_line(2, 101000.0, 100000.0, trades) == (
        "Period 2: account value 101,000.00 (+1.0% since the previous period). You sold 20 of "
        "Stock A at 104.20 (+4.2% vs your average cost); bought 10 of Stock C at 97.10.")
    assert record_line(1, 100000.0, None, []) == \
        "Period 1: account value 100,000.00. You made no trades."


def test_log_and_reflect_arms_identical_through_period_5():
    mems = {a: Memory(a) for a in ("log", *prompts.REFLECT_ARMS)}
    for t in range(1, 6):
        blocks = {a: prompts.decision_user_prompt(m.block(), f"STATE {t}")
                  for a, m in mems.items()}
        assert len(set(blocks.values())) == 1
        for m in mems.values():
            m.add(f"Period {t}: line")
    for a in prompts.REFLECT_ARMS:
        mems[a].lessons = ["x", "y", "z"]
    assert mems["reflect"].block() != mems["log"].block()
    assert mems["reflect"].block().endswith(
        "\n\nLessons from your own trading so far:\n1. x\n2. y\n3. z")


def test_none_arm_and_period_1_start_with_state():
    u = prompts.decision_user_prompt(Memory("log").block(), "Period 1 of 15.")
    assert u == "Period 1 of 15.\n\nWhat do you do this period? Reply with the JSON object only."


def test_reflection_prompts_differ_only_in_goal():
    texts = {a: prompts.reflect_user_prompt(["Period 1: x."], [], a) for a in prompts.REFLECT_ARMS}
    assert len(set(texts.values())) == 3
    assert all("JSON" in t for t in texts.values())


def obs(period, price, cost, sold):
    return {"period": period, "price": price, "avg_cost": cost, "sold": sold}


def test_pgr_plr_hand_example():
    o = [obs(1, 110, 100, True), obs(1, 90, 100, False), obs(1, 120, 100, False),
         obs(2, 90, 100, False), obs(2, 110, 100, False),                 # no sale in month 2
         obs(3, 100, 100, True), obs(3, 80, 100, True)]                   # equal is skipped
    od = odean.disposition(o, True)
    assert (od["RG"], od["RL"], od["PG"], od["PL"]) == (1, 1, 1, 1)
    assert od["PGR"] == 0.5 and od["PLR"] == 0.5 and od["DE"] == 0
    ba = odean.disposition(o, False)
    assert (ba["RG"], ba["RL"], ba["PG"], ba["PL"]) == (1, 1, 2, 2)


def test_undefined_de_is_missing_not_zero():
    assert odean.disposition([obs(1, 110, 100, False)], True)["DE"] is None
    assert odean.disposition([obs(1, 110, 100, True)], True)["DE"] is None  # no losers
    r = S.ratios(np.array([[1, 0, 1, 0]]))
    assert np.isnan(r["DE"][0])


@needs_calibration
def test_price_paths_deterministic_and_regimes():
    cal = M.load_calibration()
    p1, m1 = M.price_path(0, "base", 20261211, cal=cal)
    p2, _ = M.price_path(0, "base", 20261211, cal=cal)
    assert np.array_equal(p1, p2) and p1.shape == (16, 5) and (p1[0] == 100).all()
    assert m1["seed"] == 20261211
    pb, mb = M.price_path(100, "bull", 20261211, cal=cal)
    assert mb["mu"] == cal["regimes"]["classes"]["bull"]["mu"]
