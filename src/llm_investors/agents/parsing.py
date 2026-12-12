"""Parse and validate replies (plan §5.3). Raises InvalidReply with a message the model can act
on. A missing stock is invalid: a silent hold would bias the disposition measures."""
from __future__ import annotations

import json
import math
import re

LABELS = ["A", "B", "C", "D", "E"]
MAX_REASONING_CHARS = 1000


class InvalidReply(ValueError):
    pass


def extract_json(text: str) -> dict:
    t = (text or "").strip()
    if not t:
        raise InvalidReply("empty reply")
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        obj = json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", t, re.S)
        if not m:
            raise InvalidReply("no JSON object found") from None
        try:
            obj = json.loads(m.group(0))
        except json.JSONDecodeError as e:
            raise InvalidReply(f"invalid JSON ({e.msg})") from None
    if not isinstance(obj, dict):
        raise InvalidReply("the top-level JSON value must be an object")
    return obj


def _label(raw) -> str:
    s = str(raw if raw is not None else "").strip().upper()
    return s.removeprefix("STOCK").strip()


def _quantity(v) -> int:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) \
            or v < 0 or v != int(v):
        raise InvalidReply(f"quantity must be a non-negative integer, got {v!r}")
    return int(v)


def parse_orders(obj: dict, labels: list[str] = LABELS) -> list[dict]:
    orders = obj.get("orders")
    if not isinstance(orders, list):
        raise InvalidReply('"orders" must be a list')
    out, seen = {}, set()
    for o in orders:
        if not isinstance(o, dict):
            raise InvalidReply("each order must be a JSON object")
        s = _label(o.get("stock"))
        if s not in labels:
            raise InvalidReply(f"unknown stock {o.get('stock')!r}")
        if s in seen:
            raise InvalidReply(f"Stock {s} appears twice")
        seen.add(s)
        a = str(o.get("action", "")).strip().lower()
        if a not in ("buy", "sell", "hold"):
            raise InvalidReply(f"action must be buy, sell or hold, got {o.get('action')!r}")
        q = _quantity(o.get("quantity", 0))
        if a == "hold":
            q = 0
        elif q == 0:
            a = "hold"                     # a buy or sell of 0 is a hold (plan §5.3)
        out[s] = {"stock": s, "action": a, "quantity": q,
                  "reason": str(o.get("reason", ""))[:300]}
    missing = [s for s in labels if s not in seen]
    if missing:
        raise InvalidReply("missing an entry for " + ", ".join(f"Stock {s}" for s in missing)
                           + f"; give exactly one entry for each of {', '.join(labels)}")
    return [out[s] for s in labels]


def parse_decision(text: str, labels: list[str] = LABELS) -> dict:
    obj = extract_json(text)
    r = obj.get("reasoning")
    if not isinstance(r, str) or not r.strip():
        raise InvalidReply('"reasoning" must be a non-empty string (3-5 sentences)')
    r = r.strip()
    if len(r) > MAX_REASONING_CHARS:
        raise InvalidReply(f'"reasoning" is {len(r)} characters; keep it to 3-5 sentences '
                           f"(at most {MAX_REASONING_CHARS} characters)")
    return {"reasoning": r, "orders": parse_orders(obj, labels)}


def parse_lessons(text: str) -> list[str]:
    obj = extract_json(text)
    les = obj.get("lessons")
    if not (isinstance(les, list) and len(les) == 3
            and all(isinstance(x, str) and x.strip() for x in les)):
        raise InvalidReply('"lessons" must be a list of exactly 3 non-empty strings')
    return [x.strip()[:500] for x in les]


def hold_all(labels: list[str] = LABELS, reason: str = "FALLBACK") -> list[dict]:
    return [{"stock": s, "action": "hold", "quantity": 0, "reason": reason} for s in labels]
