import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.config import get_settings
from app.db import SessionLocal
from app.middleware.twilio_signature import validate_websocket
from app.schemas.session import SessionState
from app.services.agent_service import process_utterance
from app.services.call_log_service import record_call_start, update_call
from app.services.sms_service import enqueue_sms, dispatch_pending_sms
from app.services.state_service import get_session, save_session
from app.redis_client import get_redis

logger = logging.getLogger(__name__)
router = APIRouter(tags=["twilio"])
settings = get_settings()
REPLAY_WINDOW_SECONDS = 15
MAX_CACHED_TURNS = 10

async def allow_socket(websocket: WebSocket) -> bool:
    key = f"ws-rate:{websocket.client.host if websocket.client else 'unknown'}"
    try:
        redis = await get_redis()
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, 60)
        return count <= settings.rate_limit_per_minute
    except Exception:
        return settings.is_development

def _cached_reply(state: SessionState, fingerprint: str, now: datetime) -> str | None:
    cutoff = now - timedelta(seconds=REPLAY_WINDOW_SECONDS)
    retained = []
    cached = None
    for item in state.processed_turns:
        try:
            processed_at = datetime.fromisoformat(item["processed_at"])
        except (KeyError, TypeError, ValueError):
            continue
        if processed_at.tzinfo is None or processed_at < cutoff:
            continue
        retained.append(item)
        if item.get("fingerprint") == fingerprint:
            cached = item.get("response")
    state.processed_turns = retained[-MAX_CACHED_TURNS:]
    return cached

@router.websocket("/ws")
async def conversation_relay(websocket: WebSocket):
    if not await allow_socket(websocket) or not validate_websocket(websocket):
        await websocket.close(code=1008, reason="Connection not authorized")
        return
    await websocket.accept()
    call_sid = None
    redis_ready = True
    try:
        while True:
            raw = await websocket.receive_text()
            if len(raw) > 12000:
                await websocket.send_text(json.dumps({"type":"text","token":"Please keep your request brief.","last":True}))
                continue
            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(message, dict):
                continue
            message_type = message.get("type")
            if message_type == "setup":
                call_sid = str(message.get("callSid", ""))
                if not call_sid or len(call_sid) > 64:
                    await websocket.close(code=1008, reason="Missing or invalid call SID")
                    return
                caller = str(message.get("from", ""))
                try:
                    state = await get_session(call_sid)
                    if state is None:
                        state = SessionState(call_sid=call_sid, caller_phone=caller or "unknown")
                    elif caller and state.caller_phone == "unknown":
                        state.caller_phone = caller
                    await save_session(state)
                except Exception:
                    redis_ready = False
                    await websocket.send_text(json.dumps({
                        "type":"text","token":"Njira is temporarily unavailable. Please try your call again shortly.","last":True
                    }))
                try:
                    async with SessionLocal() as db:
                        await record_call_start(db, call_sid, caller or "unknown")
                except Exception:
                    logger.exception("Could not persist call setup for call %s", call_sid)
                continue
            if message_type == "prompt" and message.get("last") is True:
                if not call_sid:
                    continue
                if not redis_ready:
                    await websocket.send_text(json.dumps({
                        "type":"text","token":"I still cannot reach the booking service. Please call again later.","last":True
                    }))
                    continue
                prompt = str(message.get("voicePrompt", "")).strip()
                if not prompt:
                    continue
                state = await get_session(call_sid)
                if not state:
                    state = SessionState(call_sid=call_sid, caller_phone=str(message.get("from", "unknown")))
                fingerprint = hashlib.sha256(prompt.casefold().encode("utf-8")).hexdigest()
                now = datetime.now(timezone.utc)
                cached = _cached_reply(state, fingerprint, now)
                if cached is not None:
                    await save_session(state)
                    await websocket.send_text(json.dumps({"type":"text","token":cached,"last":True}))
                    continue
                try:
                    async with SessionLocal() as db:
                        reply = await process_utterance(db, state, prompt)
                    state.processed_turns.append({
                        "fingerprint": fingerprint,
                        "response": reply,
                        "processed_at": now.isoformat(),
                    })
                    state.processed_turns = state.processed_turns[-MAX_CACHED_TURNS:]
                    await save_session(state)
                except Exception:
                    logger.exception("Call turn failed for call %s", call_sid)
                    reply = "I'm having trouble checking loads. I will send a text if I can. Please try again shortly."
                    try:
                        async with SessionLocal() as db:
                            await enqueue_sms(db, state.caller_phone, reply, f"call-failure:{call_sid}")
                            await db.commit()
                            await dispatch_pending_sms(db)
                            await update_call(db, call_sid, outcome="error")
                    except Exception:
                        logger.exception("Unable to queue recovery SMS for call %s", call_sid)
                await websocket.send_text(json.dumps({"type":"text","token":reply,"last":True}))
    except WebSocketDisconnect:
        logger.info("ConversationRelay disconnected for call %s", call_sid or "unknown")
    except Exception:
        logger.exception("ConversationRelay socket error for call %s", call_sid or "unknown")
        try:
            await websocket.close(code=1011)
        except RuntimeError:
            pass
