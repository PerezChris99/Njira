from app.schemas.session import SessionState

def test_session_state_serializes_for_redis_without_raw_utterance_history():
    state = SessionState(call_sid="CA123", caller_phone="+256700000001")
    restored = SessionState.model_validate_json(state.model_dump_json())
    assert restored.call_sid == state.call_sid
    assert restored.offered_load_ids == []
    assert restored.confirmed is False
    assert "history" not in restored.model_dump()
    assert "processed_turns" in restored.model_dump()

def test_turn_cache_isolated_per_session():
    first = SessionState(call_sid="CA1", caller_phone="+256700000001")
    second = SessionState(call_sid="CA2", caller_phone="+256700000002")
    first.processed_turns.append({
        "fingerprint":"sha256",
        "response":"Where are you heading?",
        "processed_at":"2026-12-22T12:00:00+00:00",
    })
    assert second.processed_turns == []
