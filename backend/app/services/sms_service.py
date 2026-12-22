import logging
from datetime import datetime, timedelta, timezone
import httpx
from sqlalchemy import and_, case, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.models.sms import SmsLog

logger = logging.getLogger(__name__)
settings = get_settings()
MAX_ATTEMPTS = 5
SENDING_STALE_AFTER = timedelta(minutes=5)

def retry_delay_seconds(attempts: int) -> int:
    """Bounded exponential delay after an explicit provider rejection."""
    return min(300, 15 * (2 ** max(0, attempts - 1)))

async def enqueue_sms(db: AsyncSession, to_phone: str, body: str, idempotency_key: str) -> SmsLog:
    existing = (await db.execute(
        select(SmsLog).where(SmsLog.idempotency_key == idempotency_key)
    )).scalar_one_or_none()
    if existing:
        return existing
    row = SmsLog(
        to_phone=to_phone,
        body=body,
        idempotency_key=idempotency_key,
        status="pending",
    )
    db.add(row)
    await db.flush()
    return row

async def dispatch_pending_sms(db: AsyncSession, limit: int = 25) -> int:
    """
    Claim and deliver outbox rows. Only provider responses that explicitly reject
    a request are retried automatically. Network read/response ambiguity is parked
    as 'uncertain' to avoid sending a duplicate if Twilio accepted the first request.
    """
    if not settings.twilio_account_sid or not settings.twilio_auth_token:
        logger.warning("Twilio credentials missing; SMS outbox remains pending")
        return 0
    if not settings.twilio_messaging_service_sid and not settings.twilio_phone_number:
        logger.error("Configure TWILIO_PHONE_NUMBER or TWILIO_MESSAGING_SERVICE_SID")
        return 0

    now = datetime.now(timezone.utc)
    stale_before = now - SENDING_STALE_AFTER
    stale_rows = (await db.execute(
        select(SmsLog).where(
            SmsLog.status == "sending",
            SmsLog.last_attempt_at < stale_before,
        ).limit(limit).with_for_update(skip_locked=True)
    )).scalars().all()
    for row in stale_rows:
        row.status = "uncertain"
        row.last_error = "Worker lease expired while awaiting provider response; reconcile with Twilio before retry."
    if stale_rows:
        await db.commit()

    retry_conditions = [SmsLog.status == "pending"]
    for attempt in range(1, MAX_ATTEMPTS):
        due_before = now - timedelta(seconds=retry_delay_seconds(attempt))
        retry_conditions.append(and_(
            SmsLog.status == "failed",
            SmsLog.attempts == attempt,
            SmsLog.last_attempt_at <= due_before,
        ))
    rows = (await db.execute(
        select(SmsLog).where(
            or_(*retry_conditions),
            SmsLog.attempts < MAX_ATTEMPTS,
        ).order_by(SmsLog.created_at).limit(limit).with_for_update(skip_locked=True)
    )).scalars().all()
    if not rows:
        return 0

    for row in rows:
        row.status = "sending"
        row.attempts += 1
        row.last_attempt_at = now
    await db.commit()

    accepted = 0
    async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
        for row in rows:
            payload = {"To": row.to_phone, "Body": row.body}
            if settings.twilio_messaging_service_sid:
                payload["MessagingServiceSid"] = settings.twilio_messaging_service_sid
            else:
                payload["From"] = settings.twilio_phone_number

            callback_url = (
                settings.twilio_status_callback_url
                or (settings.public_base_url.rstrip("/") + "/twilio/sms/status" if settings.public_base_url else "")
            )
            if callback_url:
                separator = "&" if "?" in callback_url else "?"
                payload["StatusCallback"] = f"{callback_url}{separator}outbox_id={row.id}"

            try:
                response = await client.post(
                    f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json",
                    data=payload,
                    auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                )
                response.raise_for_status()
                data = response.json()
                sid = data.get("sid")
                provider_status = str(data.get("status") or "queued").lower()[:20]
                # The UPDATE is conditional. A fast provider callback may have already
                # recorded 'delivered' or 'undelivered'; never regress that state.
                await db.execute(
                    update(SmsLog).where(SmsLog.id == row.id).values(
                        twilio_sid=sid,
                        status=case(
                            (SmsLog.status == "sending", provider_status),
                            else_=SmsLog.status,
                        ),
                        last_error=case(
                            (SmsLog.status == "sending", None),
                            else_=SmsLog.last_error,
                        ),
                    )
                )
                accepted += 1
            except httpx.HTTPStatusError as exc:
                # A Twilio HTTP response confirms that this request was rejected.
                status_code = exc.response.status_code
                permanent = 400 <= status_code < 500 and status_code != 429
                next_status = "undelivered" if permanent else "failed"
                await db.execute(
                    update(SmsLog).where(SmsLog.id == row.id, SmsLog.status == "sending").values(
                        status=next_status,
                        last_error=f"Twilio HTTP {status_code}: {exc.response.text[:300]}",
                    )
                )
                logger.warning("Twilio rejected outbox message %s with HTTP %s", row.id, status_code)
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                # Connection could not be established, so Twilio did not receive a request.
                await db.execute(
                    update(SmsLog).where(SmsLog.id == row.id, SmsLog.status == "sending").values(
                        status="failed", last_error=f"Connection failure: {str(exc)[:300]}",
                    )
                )
            except (httpx.HTTPError, ValueError) as exc:
                # Read timeout, malformed response or connection reset can occur after
                # provider acceptance; automatic retries could duplicate the SMS.
                await db.execute(
                    update(SmsLog).where(SmsLog.id == row.id, SmsLog.status == "sending").values(
                        status="uncertain",
                        last_error=f"Provider outcome uncertain; reconcile before retry: {str(exc)[:300]}",
                    )
                )
                logger.exception("SMS delivery outcome uncertain for outbox entry %s", row.id)
            await db.commit()
    return accepted
