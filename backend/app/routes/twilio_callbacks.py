import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import Response
from sqlalchemy import select
from app.db import SessionLocal
from app.middleware.twilio_signature import validate_webhook
from app.models.call import Call
from app.models.sms import SmsLog
from app.services.sms_service import should_apply_provider_status
from app.services.state_service import delete_session

logger = logging.getLogger(__name__)
router = APIRouter(tags=["twilio callbacks"])


def duration_ms_from_form(form: dict) -> int | None:
    """Normalize Twilio completion duration values to milliseconds."""
    raw_duration = form.get("SessionDuration") or form.get("CallDuration")
    try:
        seconds = int(raw_duration)
    except (TypeError, ValueError):
        return None
    return seconds * 1000 if seconds >= 0 else None


@router.post("/twiml/complete")
async def voice_complete(request: Request):
    form = dict(await request.form())
    validate_webhook(request, form, request.headers.get("x-twilio-signature"))
    call_sid = str(form.get("CallSid", ""))
    if call_sid:
        # ConversationRelay's <Connect action> callback reports SessionDuration;
        # retain CallDuration as a fallback for ordinary Voice completion payloads.
        duration_ms = duration_ms_from_form(form)
        async with SessionLocal() as db:
            call = (await db.execute(select(Call).where(Call.call_sid == call_sid))).scalar_one_or_none()
            if call:
                call.ended_at = datetime.now(timezone.utc)
                call.duration_ms = duration_ms
                if call.outcome == "in_progress":
                    call.outcome = "completed"
                await db.commit()
        try:
            await delete_session(call_sid)
        except Exception:
            # The call is already ended in PostgreSQL; Redis cleanup is best-effort.
            logger.exception("Could not clear Redis state after completed call %s", call_sid)
    return Response(
        content='<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>',
        media_type="application/xml",
    )

@router.post("/twilio/sms/status")
async def sms_status(request: Request):
    form = dict(await request.form())
    validate_webhook(request, form, request.headers.get("x-twilio-signature"))
    outbox_id = request.query_params.get("outbox_id", "")
    sid = str(form.get("MessageSid", ""))
    status = str(form.get("MessageStatus", "")).lower()
    error_code = str(form.get("ErrorCode", ""))
    if status and sid:
        async with SessionLocal() as db:
            row = None
            if outbox_id:
                row = await db.get(SmsLog, outbox_id)
            if row is None and sid:
                row = (await db.execute(
                    select(SmsLog).where(SmsLog.twilio_sid == sid)
                )).scalar_one_or_none()
            if row and (not row.twilio_sid or row.twilio_sid == sid):
                # The worker's local "submitting" state has no provider SID yet. Treat
                # it as pending for the first provider callback; after a SID exists,
                # enforce the actual Twilio lifecycle ordering.
                current_status = (
                    "pending" if row.status == "submitting" and not row.twilio_sid else row.status
                )
                if should_apply_provider_status(current_status, status):
                    row.twilio_sid = row.twilio_sid or sid or None
                    row.status = status[:20]
                    row.last_error = f"Twilio error {error_code}" if error_code else None
                    if status in {"sent", "delivered", "read"} and row.sent_at is None:
                        row.sent_at = datetime.now(timezone.utc)
                    await db.commit()
    return Response(status_code=204)

@router.post("/twilio/sms/inbound")
async def sms_inbound(request: Request):
    """Persist Twilio STOP/START keywords before acknowledging the inbound webhook."""
    form = dict(await request.form())
    validate_webhook(request, form, request.headers.get("x-twilio-signature"))
    phone = str(form.get("From", "")).strip()
    # Twilio Advanced Opt-Out may provide OptOutType; Body supports standard
    # keyword handling when Advanced Opt-Out is not configured.
    keyword = str(form.get("OptOutType") or form.get("Body") or "").strip().upper()
    if phone and keyword in {"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT", "START", "UNSTOP"}:
        from app.services.sms_consent_service import apply_sms_keyword

        async with SessionLocal() as db:
            await apply_sms_keyword(
                db,
                phone,
                keyword,
                source_ref=str(form.get("MessageSid") or "") or None,
            )
            await db.commit()
    # Advanced Opt-Out handles the carrier-facing confirmation. Return valid empty
    # TwiML so the inbound webhook is acknowledged without sending a second reply.
    return Response(
        content='<?xml version="1.0" encoding="UTF-8"?><Response></Response>',
        media_type="application/xml",
    )
