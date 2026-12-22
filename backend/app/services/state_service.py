import logging
from app.config import get_settings
from app.redis_client import get_redis
from app.schemas.session import SessionState

logger = logging.getLogger(__name__)
settings = get_settings()
_local_sessions: dict[str, SessionState] = {}

async def get_session(call_sid: str) -> SessionState | None:
    try:
        redis = await get_redis()
        raw = await redis.get(f"session:{call_sid}")
        if raw:
            return SessionState.model_validate_json(raw)
    except Exception:
        if not settings.is_development:
            raise
        logger.warning("Redis unavailable; using development-only in-memory session state")
    return _local_sessions.get(call_sid)

async def save_session(state: SessionState) -> None:
    state.touch()
    try:
        redis = await get_redis()
        await redis.setex(f"session:{state.call_sid}", settings.redis_session_ttl_seconds, state.model_dump_json())
    except Exception:
        if not settings.is_development:
            raise
        logger.warning("Redis unavailable; session is process-local and will not survive restart")
        _local_sessions[state.call_sid] = state

async def delete_session(call_sid: str) -> None:
    try:
        redis = await get_redis()
        await redis.delete(f"session:{call_sid}")
    except Exception:
        if not settings.is_development:
            raise
    _local_sessions.pop(call_sid, None)
