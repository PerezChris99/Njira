from datetime import datetime, timedelta, timezone
from app.schemas.session import SessionState
from app.routes.ws import _cached_reply

def test_cached_turn_reply_is_reused_during_relay_reconnect():
    now = datetime.now(timezone.utc)
    state = SessionState(
        call_sid="CA-replay-test",
        caller_phone="+256700000001",
        processed_turns=[{
            "fingerprint":"same-turn", "response":"I found one load.", "processed_at":now.isoformat(),
        }],
    )
    assert _cached_reply(state, "same-turn", now) == "I found one load."

def test_expired_turn_fingerprint_is_not_reused():
    now = datetime.now(timezone.utc)
    old = now - timedelta(seconds=60)
    state = SessionState(
        call_sid="CA-replay-test",
        caller_phone="+256700000001",
        processed_turns=[{
            "fingerprint":"same-turn", "response":"Old reply", "processed_at":old.isoformat(),
        }],
    )
    assert _cached_reply(state, "same-turn", now) is None
    assert state.processed_turns == []
