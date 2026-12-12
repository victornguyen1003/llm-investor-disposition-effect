"""Investor agent: builds the prompts, asks the model, validates, corrects once, falls back."""
from __future__ import annotations

from llm_investors.llm.client import CacheMiss, FatalAPIError, IncompleteLimit, RetryStop

from . import prompts
from .memory import Memory
from .parsing import InvalidReply, hold_all, parse_decision, parse_lessons

REFLECT_AFTER = (5, 10)


class Agent:
    def __init__(self, run_id: str, persona: dict, arm: str, llm, log, attempt: int = 0):
        self.run_id, self.persona, self.arm = run_id, persona, arm
        self.llm, self.log, self.attempt = llm, log, attempt
        self.memory = Memory(arm)
        self.system = prompts.system_prompt(persona["text"])
        self.reflect_system = prompts.reflect_system_prompt(persona["text"])
        self.n_calls = self.n_invalid = self.n_fallback = self.n_incomplete = 0
        self.cost = 0.0
        self.last_reasoning: str | None = None

    def _ask(self, kind: str, period: int, system: str, user: str, parser, dummy):
        """One call, and one correction message on an invalid reply. Returns (parsed, error)."""
        messages = [{"role": "user", "content": user}]
        err = None
        for attempt in range(2):
            try:
                res = self.llm.complete(system, messages, dummy=dummy, attempt=self.attempt)
            except IncompleteLimit as e:
                self.log("incomplete_stop", kind=kind, period=period, message=str(e),
                         cached=e.cached)
                raise
            except CacheMiss as e:
                self.log("cache_miss", kind=kind, period=period, message=str(e))
                raise
            except FatalAPIError as e:
                self.log("fatal_api_error", kind=kind, period=period, error=e.to_dict())
                raise
            except RetryStop as e:
                self.log("retry_stop", kind=kind, period=period, error=e.to_dict())
                raise
            self.n_calls += 1
            self.n_incomplete += res.get("incomplete_retries", 0)
            self.cost += res["cost_usd"]
            try:
                parsed, valid, err = parser(res["text"]), True, None
            except InvalidReply as e:
                parsed, valid, err = None, False, str(e)
                self.n_invalid += 1
            self.log("llm_call", kind=kind, period=period, attempt=attempt, system=system,
                     messages=messages, raw=res["text"], status=res["status"], parsed=parsed,
                     valid=valid, error=err, usage=res["usage"], latency_s=res["latency_s"],
                     cost_usd=res["cost_usd"], api_retries=res["api_retries"],
                     cached=res["cached"], cache_key=res["key"],
                     incomplete_retries=res.get("incomplete_retries", 0),
                     incomplete_usage=res.get("incomplete_usage") or {})
            if valid:
                return parsed, None
            messages = messages + [{"role": "assistant", "content": res["text"] or "(empty)"},
                                   {"role": "user", "content": prompts.correction_message(err)}]
        return None, err

    def decision_prompt(self, state: str) -> str:
        return prompts.decision_user_prompt(self.memory.block(), state)

    def decide(self, period: int, state: str, dummy=None) -> list[dict]:
        parsed, err = self._ask("decision", period, self.system, self.decision_prompt(state),
                                parse_decision, dummy)
        if parsed is None:
            self.n_fallback += 1
            self.last_reasoning = None
            self.log("fallback", kind="decision", period=period, error=err)
            return hold_all()
        self.last_reasoning = parsed["reasoning"]
        return parsed["orders"]

    def end_period(self, period: int, line: str, last_period: int, dummy_lessons=None):
        self.memory.add(line)
        if self.memory.reflects and period in REFLECT_AFTER and period < last_period:
            self.reflect(period, dummy_lessons)

    def reflection_prompt(self) -> str:
        return prompts.reflect_user_prompt(self.memory.records, self.memory.lessons, self.arm)

    def reflect(self, period: int, dummy=None):
        parsed, err = self._ask("reflection", period, self.reflect_system,
                                self.reflection_prompt(), parse_lessons, dummy)
        if parsed is None:
            self.n_fallback += 1
            self.log("fallback", kind="reflection", period=period, error=err,
                     kept_previous_lessons=bool(self.memory.lessons))
            return
        self.memory.lessons = parsed
        self.log("reflection", period=period, lessons=parsed)
