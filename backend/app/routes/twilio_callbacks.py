from datetime import datetime, timezone
from fastapi import APIRouter, Request
from fastapi.responses import Response
from sqlalchemy import select
from app.db import SessionLocal
from app.middleware.twilio_signature import validate_webhook
from app.models.call import Call
from app.models.sms import SmsLog
from app.services.state_service import delete_session

router = APIRouter(tags=["twilio callbacks"])

@router.post("/twiml/complete")
async def voice_complete(request: Request):
    form = dict(await request.form())
    validate_webhook(request, form, request.headers.get("x-twilio-signature"))
    call_sid = str(form.get("CallSid", ""))
    if call_sid:
        duration = form.get("CallDuration")
        try:
            duration_ms = int(duration) * 1000 if duration is not None else None
        except (TypeError, ValueError):
            duration_ms = None
        async with SessionLocal() as db:
            call = (await db.execute(select(Call).where(Call.call_sid == call_sid))).scalar_one_or_none()
            if call:
                call.ended_at = datetime.now(timezone.utc)
                call.duration_ms = duration_ms
                if call.outcome == "in_progress":
                    call.outcome = "completed"
                await db.commit()
        await delete_session(call_sid)
    return Response(content='<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>',
                    media_type="application/xml")

@router.post("/twilio/sms/status")
async def sms_status(request: Request):
    form = dict(await request.form())
    validate_webhook(request, form, request.headers.get("x-twilio-signature"))
    sid = str(form.get("MessageSid", ""))
    status = str(form.get("MessageStatus", "")).lower()
    error_code = str(form.get("ErrorCode", ""))
    if sid and status:
        async with SessionLocal() as db:
            row = (await db.execute(select(SmsLog).where(SmsLog.twilio_sid == sid))).scalar_one_or_none()
            if row:
                row.status = status[:20]
                row.last_error = (f"Twilio error {error_code}" if error_code else None)
                await db.commit()
    return Response(status_code=204)
