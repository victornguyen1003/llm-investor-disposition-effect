"""LLM client: OpenAI Responses API + disk cache + budget + retries (plan §4.1-§4.3).

Failure policy:
- retried with exponential backoff (capped at 5 minutes between attempts): timeouts (408, 504,
  522, 524, client timeouts), rate limits (429 that is not a quota error), 503 / Flex capacity
  ("resource unavailable"), gateway errors (502, 520, 521, 523). If one request is still failing
  after `retry_stop_s` (60 minutes) of retries, RetryStop is raised and the stage stops cleanly.
- fatal (FatalAPIError, never retried): quota, billing or spend-limit errors and every other API
  error. The first one halts every thread before its next call.
- incomplete replies (output cap hit) are retried and charged, never parsed or cached; after
  `max_incomplete_retries` in a row, IncompleteLimit is raised and that run stops. The stop is
  recorded in the cache under a marker key for that run attempt, so an identical re-run replays
  it at $0, while the planned re-run of the run (attempt 1) draws afresh.

Backends: `openai` (real calls) and `dummy` (the caller's rule-based reply, no API, no cost).
Dry run: nothing is sent, the dummy reply is used, and prompt sizes are recorded for the
projection. `offline=True` (--replay) never creates an API client: a cache miss raises CacheMiss.
"""
from __future__ import annotations

import random
import re
import threading
import time

from .cache import DiskCache, request_key
from .cost import BudgetExceeded, CostTracker  # noqa: F401  (re-exported)

USAGE_KEYS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_tokens")


class IncompleteLimit(RuntimeError):
    def __init__(self, message: str, cached: bool = False):
        super().__init__(message)
        self.cached = cached


class CacheMiss(RuntimeError):
    """Offline replay needed a reply that is not in the cache (the prompts changed)."""


class Halted(RuntimeError):
    """The stage was already stopped (fatal error or retry stop); no further calls are made."""


class RetryStop(RuntimeError):
    """One request kept failing with retryable errors for longer than retry_stop_s."""

    def __init__(self, error: Exception, elapsed_s: float, attempts: int):
        self.error_type = type(error).__name__
        self.status = getattr(error, "status_code", None)
        self.code = _error_code(error)
        self.detail = str(getattr(error, "message", None) or error)[:500]
        self.elapsed_s, self.attempts = elapsed_s, attempts
        super().__init__(f"retryable error for {elapsed_s / 60:.0f} min ({attempts} attempts): "
                         f"{self.error_type} (status {self.status}): {self.detail}")

    def to_dict(self) -> dict:
        return {"kind": "retry_stop", "error_type": self.error_type, "status": self.status,
                "code": self.code, "message": self.detail, "elapsed_s": round(self.elapsed_s),
                "attempts": self.attempts}


class FatalAPIError(RuntimeError):
    """kind: "quota" (quota, billing or spend limit) or "api_error"."""

    def __init__(self, kind: str, error: Exception):
        self.kind = kind
        self.error_type = type(error).__name__
        self.status = getattr(error, "status_code", None)
        self.code = _error_code(error)
        self.request_id = getattr(error, "request_id", None)
        self.detail = str(getattr(error, "message", None) or error)[:500]
        super().__init__(f"{kind}: {self.error_type} (status {self.status}, code {self.code}): "
                         f"{self.detail}")

    def to_dict(self) -> dict:
        return {"kind": self.kind, "error_type": self.error_type, "status": self.status,
                "code": self.code, "request_id": self.request_id, "message": self.detail}


QUOTA_CODES = {"insufficient_quota", "billing_hard_limit_reached", "billing_not_active",
               "budget_exceeded", "spend_limit_exceeded", "usage_limit_exceeded"}
QUOTA_WORDS = re.compile(r"quota|billing|spend(ing)? limit|budget|usage limit|credit balance",
                         re.I)
RETRY_CODES = {"rate_limit_exceeded", "resource_unavailable"}
RETRY_STATUS = {408, 429, 502, 503, 504, 520, 521, 522, 523, 524}
UNAVAILABLE = re.compile(r"resource[ _]unavailable|resource_exhausted", re.I)


def classify_error(e: Exception) -> str:
    """'retry' | 'quota' | 'api_error'. Quota first: an exhausted quota arrives as HTTP 429."""
    import openai
    code = str(_error_code(e) or "")
    text = f"{code} {getattr(e, 'message', '') or e}"
    if code in QUOTA_CODES:
        return "quota"
    if code in RETRY_CODES:
        return "retry"
    if isinstance(e, openai.APIStatusError) and QUOTA_WORDS.search(text):
        return "quota"
    if isinstance(e, openai.APITimeoutError):
        return "retry"
    if isinstance(e, openai.APIStatusError):
        if e.status_code in RETRY_STATUS or UNAVAILABLE.search(text):
            return "retry"
    return "api_error"


class LLMClient:
    def __init__(self, llm_cfg: dict, cache: DiskCache, cost: CostTracker, dry_run: bool = False,
                 echo=print, offline: bool = False, budget_group: str | None = None,
                 sleep=time.sleep, clock=time.monotonic):
        self.cfg = llm_cfg
        self.backend = llm_cfg["backend"]
        self.cache, self.cost = cache, cost
        self.dry_run, self.offline = dry_run, offline
        self.echo = echo
        self.budget_group = budget_group
        self.lock = threading.Lock()
        self.halted = threading.Event()
        self._key_locks: dict[str, threading.Lock] = {}
        self._client = None
        self._sleep, self._clock = sleep, clock
        self.projection = {"calls": 0, "prompt_chars": 0}
        self.counters = {"rate_limit_retries": 0, "other_retries": 0}

    # ------------------------------------------------------------------ keys
    def key(self, system: str, messages: list[dict]) -> str:
        c = self.cfg
        fields = dict(backend=self.backend, model=c["model"], effort=c.get("reasoning_effort"),
                      max_tokens=c["max_output_tokens"], json_mode=c.get("json_mode", False),
                      system=system, messages=messages)
        if c.get("replicate_id") is not None:          # only when set: keeps keys stable
            fields["replicate"] = int(c["replicate_id"])
        return request_key(**fields)

    @staticmethod
    def stop_key(key: str, attempt: int) -> str:
        return request_key(incomplete_stop_of=key, run_attempt=int(attempt))

    # ------------------------------------------------------------------ main entry
    def complete(self, system: str, messages: list[dict], dummy=None, attempt: int = 0) -> dict:
        """Return {text, status, cached, key, usage, latency_s, cost_usd, api_retries,
        incomplete_retries, incomplete_usage}. Only a completed reply is ever returned."""
        key = self.key(system, messages)
        base = {"key": key, "usage": {}, "latency_s": 0.0, "cost_usd": 0.0, "api_retries": 0,
                "incomplete_retries": 0, "incomplete_usage": {}}
        if self.dry_run:
            with self.lock:
                self.projection["calls"] += 1
                self.projection["prompt_chars"] += len(system) + sum(len(m["content"])
                                                                     for m in messages)
            return {**base, "text": dummy() if dummy else "", "status": "dry_run",
                    "cached": False}
        if self.backend == "dummy":
            return {**base, "text": dummy(), "status": "dummy", "cached": False}
        if self.halted.is_set():
            raise Halted("stage stopped")
        hit = self._cached(key, base, attempt)
        if hit is not None:
            return hit
        if self.offline:
            raise CacheMiss(f"no cached reply for request {key[:12]}")
        # Single-flight: identical concurrent requests make one paid call.
        with self.lock:
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:
            hit = self._cached(key, base, attempt)
            if hit is not None:
                return hit
            return self._fetch(key, system, messages, attempt)

    def _cached(self, key: str, base: dict, attempt: int) -> dict | None:
        hit = self.cache.get(key)
        if hit is not None and not str(hit.get("status", "")).startswith("incomplete"):
            self.cost.hit()
            return {**base, **hit, "cached": True, "key": key, "cost_usd": 0.0,
                    "latency_s": 0.0, "api_retries": 0}
        stop = self.cache.get(self.stop_key(key, attempt))
        if stop is not None:
            self.cost.hit()
            raise IncompleteLimit(stop["message"], cached=True)
        return None

    def _fetch(self, key: str, system: str, messages: list[dict], attempt: int) -> dict:
        if self.cfg.get("json_mode") and not any("json" in m["content"].lower()
                                                 for m in messages if m["role"] == "user"):
            self.halted.set()
            raise FatalAPIError("api_error", ValueError(
                "json_mode needs the word 'json' in the input messages"))
        prompt_chars = len(system) + sum(len(m["content"]) for m in messages)
        limit = self.cfg.get("max_incomplete_retries", 5)
        total_cost, api_retries, latency = 0.0, 0, 0.0
        incomplete, inc_usage = 0, {k: 0 for k in USAGE_KEYS}
        while True:
            if self.halted.is_set():
                raise Halted("stage stopped")
            reservation = self.cost.reserve(
                self.cost.worst_case(prompt_chars, self.cfg["max_output_tokens"]))
            usage = None
            try:
                t0 = time.monotonic()
                text, status, usage, retries = self._call_openai(system, messages)
                latency += time.monotonic() - t0
            finally:
                total_cost += self.cost.settle(reservation, usage)
            api_retries += retries
            if not status.startswith("incomplete"):
                break
            incomplete += 1
            for k in USAGE_KEYS:
                inc_usage[k] += usage.get(k, 0)
            if incomplete >= limit:
                msg = f"{incomplete} incomplete replies in a row ({status})"
                self.cache.put(self.stop_key(key, attempt),
                               {"status": "incomplete_limit", "message": msg,
                                "incomplete_usage": inc_usage, "paid_usd": total_cost,
                                "budget_group": self.budget_group})
                raise IncompleteLimit(msg)
            self.echo(f"[llm] {status}: retry {incomplete}")
        rec = {"text": text, "status": status, "usage": usage, "incomplete_retries": incomplete,
               "incomplete_usage": inc_usage, "paid_usd": total_cost,
               "budget_group": self.budget_group, "model": self.cfg["model"]}
        self.cache.put(key, rec)
        return {**rec, "cached": False, "key": key, "latency_s": round(latency, 3),
                "cost_usd": total_cost, "api_retries": api_retries}

    # ------------------------------------------------------------------ OpenAI
    def _api(self):
        with self.lock:
            if self._client is None:
                import os

                import openai
                from openai import OpenAI

                from llm_investors.env import ENV_FILE, load_env
                load_env()
                if not os.environ.get("OPENAI_API_KEY"):
                    raise openai.OpenAIError(f"OPENAI_API_KEY is not set: put it in {ENV_FILE} "
                                             "(one line: OPENAI_API_KEY=sk-...) or export it")
                self._client = OpenAI(timeout=self.cfg.get("timeout_s", 900), max_retries=0)
            return self._client

    def request_kwargs(self, system: str, messages: list[dict]) -> dict:
        c = self.cfg
        kw = dict(model=c["model"], instructions=system,
                  input=[{"role": m["role"], "content": m["content"]} for m in messages],
                  max_output_tokens=c["max_output_tokens"], store=False)
        if c.get("reasoning_effort"):
            kw["reasoning"] = {"effort": c["reasoning_effort"]}
        if c.get("service_tier"):
            kw["service_tier"] = c["service_tier"]
        if c.get("json_mode"):
            kw["text"] = {"format": {"type": "json_object"}}
        return kw

    def _call_openai(self, system: str, messages: list[dict]):
        import openai
        kwargs = self.request_kwargs(system, messages)
        retries, started = 0, self._clock()
        stop_after = float(self.cfg.get("retry_stop_s", 3600))
        while True:
            if self.halted.is_set():
                raise Halted("stage stopped")
            try:
                resp = self._api().responses.create(**kwargs)
                break
            except openai.OpenAIError as e:
                kind = classify_error(e)
                if kind != "retry":
                    self.halted.set()
                    raise FatalAPIError(kind, e) from e
                err = e
            elapsed = self._clock() - started
            if elapsed >= stop_after:
                self.halted.set()
                raise RetryStop(err, elapsed, retries + 1)
            with self.lock:
                self.counters["rate_limit_retries" if getattr(err, "status_code", None) == 429
                              else "other_retries"] += 1
            delay = min(300.0, 2.0 ** min(retries, 9)) * (0.5 + random.random() / 2)
            delay = min(delay, max(1.0, stop_after - elapsed))
            retries += 1
            self.echo(f"[llm] {type(err).__name__}: retry {retries} in {delay:.0f}s")
            self._sleep(delay)
        u = resp.usage
        usage = {
            "input_tokens": u.input_tokens if u else 0,
            "cached_input_tokens": getattr(getattr(u, "input_tokens_details", None),
                                           "cached_tokens", 0) or 0,
            "output_tokens": u.output_tokens if u else 0,
            "reasoning_tokens": getattr(getattr(u, "output_tokens_details", None),
                                        "reasoning_tokens", 0) or 0,
            "service_tier": getattr(resp, "service_tier", None),
            "response_id": resp.id,
        }
        status = resp.status
        if status == "incomplete" and resp.incomplete_details is not None:
            status = f"incomplete:{resp.incomplete_details.reason}"
        return resp.output_text or "", status, usage, retries


def _error_code(e) -> str | None:
    body = getattr(e, "body", None)
    if isinstance(body, dict):
        return body.get("code") or (body.get("error") or {}).get("code")
    return getattr(e, "code", None)
