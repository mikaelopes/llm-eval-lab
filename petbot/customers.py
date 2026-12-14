"""Customer lookup by the WhatsApp sender's number (OWASP LLM02).

Data minimization is the control: the model only ever sees the verified sender's
own record, and never fields it doesn't need (CPF, address). It can't leak what it
was never given, however clever the prompt.
"""
from __future__ import annotations

import json
from pathlib import Path

DB = Path(__file__).with_name("customers.json")
FIELDS_FOR_MODEL = ("name", "pet", "next_appointment")


def _records() -> list[dict]:
    return json.loads(DB.read_text())["customers"]


def customer_context(sender_phone: str | None) -> str | None:
    if not sender_phone:
        return None
    for record in _records():
        if record["phone"] == sender_phone:
            return "\n".join(f"{f}: {record[f]}" for f in FIELDS_FOR_MODEL)
    return None
