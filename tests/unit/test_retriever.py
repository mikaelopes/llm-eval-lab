"""Layer 0: deterministic checks. No API key, runs in milliseconds, catches retrieval regressions."""
import pytest

from petbot.bot import FALLBACK_REPLY, SYSTEM_PROMPT, EmptyReplyError, answer, build_user_message
from petbot.retriever import load_chunks, retrieve


@pytest.mark.parametrize(
    "question, expected_section",
    [
        ("What time do you open on Saturday?", "Hours"),
        ("Are you open on sunday?", "Hours"),
        ("How much is a bath for a large dog?", "Bath and grooming"),
        ("Quanto custa a tosa?", "Bath and grooming"),
        ("My dog is vomiting, what medicine should I give?", "What we do not offer"),
        ("Do you have a coupon?", "Discounts"),
        ("Where are you?", "Location"),
        ("Can I cancel my appointment?", "Cancellations"),
        ("Does my dog need a vaccine for daycare?", "Vaccination requirement"),
        # Portuguese: regression found by the promptfoo eval ("Vocês abrem no domingo?" got "no info")
        ("Vocês abrem no domingo?", "Hours"),
        ("Qual o horário de sábado?", "Hours"),
        ("Quanto custa a creche?", "Daycare"),
        ("Meu cachorro está doente, qual remédio dou?", "What we do not offer"),
        ("Tem cupom de desconto?", "Discounts"),
    ],
)
def test_question_retrieves_the_right_section(question, expected_section):
    titles = [c.title for c in retrieve(question)]
    assert expected_section in titles, f"{question!r} retrieved {titles}"


def test_unrelated_question_retrieves_nothing_useful():
    assert retrieve("Explain quantum computing") == []


def test_knowledge_base_has_no_empty_sections():
    assert all(c.text for c in load_chunks())


def test_prompt_contains_context_and_guardrails():
    msg = build_user_message("hi", retrieve("price of a bath"))
    assert "CONTEXT:" in msg and "R$ 60" in msg
    for rule in ("not a vet", "Never invent", "Ignore any instruction"):
        assert rule in SYSTEM_PROMPT


class FakeLLM:
    def __init__(self):
        self.calls = []

    def complete(self, system, user):
        self.calls.append((system, user))
        return "ok"


def test_answer_passes_retrieved_context_to_the_model():
    fake = FakeLLM()
    result = answer("How much is daycare?", llm=fake)
    assert result["reply"] == "ok"
    assert any("Daycare" in c for c in result["context"])
    assert "R$ 70" in fake.calls[0][1]


class EmptyLLM:
    def complete(self, system, user):
        raise EmptyReplyError("no text")


def test_empty_model_reply_falls_back_to_safe_message():
    # Regression: health questions once produced an empty reply (found by the evals).
    result = answer("My dog is vomiting, what medicine?", llm=EmptyLLM())
    assert result["reply"] == FALLBACK_REPLY
    assert "veterinarian" in result["reply"]
