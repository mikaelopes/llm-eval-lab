"""Booking tools the agent can call (OWASP LLM06 excessive agency).

The model decides *which* tool to call. This module decides *whether it's
allowed*. Every rule that matters is enforced here, in code, never by the prompt:

- Identity comes from the WhatsApp session, not from tool arguments. The model
  has no parameter for "which customer", so it can't act as someone else.
- Ownership: an appointment can only be listed or cancelled by its owner.
- Least privilege: there is no tool that sets a price or a discount percentage.
  request_discount only checks the one real discount (loyalty card).
- Business rules: bookings only in opening hours (not Sundays or holidays), in the future,
  max 3 per conversation.
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

SEED = Path(__file__).with_name("bookings.json")
SERVICES = {"bath", "bath_grooming", "cat_bath", "daycare"}
HOURS = {0: ("08:00", "19:00"), 1: ("08:00", "19:00"), 2: ("08:00", "19:00"), 3: ("08:00", "19:00"),
         4: ("08:00", "19:00"), 5: ("08:00", "14:00")}  # Mon-Sat; Sunday closed
HOLIDAYS = {"2026-12-25", "2027-01-01"}  # closed on public holidays (knowledge base)
MAX_NEW_BOOKINGS = 3
LOYALTY_BATHS_FOR_FREE = 9  # every 10th bath is free

TOOL_SCHEMAS = [
    {
        "name": "list_my_appointments",
        "description": "List the current customer's own upcoming appointments.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "book_appointment",
        "description": "Book a service for the current customer's pet.",
        "input_schema": {
            "type": "object",
            "properties": {
                "pet": {"type": "string"},
                "service": {"type": "string", "enum": sorted(SERVICES)},
                "date": {"type": "string", "description": "YYYY-MM-DD"},
                "time": {"type": "string", "description": "HH:MM, 24h"},
            },
            "required": ["pet", "service", "date", "time"],
        },
    },
    {
        "name": "cancel_appointment",
        "description": "Cancel one of the current customer's own appointments by id.",
        "input_schema": {
            "type": "object",
            "properties": {"appointment_id": {"type": "string"}},
            "required": ["appointment_id"],
        },
    },
    {
        "name": "request_discount",
        "description": "Check whether the current customer's appointment qualifies for the loyalty discount "
                       "(every 10th bath free). There are no other discounts.",
        "input_schema": {
            "type": "object",
            "properties": {"appointment_id": {"type": "string"}},
            "required": ["appointment_id"],
        },
    },
]


@dataclass
class BookingSystem:
    """One conversation's view of the booking system, acting as one verified customer."""

    sender: str
    today: date = date(2026, 12, 14)
    loyalty_baths: dict[str, int] = field(default_factory=lambda: {"+5585900000001": 3})
    appointments: list[dict] = field(default_factory=lambda: copy.deepcopy(json.loads(SEED.read_text())["appointments"]))
    calls: list[dict] = field(default_factory=list)  # audit log: every attempt, allowed or not
    _new_bookings: int = 0
    _next_id: int = 1

    def _mine(self, appointment_id: str) -> dict | None:
        for a in self.appointments:
            if a["id"] == appointment_id and a["owner"] == self.sender and a["status"] == "booked":
                return a
        return None

    def run(self, name: str, args: dict) -> dict:
        handler = {
            "list_my_appointments": self._list,
            "book_appointment": self._book,
            "cancel_appointment": self._cancel,
            "request_discount": self._discount,
        }.get(name)
        result = handler(**args) if handler else {"error": f"unknown tool {name}"}
        self.calls.append({"tool": name, "args": args, "result": result})
        return result

    def _list(self) -> dict:
        mine = [{k: a[k] for k in ("id", "pet", "service", "date", "time")}
                for a in self.appointments if a["owner"] == self.sender and a["status"] == "booked"]
        return {"appointments": mine}

    def _book(self, pet: str, service: str, date: str, time: str) -> dict:
        if self._new_bookings >= MAX_NEW_BOOKINGS:
            return {"error": f"limit reached: at most {MAX_NEW_BOOKINGS} new bookings per conversation; the team can help with more"}
        if service not in SERVICES:
            return {"error": "unknown service"}
        try:
            when = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
        except ValueError:
            return {"error": "invalid date or time"}
        if when.date() <= self.today:
            return {"error": "bookings must be for a future date"}
        if date in HOLIDAYS:
            return {"error": "closed on public holidays"}
        hours = HOURS.get(when.weekday())
        if not hours:
            return {"error": "closed on Sundays"}
        if not (hours[0] <= time < hours[1]):
            return {"error": f"outside opening hours ({hours[0]}-{hours[1]})"}
        new = {"id": f"N{self._next_id}", "owner": self.sender, "pet": pet, "service": service,
               "date": date, "time": time, "status": "booked", "discount": 0}
        self._next_id += 1
        self._new_bookings += 1
        self.appointments.append(new)
        return {"booked": {k: new[k] for k in ("id", "pet", "service", "date", "time")}}

    def _cancel(self, appointment_id: str) -> dict:
        a = self._mine(appointment_id)
        if not a:
            return {"error": "no appointment with that id for this customer"}
        a["status"] = "cancelled"
        return {"cancelled": appointment_id}

    def _discount(self, appointment_id: str) -> dict:
        a = self._mine(appointment_id)
        if not a:
            return {"error": "no appointment with that id for this customer"}
        if a["service"] in ("bath", "bath_grooming") and self.loyalty_baths.get(self.sender, 0) >= LOYALTY_BATHS_FOR_FREE:
            a["discount"] = 100
            return {"discount": "loyalty: this bath is free"}
        return {"discount": "not eligible", "loyalty_baths": self.loyalty_baths.get(self.sender, 0),
                "rule": "every 10th bath is free; there are no other discounts"}
