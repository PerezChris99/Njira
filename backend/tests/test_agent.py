from app.services.agent_service import _deterministic_extract, _affirmative, _negative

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
