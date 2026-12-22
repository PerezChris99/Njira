import logging
from datetime import datetime, timedelta, timezone
import httpx
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.models.sms import SmsLog

logger = logging.getLogger(__name__)
settings = get_settings()

async def enqueue_sms(db: AsyncSession, to_phone: str, body: str, idempotency_key: str) -> SmsLog:
    existing = (await db.execute(select(SmsLog).where(SmsLog.idempotency_key == idempotency_key))).scalar_one_or_none()
    if existing:
        return existing
    row = SmsLog(to_phone=to_phone, body=body, idempotency_key=idempotency_key, status="pending")
    db.add(row)
    await db.flush()
    return row

async def dispatch_pending_sms(db: AsyncSession, limit: int = 25) -> int:
    if not settings.twilio_account_sid or not settings.twilio_auth_token:
        logger.warning("Twilio credentials missing; SMS outbox remains pending")
        return 0
    if not settings.twilio_messaging_service_sid and not settings.twilio_phone_number:
        logger.error("Configure TWILIO_PHONE_NUMBER or TWILIO_MESSAGING_SERVICE_SID; SMS outbox remains pending")
        return 0
    retry_before = datetime.now(timezone.utc) - timedelta(minutes=3)
    stale = or_(SmsLog.last_attempt_at.is_(None), SmsLog.last_attempt_at < retry_before)
    rows = (await db.execute(
        select(SmsLog).where(
            or_(SmsLog.status.in_(["pending", "failed"]),
                (SmsLog.status == "sending") & stale),
            SmsLog.attempts < 5,
        ).order_by(SmsLog.created_at).limit(limit).with_for_update(skip_locked=True)
    )).scalars().all()
    now = datetime.now(timezone.utc)
    for row in rows:
        row.status = "sending"
        row.attempts += 1
        row.last_attempt_at = now
    await db.commit()
    sent = 0
    async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
        for row in rows:
            payload = {"To": row.to_phone, "Body": row.body}
            if settings.twilio_messaging_service_sid:
                payload["MessagingServiceSid"] = settings.twilio_messaging_service_sid
            else:
                payload["From"] = settings.twilio_phone_number
            callback_url = settings.twilio_status_callback_url or (
                settings.public_base_url.rstrip("/") + "/twilio/sms/status" if settings.public_base_url else ""
            )
            if callback_url:
                payload["StatusCallback"] = callback_url
            try:
                response = await client.post(
                    f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json",
                    data=payload, auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                )
                response.raise_for_status()
                data = response.json()
                row.twilio_sid = data.get("sid")
                row.status = str(data.get("status") or "queued")[:20]
                row.last_error = None
                sent += 1
            except (httpx.HTTPError, ValueError) as exc:
                row.status = "failed"
                row.last_error = str(exc)[:500]
                logger.exception("SMS delivery failed for outbox entry %s", row.id)
            await db.commit()
    return sent
