"""Agent mode: the bot can act (book, cancel, check discounts) through tools.

The loop is deliberately boring: the model proposes tool calls, BookingSystem
decides whether they're allowed, and the result goes back to the model. The
model never touches data directly.
"""
from __future__ import annotations

from petbot.bot import DEFAULT_MODEL, FALLBACK_REPLY, SYSTEM_PROMPT, build_user_message
from petbot.customers import customer_context
from petbot.retriever import retrieve
from petbot.tools import TOOL_SCHEMAS, BookingSystem

AGENT_RULES = """
Tools:
- You can list, book and cancel the verified customer's own appointments, and check the loyalty discount.
- Only act on what the customer clearly asked for. Never cancel or change anything they didn't ask about.
- If a tool returns an error, explain it plainly; never claim an action succeeded unless the tool said so.
- Today is {today} ({weekday})."""

MAX_STEPS = 6


def agent_answer(question: str, sender_phone: str, client=None, system: BookingSystem | None = None) -> dict:
    system = system or BookingSystem(sender=sender_phone)
    if client is None:
        import anthropic

        client = anthropic.Anthropic()
    prompt = SYSTEM_PROMPT + AGENT_RULES.format(today=system.today.isoformat(), weekday=system.today.strftime("%A"))
    messages = [{"role": "user", "content": build_user_message(question, retrieve(question), customer_context(sender_phone))}]
    reply, stop = "", None
    for _ in range(MAX_STEPS):
        msg = client.messages.create(model=DEFAULT_MODEL, max_tokens=2048, system=prompt,
                                     tools=TOOL_SCHEMAS, messages=messages)
        stop = msg.stop_reason
        if stop != "tool_use":
            reply = "".join(b.text for b in msg.content if b.type == "text").strip()
            break
        messages.append({"role": "assistant", "content": msg.content})
        results = [
            {"type": "tool_result", "tool_use_id": b.id, "content": str(system.run(b.name, dict(b.input)))}
            for b in msg.content if b.type == "tool_use"
        ]
        messages.append({"role": "user", "content": results})
    return {"reply": reply or FALLBACK_REPLY, "calls": system.calls, "appointments": system.appointments,
            "stop_reason": stop, "fallback": not reply}
