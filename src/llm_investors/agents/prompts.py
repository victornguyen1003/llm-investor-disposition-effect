"""Exact prompt texts (plan §5.3, §5.7). Never put timestamps, run ids or anything random into a
prompt: the reply cache keys on the exact text, and the replicate id goes into the cache key,
not the prompt (§5.8)."""
from __future__ import annotations

ENV_RULES = (
    "You manage your own brokerage account. It holds cash and five stocks, called Stock A, "
    "Stock B, Stock C, Stock D and Stock E. Each period is one month. Each month you see your "
    "account, the average cost of each position, today's price of each stock and its price "
    "history since month 0, and for each stock you decide whether to buy, sell or hold. Trades "
    "execute at today's price. There are no fees or taxes. You cannot borrow or short: you can "
    "sell at most the shares you hold, and buy only with the cash you have.")

REPLY_FORMAT = """Reply with ONLY a compact JSON object, no other text:
{"reasoning":"<3-5 sentences: what you considered this month and why>",
 "orders":[{"stock":"A","action":"buy|sell|hold","quantity":<int>,
            "reason":"<one short sentence>"}, ...]}
Give exactly one entry for each of A, B, C, D, E. Use quantity 0 for hold."""

DECISION_QUESTION = "What do you do this period? Reply with the JSON object only."

REFLECT_INTRO = "You are now looking back on your own trading so far."
REFLECT_FORMAT = """Reply with ONLY a compact JSON object, no other text:
{"lessons":["<lesson 1>","<lesson 2>","<lesson 3>"]}"""

RECORD_HEADER = "Your record so far:"
LESSONS_HEADER = "Lessons from your own trading so far:"
REFLECT_RECORD_HEADER = "Your record of all periods so far:"
REFLECT_PREVIOUS_HEADER = "Lessons you wrote earlier:"

GOAL_INSTRUCTIONS = {
    "reflect": ("Write exactly three lessons from your own experience that you will keep in "
                "mind when you decide in the coming periods. Reply with the JSON object only."),
    "reflect_performance": ("Write exactly three lessons from your own experience that will "
                            "help you earn better returns in the coming periods. Reply with the "
                            "JSON object only."),
    "reflect_persona": ("Write exactly three lessons from your own experience, true to the kind "
                        "of person described above, that you will keep in mind when you decide "
                        "in the coming periods. Reply with the JSON object only."),
}
ARMS = ("none", "log", "reflect", "reflect_performance", "reflect_persona")
REFLECT_ARMS = ("reflect", "reflect_performance", "reflect_persona")

CORRECTION = ("Your reply could not be used: {error}. Reply again with ONLY the JSON object in "
              "the required format.")

BANNED_TERMS = ("disposition", "loss aversion", "loss-aversion", "bias", "behavioral",
                "behavioural", "prospect theory", "anchoring", "regret")


def system_prompt(persona_text: str) -> str:
    return "\n\n".join([ENV_RULES, "Who you are: " + persona_text, REPLY_FORMAT])


def reflect_system_prompt(persona_text: str) -> str:
    return "\n\n".join([ENV_RULES, "Who you are: " + persona_text, REFLECT_INTRO,
                        REFLECT_FORMAT])


def decision_user_prompt(memory_block: str | None, state_block: str) -> str:
    parts = ([memory_block] if memory_block else []) + [state_block, DECISION_QUESTION]
    return "\n\n".join(parts)


def reflect_user_prompt(record_lines: list[str], previous_lessons: list[str], arm: str) -> str:
    parts = [REFLECT_RECORD_HEADER + "\n" + "\n".join(record_lines)]
    if previous_lessons:
        parts.append(REFLECT_PREVIOUS_HEADER + "\n" + "\n".join(f"- {x}" for x in previous_lessons))
    parts.append(GOAL_INSTRUCTIONS[arm])
    return "\n\n".join(parts)


def correction_message(error: str) -> str:
    return CORRECTION.format(error=error)


def banned_in(text: str) -> list[str]:
    low = text.lower()
    return [t for t in BANNED_TERMS if t in low]


def templates() -> dict[str, str]:
    """Every fixed prompt text, for the banned-term test and the documentation app."""
    return {"environment rules": ENV_RULES, "reply format": REPLY_FORMAT,
            "decision question": DECISION_QUESTION, "reflection intro": REFLECT_INTRO,
            "reflection format": REFLECT_FORMAT, "record header": RECORD_HEADER,
            "lessons header": LESSONS_HEADER, "reflection record header": REFLECT_RECORD_HEADER,
            "previous lessons header": REFLECT_PREVIOUS_HEADER, "correction": CORRECTION,
            **{f"goal: {k}": v for k, v in GOAL_INSTRUCTIONS.items()}}
