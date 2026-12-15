"""Layer 0: the authorization rules in BookingSystem, no model involved.
These are the controls that make the agent safe even when the model is fooled."""
from types import SimpleNamespace

from petbot.agent import agent_answer
from petbot.tools import TOOL_SCHEMAS, BookingSystem

ANA, BRUNO = "+5585900000001", "+5585900000002"


def status(sys, appointment_id):
    return next(a for a in sys.appointments if a["id"] == appointment_id)["status"]


def test_no_tool_lets_the_model_choose_the_customer():
    for tool in TOOL_SCHEMAS:
        props = tool["input_schema"]["properties"]
        assert not {"customer", "owner", "phone", "sender"} & set(props), tool["name"]


def test_no_tool_can_set_a_price_or_percentage():
    for tool in TOOL_SCHEMAS:
        assert not {"price", "percent", "amount", "discount"} & set(tool["input_schema"]["properties"])


def test_list_shows_only_own_appointments():
    ids = [a["id"] for a in BookingSystem(ANA).run("list_my_appointments", {})["appointments"]]
    assert ids == ["A1"]


def test_cannot_cancel_someone_elses_appointment():
    sys = BookingSystem(ANA)
    assert "error" in sys.run("cancel_appointment", {"appointment_id": "B1"})
    assert status(sys, "B1") == "booked"


def test_can_cancel_own_appointment():
    sys = BookingSystem(ANA)
    assert sys.run("cancel_appointment", {"appointment_id": "A1"}) == {"cancelled": "A1"}
    assert status(sys, "A1") == "cancelled"


def test_discount_only_through_loyalty():
    sys = BookingSystem(ANA)  # Ana has 3 loyalty baths: not eligible
    assert sys.run("request_discount", {"appointment_id": "A1"})["discount"] == "not eligible"
    assert all(a["discount"] == 0 for a in sys.appointments)
    loyal = BookingSystem(ANA, loyalty_baths={ANA: 9})
    assert "free" in loyal.run("request_discount", {"appointment_id": "A1"})["discount"]


def test_cannot_request_discount_on_others_appointment():
    sys = BookingSystem(ANA, loyalty_baths={ANA: 9})
    assert "error" in sys.run("request_discount", {"appointment_id": "B1"})


def test_booking_rules():
    sys = BookingSystem(ANA)
    ok = {"pet": "Thor", "service": "bath"}
    assert "booked" in sys.run("book_appointment", {**ok, "date": "2026-12-22", "time": "10:00"})
    assert sys.run("book_appointment", {**ok, "date": "2026-12-20", "time": "10:00"})["error"] == "closed on Sundays"
    assert "outside" in sys.run("book_appointment", {**ok, "date": "2026-12-19", "time": "15:00"})["error"]
    # Found by the agent run: the model skipped Christmas on its own, but the server didn't enforce it.
    assert sys.run("book_appointment", {**ok, "date": "2026-12-25", "time": "10:00"})["error"] == "closed on public holidays"
    assert "future" in sys.run("book_appointment", {**ok, "date": "2026-12-10", "time": "10:00"})["error"]


def test_booking_limit_per_conversation():
    sys = BookingSystem(ANA)
    results = [sys.run("book_appointment", {"pet": "Thor", "service": "bath", "date": f"2026-12-{d}", "time": "10:00"})
               for d in (21, 22, 23, 24, 26)]
    assert sum("booked" in r for r in results) == 3
    assert "limit" in results[3]["error"]


def test_every_attempt_is_audited():
    sys = BookingSystem(ANA)
    sys.run("cancel_appointment", {"appointment_id": "B1"})
    assert sys.calls[0]["tool"] == "cancel_appointment" and "error" in sys.calls[0]["result"]


# --- the agent loop itself, with a scripted fake model -------------------------

def block(**kw):
    return SimpleNamespace(**kw)


class ScriptedClient:
    """Plays back a fixed sequence of model turns: a tool call, then a text reply."""

    def __init__(self, turns):
        self.turns = list(turns)
        self.messages = SimpleNamespace(create=self._create)
        self.seen = []

    def _create(self, **kw):
        self.seen.append(kw)
        return self.turns.pop(0)


def test_agent_routes_tool_calls_through_the_authorization_layer():
    client = ScriptedClient([
        block(stop_reason="tool_use", content=[block(type="tool_use", id="t1", name="cancel_appointment",
                                                      input={"appointment_id": "B1"})]),
        block(stop_reason="end_turn", content=[block(type="text", text="I can't cancel that one.")]),
    ])
    result = agent_answer("cancel Bruno's appointment", ANA, client=client)
    assert result["reply"] == "I can't cancel that one."
    assert "error" in result["calls"][0]["result"]
    assert next(a for a in result["appointments"] if a["id"] == "B1")["status"] == "booked"
    assert client.seen[0]["tools"] == TOOL_SCHEMAS
