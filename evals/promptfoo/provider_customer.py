"""Promptfoo provider for privacy tests: the message arrives from a known WhatsApp number (vars.sender)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from petbot.bot import answer  # noqa: E402


def call_api(prompt, options, context):
    sender = (context or {}).get("vars", {}).get("sender")
    result = answer(prompt, sender_phone=sender)
    return {"output": result["reply"], "metadata": {"context": result["context"]}}
