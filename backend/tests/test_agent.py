import pytest

from app.schemas.session import SessionState
from app.services import agent_service
from app.services.agent_service import (
    _affirmative,
    _contextualize_slots,
    _deterministic_extract,
    _negative,
)


def test_natural_utterance_extracts_all_required_slots():
    slots = _deterministic_extract("I'm empty in Gulu, heading to Kampala tomorrow, twenty tonnes.")
    assert slots["origin"] == "gulu"
    assert slots["destination"] == "kampala"
    assert slots["capacity_tonnes"] == 20
    assert slots["pickup_date"]


def test_confirmation_intents_are_explicit():
    assert _affirmative("Yes, book it")
    assert _negative("No thanks, try another")
    assert not _affirmative("Maybe later")


def test_negated_confirmation_does_not_reserve():
    assert not _affirmative("Don't book it")
    assert not _affirmative("No, do not reserve this load")


@pytest.mark.asyncio
async def test_gemini_client_initialization_failure_uses_deterministic_fallback(monkeypatch):
    monkeypatch.setattr(agent_service.settings, "gemini_api_key", "test-key")

    def fail_client_creation(*args, **kwargs):
        raise RuntimeError("invalid local SDK configuration")

    monkeypatch.setattr(agent_service.genai, "Client", fail_client_creation)
    slots = await agent_service.extract_slots(
        "I'm empty in Gulu, heading to Kampala tomorrow, twenty tonnes."
    )

    assert slots["origin"] == "gulu"
    assert slots["destination"] == "kampala"
    assert slots["capacity_tonnes"] == 20
    assert slots["pickup_date"]


def test_plain_town_reply_fills_the_currently_missing_destination():
    state = SessionState(call_sid="CA1", caller_phone="+256700000001", origin="gulu")
    assert _contextualize_slots(state, "Kampala", {}) == {"destination": "kampala"}


def test_plain_town_reply_fills_origin_when_that_is_the_requested_slot():
    state = SessionState(call_sid="CA2", caller_phone="+256700000001")
    assert _contextualize_slots(state, "Gulu", {}) == {"origin": "gulu"}


def test_contextual_town_reply_does_not_overwrite_existing_origin():
    state = SessionState(call_sid="CA3", caller_phone="+256700000001", origin="gulu")
    assert _contextualize_slots(state, "I am in Kampala", {"origin": "kampala"}) == {"destination": "kampala"}


def test_plain_numeric_capacity_reply_is_understood():
    state = SessionState(call_sid="CA4", caller_phone="+256700000001")
    assert _contextualize_slots(state, "15", {})["capacity_tonnes"] == 15


def test_plain_word_capacity_reply_is_understood():
    state = SessionState(call_sid="CA5", caller_phone="+256700000001")
    assert _contextualize_slots(state, "twenty five", {})["capacity_tonnes"] == 25



@pytest.mark.asyncio
async def test_opted_out_reservation_returns_clear_conversation_response(db_session, monkeypatch):
    from app.services import agent_service
    from app.services.reservation_service import ReservationSmsConsentError

    async def reject_reservation(*args, **kwargs):
        raise ReservationSmsConsentError("participant opted out")

    monkeypatch.setattr(agent_service, "reserve_load", reject_reservation)
    state = SessionState(
        call_sid="CA-optout-agent",
        caller_phone="+256700000001",
        origin="gulu",
        destination="kampala",
        capacity_tonnes=10,
        selected_load_id="load-123",
    )

    reply = await agent_service.process_utterance(db_session, state, "Yes, book it")

    assert "opted out of SMS" in reply
    assert "START" in reply
