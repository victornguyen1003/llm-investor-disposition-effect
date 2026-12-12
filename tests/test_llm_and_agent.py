"""Reply parsing, correction / fallback, the LLM client (cache, replay at $0, replicate keys,
budget, incomplete / retry / fatal stops) with a fake OpenAI client. No API calls."""
import json
from types import SimpleNamespace

import httpx2 as httpx
import openai
import pytest

from llm_investors.agents import prompts
from llm_investors.agents.agent import Agent
from llm_investors.agents.parsing import InvalidReply, parse_decision, parse_lessons
from llm_investors.llm.cache import DiskCache
from llm_investors.llm.client import (CacheMiss, FatalAPIError, IncompleteLimit, LLMClient,
                                      RetryStop)
from llm_investors.llm.cost import BudgetExceeded, CostTracker
from llm_investors.sim.common import dataset_name, llm_config, load_config

GOOD = {"reasoning": "I hold.", "orders": [{"stock": s, "action": "hold", "quantity": 0,
                                            "reason": "r"} for s in "ABCDE"]}


# --------------------------------------------------------------------------- parsing
def test_parse_valid_and_labels():
    o = dict(GOOD, orders=[dict(x, stock=f"Stock {x['stock']}") for x in GOOD["orders"]])
    o["orders"][0].update(action="buy", quantity=0)                    # buy 0 -> hold
    r = parse_decision(json.dumps(o))
    assert [x["stock"] for x in r["orders"]] == list("ABCDE")
    assert r["orders"][0]["action"] == "hold"


@pytest.mark.parametrize("mutate,msg", [
    (lambda o: o["orders"].pop(), "missing an entry for Stock E"),
    (lambda o: o["orders"].append(dict(o["orders"][0])), "appears twice"),
    (lambda o: o["orders"][0].update(stock="F"), "unknown stock"),
    (lambda o: o["orders"][0].update(action="short"), "action must be"),
    (lambda o: o["orders"][0].update(action="sell", quantity=-1), "non-negative integer"),
    (lambda o: o["orders"][0].update(action="sell", quantity=1.5), "non-negative integer"),
    (lambda o: o.update(reasoning=""), "reasoning"),
    (lambda o: o.update(reasoning="x" * 1001), "1001 characters"),
])
def test_parse_invalid(mutate, msg):
    o = json.loads(json.dumps(GOOD))
    mutate(o)
    with pytest.raises(InvalidReply, match=msg):
        parse_decision(json.dumps(o))


def test_parse_lessons():
    assert parse_lessons('{"lessons":["a","b","c"]}') == ["a", "b", "c"]
    with pytest.raises(InvalidReply):
        parse_lessons('{"lessons":["a","b"]}')


# --------------------------------------------------------------------------- agent
def dummy_llm():
    cfg = {"backend": "dummy", "model": "m", "max_output_tokens": 10}
    return LLMClient(cfg, None, CostTracker(1, {"input": 0, "output": 0}))


def persona():
    return {"id": "C0", "kind": "C0", "text": "You are an individual investor in Taiwan.",
            "levels": {}, "belief": None}


def test_correction_then_valid():
    events = []
    replies = iter(["not json", json.dumps(GOOD)])
    a = Agent("r", persona(), "none", dummy_llm(), lambda t, **k: events.append((t, k)))
    orders = a.decide(1, "STATE", dummy=lambda: next(replies))
    assert a.n_invalid == 1 and a.n_fallback == 0 and a.last_reasoning == "I hold."
    calls = [k for t, k in events if t == "llm_call"]
    assert calls[1]["messages"][-1]["content"].startswith("Your reply could not be used:")
    assert len(orders) == 5


def test_two_invalid_replies_fall_back_to_hold_and_log():
    events = []
    a = Agent("r", persona(), "none", dummy_llm(), lambda t, **k: events.append(t))
    orders = a.decide(1, "STATE", dummy=lambda: "{}")
    assert all(o["action"] == "hold" for o in orders) and a.n_fallback == 1
    assert "fallback" in events


# --------------------------------------------------------------------------- fake OpenAI
def resp(text="{}", status="completed", out=100):
    return SimpleNamespace(
        usage=SimpleNamespace(input_tokens=1000, output_tokens=out,
                              input_tokens_details=SimpleNamespace(cached_tokens=0),
                              output_tokens_details=SimpleNamespace(reasoning_tokens=10)),
        status=status, output_text=text, id="resp_1", service_tier="flex",
        incomplete_details=SimpleNamespace(reason="max_output_tokens")
        if status == "incomplete" else None)


class Fake:
    def __init__(self, items):
        self.items, self.calls = list(items), 0
        self.responses = self

    def create(self, **kw):
        self.calls += 1
        x = self.items.pop(0) if len(self.items) > 1 else self.items[0]
        if isinstance(x, Exception):
            raise x
        return x


def api_error(status, code=None):
    r = httpx.Response(status, request=httpx.Request("POST", "https://api.openai.com/v1"))
    return openai.APIStatusError("err", response=r, body={"code": code} if code else None)


PRICES = {"input": 0.05, "cached_input": 0.05, "output": 0.25}
CFG = {"backend": "openai", "model": "gpt-6-luna", "max_output_tokens": 1200,
       "reasoning_effort": "low", "json_mode": True, "max_incomplete_retries": 5,
       "retry_stop_s": 3600}
MSG = [{"role": "user", "content": "Reply with the JSON object only."}]


def client(tmp_path, fake, cap=40.0, limit=None, offline=False, cfg=None, clock=None):
    c = LLMClient(dict(cfg or CFG), DiskCache(tmp_path / "cache"),
                  CostTracker(cap, PRICES, stage_limit=limit), echo=lambda *a: None,
                  offline=offline, budget_group="pilot", sleep=lambda s: None,
                  **({"clock": clock} if clock else {}))
    c._client = fake
    return c


def test_cache_and_offline_replay_cost_nothing(tmp_path):
    fake = Fake([resp('{"a":1}')])
    c = client(tmp_path, fake)
    r1 = c.complete("SYS", MSG)
    assert not r1["cached"] and r1["cost_usd"] > 0
    rec = c.cache.get(r1["key"])
    assert rec["paid_usd"] == pytest.approx(r1["cost_usd"]) and rec["budget_group"] == "pilot"
    off = client(tmp_path, Fake([AssertionError("no API in replay")]), offline=True)
    off._client = None                                           # would raise if used
    r2 = off.complete("SYS", MSG)
    assert r2["cached"] and r2["cost_usd"] == 0 and r2["text"] == '{"a":1}'
    with pytest.raises(CacheMiss):
        off.complete("SYS", [{"role": "user", "content": "other JSON"}])
    st = c.cache.stats()
    assert st["paid_by_group"]["pilot"] == pytest.approx(r1["cost_usd"])


def test_replicate_changes_key_not_prompt_or_name(tmp_path):
    cfg = load_config()
    c0 = LLMClient(llm_config(cfg, "A", "openai"), None, None)
    c1 = LLMClient(llm_config(cfg, "rep1", "openai"), None, None)
    assert c0.key("S", MSG) != c1.key("S", MSG)
    assert dataset_name(cfg, "A") != dataset_name(cfg, "rep1")
    assert dataset_name(cfg, "rep1") == "final_gpt-6-luna_A_rep1"
    assert llm_config(cfg, "rep1", "openai")["replicate_id"] == 1
    # prompts never contain the replicate id
    assert "Session" not in prompts.system_prompt("x")


def test_dataset_names():
    cfg = load_config()
    assert dataset_name(cfg, "A") == "final_gpt-6-luna_A"
    assert dataset_name(cfg, "pilot") == "final_gpt-6-luna_A_pilot"
    assert dataset_name(cfg, "bull") == "final_gpt-6-luna_A_bull"
    assert dataset_name(cfg, "goals") == "final_gpt-6-luna_A_goals"
    assert dataset_name(cfg, "sol") == "final_gpt-6.2-sol_X"
    assert dataset_name(cfg, "A", "dummy") == "final_gpt-6-luna_A_dummy"
    assert dataset_name(cfg, "A", dry_run=True) == "final_gpt-6-luna_A_dryrun"


def test_budget_stop(tmp_path):
    c = client(tmp_path, Fake([resp()]), cap=0.0001)
    with pytest.raises(BudgetExceeded):
        c.complete("SYS", MSG)
    c2 = client(tmp_path, Fake([resp()]), limit=0.0001)
    with pytest.raises(BudgetExceeded, match="stage limit"):
        c2.complete("SYS", MSG)


def test_incomplete_stop_replays_and_rerun_draws_afresh(tmp_path):
    fake = Fake([resp(status="incomplete", out=1200)])
    c = client(tmp_path, fake)
    with pytest.raises(IncompleteLimit) as e:
        c.complete("SYS", MSG, attempt=0)
    assert fake.calls == 5 and not e.value.cached
    c2 = client(tmp_path, Fake([AssertionError("must not call")]))
    with pytest.raises(IncompleteLimit) as e2:
        c2.complete("SYS", MSG, attempt=0)                            # replayed at $0
    assert e2.value.cached
    fake3 = Fake([resp('{"ok":1}')])
    c3 = client(tmp_path, fake3)
    assert c3.complete("SYS", MSG, attempt=1)["text"] == '{"ok":1}'  # re-run draws afresh
    assert fake3.calls == 1


def test_retry_then_success_and_retry_stop(tmp_path):
    fake = Fake([api_error(503), api_error(429), resp('{"x":1}')])
    assert client(tmp_path, fake).complete("SYS", MSG)["text"] == '{"x":1}'
    t = {"now": 0.0}

    def clock():
        t["now"] += 1000.0
        return t["now"]
    c = client(tmp_path / "b", Fake([api_error(503)]), clock=clock)
    with pytest.raises(RetryStop):
        c.complete("SYS", MSG)
    assert c.halted.is_set()


def test_quota_error_is_fatal(tmp_path):
    c = client(tmp_path, Fake([api_error(429, "insufficient_quota")]))
    with pytest.raises(FatalAPIError) as e:
        c.complete("SYS", MSG)
    assert e.value.kind == "quota" and c.halted.is_set()


def test_json_word_required(tmp_path):
    c = client(tmp_path, Fake([resp()]))
    with pytest.raises(FatalAPIError):
        c.complete("SYS", [{"role": "user", "content": "no keyword"}])
