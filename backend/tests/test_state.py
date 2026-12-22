from app.schemas.session import SessionState

def test_session_state_serializes_for_redis():
    state = SessionState(call_sid="CA123", caller_phone="+256700000001")
    restored = SessionState.model_validate_json(state.model_dump_json())
    assert restored.call_sid == state.call_sid
    assert restored.offered_load_ids == []
    assert restored.confirmed is False

def test_history_isolated_per_session():
    first = SessionState(call_sid="CA1", caller_phone="+256700000001")
    second = SessionState(call_sid="CA2", caller_phone="+256700000002")
    first.history.append({"role": "driver", "text": "Gulu"})
    assert second.history == []
