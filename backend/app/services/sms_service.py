import logging
import re
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import HTTPException
from sqlalchemy import and_, case, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.sms import SmsLog
from app.models.sms_opt_out import SmsOptOut
from app.services.sms_consent_service import lock_sms_phone

logger = logging.getLogger(__name__)
settings = get_settings()
MAX_ATTEMPTS = 5
SENDING_STALE_AFTER = timedelta(minutes=5)

_PROVIDER_STATUS_RANK = {
    "pending": 0,
    "scheduled": 2,
    "accepted": 2,
    "queued": 3,
    "sending": 4,
    "sent": 5,
    "delivered": 6,
    "read": 7,
}
_PROVIDER_FAILURE_TERMINAL = {"undelivered", "failed", "canceled", "cancelled"}


def should_apply_provider_status(current_status: str, incoming_status: str) -> bool:
    """Reject stale/out-of-order callbacks while allowing uncertain rows to reconcile."""
    current = (current_status or "pending").strip().lower()
    incoming = (incoming_status or "").strip().lower()
    if incoming not in _PROVIDER_STATUS_RANK and incoming not in _PROVIDER_FAILURE_TERMINAL:
        return False
    if current == incoming:
        return True
    if current in _PROVIDER_FAILURE_TERMINAL or current in {"delivered", "read"}:
        return current == "delivered" and incoming == "read"
    if current == "uncertain":
        return True
    if incoming in _PROVIDER_FAILURE_TERMINAL:
        return True
    current_rank = _PROVIDER_STATUS_RANK.get(current, -1)
    incoming_rank = _PROVIDER_STATUS_RANK.get(incoming, -1)
    return incoming_rank >= current_rank


def retry_delay_seconds(attempts: int) -> int:
    """Bounded exponential delay after an explicit provider rejection."""
    return min(300, 15 * (2 ** max(0, attempts - 1)))


async def enqueue_sms(db: AsyncSession, to_phone: str, body: str, idempotency_key: str) -> SmsLog:
    opted_out = await db.get(SmsOptOut, to_phone)
    values = {
        "to_phone": to_phone,
        "body": body,
        "idempotency_key": idempotency_key,
        "status": "cancelled" if opted_out else "pending",
        "last_error": "Recipient opted out of SMS." if opted_out else None,
    }
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        statement = pg_insert(SmsLog).values(**values).on_conflict_do_nothing(
            index_elements=[SmsLog.idempotency_key]
        ).returning(SmsLog.id)
        inserted_id = (await db.execute(statement)).scalar_one_or_none()
        if inserted_id:
            return await db.get(SmsLog, inserted_id)
    elif dialect == "sqlite":
        statement = sqlite_insert(SmsLog).values(**values).on_conflict_do_nothing(
            index_elements=[SmsLog.idempotency_key]
        ).returning(SmsLog.id)
        inserted_id = (await db.execute(statement)).scalar_one_or_none()
        if inserted_id:
            return await db.get(SmsLog, inserted_id)

    existing = (await db.execute(
        select(SmsLog).where(SmsLog.idempotency_key == idempotency_key)
    )).scalar_one_or_none()
    if existing is not None:
        return existing

    row = SmsLog(**values)
    db.add(row)
    await db.flush()
    return row


async def _row_ready_for_submission(db: AsyncSession, row_id: str, phone: str) -> bool:
    """Serialize the final STOP check with provider submission for this recipient."""
    await lock_sms_phone(db, phone)
    current_status = (await db.execute(
        select(SmsLog.status).where(SmsLog.id == row_id)
    )).scalar_one_or_none()
    if current_status != "submitting":
        # The transaction-scoped recipient lock must be released even when STOP
        # has already changed the claimed row.
        await db.commit()
        return False

    opted_out = (await db.execute(
        select(SmsOptOut.phone).where(SmsOptOut.phone == phone)
    )).scalar_one_or_none()
    if opted_out:
        await db.execute(
            update(SmsLog).where(
                SmsLog.id == row_id, SmsLog.status == "submitting"
            ).values(
                status="cancelled",
                last_error="Recipient opted out before provider submission.",
            )
        )
        await db.commit()
        return False
    return True


async def reconcile_sms(db: AsyncSession, row_id: str) -> SmsLog:
    """Refresh one outbox row from Twilio without ever submitting a second message."""
    await db.rollback()
    row = await db.get(SmsLog, row_id)
    if row is None:
        raise HTTPException(status_code=404, detail="SMS outbox entry not found")
    if not row.twilio_sid:
        raise HTTPException(
            status_code=409,
            detail="This SMS has no Twilio SID. Provider delivery cannot be reconciled automatically.",
        )

    sid = row.twilio_sid
    if not settings.twilio_account_sid or not settings.twilio_auth_token:
        raise HTTPException(status_code=503, detail="Twilio credentials are not configured")

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
            response = await client.get(
                f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages/{sid}.json",
                auth=(settings.twilio_account_sid, settings.twilio_auth_token),
            )
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        logger.warning("Twilio reconciliation failed for outbox %s: HTTP %s", row_id, exc.response.status_code)
        raise HTTPException(status_code=502, detail="Twilio could not reconcile this message right now.") from None
    except (httpx.HTTPError, ValueError):
        logger.exception("Twilio reconciliation request failed for outbox %s", row_id)
        raise HTTPException(status_code=502, detail="Twilio could not reconcile this message right now.") from None

    if not isinstance(payload, dict):
        raise HTTPException(status_code=502, detail="Twilio returned an invalid message response.")
    if payload.get("sid") != sid:
        raise HTTPException(status_code=502, detail="Twilio returned a different message identifier.")
    provider_status = str(payload.get("status") or "").strip().lower()
    if provider_status not in (set(_PROVIDER_STATUS_RANK) | _PROVIDER_FAILURE_TERMINAL):
        raise HTTPException(status_code=502, detail="Twilio returned an unsupported message status.")

    await db.rollback()
    async with db.begin():
        current = (await db.execute(
            select(SmsLog).where(SmsLog.id == row_id).with_for_update()
        )).scalar_one_or_none()
        if current is None:
            raise HTTPException(status_code=404, detail="SMS outbox entry not found")
        if current.twilio_sid != sid:
            raise HTTPException(status_code=409, detail="The provider message changed during reconciliation.")
        if should_apply_provider_status(current.status, provider_status):
            current.status = provider_status
            error_code = str(payload.get("error_code") or "")
            current.last_error = f"Twilio error {error_code}" if error_code else None
            if provider_status in {"sent", "delivered", "read"} and current.sent_at is None:
                current.sent_at = datetime.now(timezone.utc)

    await db.refresh(current)
    return current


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
            SmsLog.status == "submitting",
            SmsLog.last_attempt_at < stale_before,
        ).limit(limit).with_for_update(skip_locked=True)
    )).scalars().all()
    for row in stale_rows:
        row.status = "uncertain"
        row.last_error = "Worker lease expired while awaiting provider response; reconcile with Twilio before retry."
    if stale_rows:
        await db.commit()

    # Any row already carrying a provider SID represents a submission that Twilio
    # knows about. It must never be submitted again, even if a stale/reconciled
    # provider status is "pending".
    retry_conditions = [and_(SmsLog.status == "pending", SmsLog.twilio_sid.is_(None))]
    for attempt in range(1, MAX_ATTEMPTS):
        due_before = now - timedelta(seconds=retry_delay_seconds(attempt))
        retry_conditions.append(and_(
            SmsLog.status == "failed",
            SmsLog.twilio_sid.is_(None),
            SmsLog.attempts == attempt,
            SmsLog.last_attempt_at <= due_before,
        ))
    rows = (await db.execute(
        select(SmsLog).where(
            or_(*retry_conditions),
            SmsLog.attempts < MAX_ATTEMPTS,
        ).order_by(SmsLog.created_at, SmsLog.id).limit(limit).with_for_update(skip_locked=True)
    )).scalars().all()
    if not rows:
        return 0

    for row in rows:
        row.status = "submitting"
        row.attempts += 1
        row.last_attempt_at = now
    await db.commit()

    accepted = 0
    async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
        for row in rows:
            # STOP can change a claimed row to cancelled/uncertain. START removes
            # global suppression but must not revive that already-claimed message.
            if not await _row_ready_for_submission(db, row.id, row.to_phone):
                continue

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
                if not isinstance(data, dict):
                    raise ValueError("Twilio returned a non-object message response.")
                sid = data.get("sid")
                if not isinstance(sid, str) or not re.fullmatch(r"SM[a-fA-F0-9]{32}", sid):
                    sid = None
                provider_status = str(data.get("status") or "queued").lower()[:20]
                if not sid:
                    await db.execute(
                        update(SmsLog).where(SmsLog.id == row.id, SmsLog.status == "submitting").values(
                            status="uncertain",
                            last_error="Twilio returned no message SID; reconcile before retry.",
                        )
                    )
                elif provider_status not in (set(_PROVIDER_STATUS_RANK) | _PROVIDER_FAILURE_TERMINAL):
                    await db.execute(
                        update(SmsLog).where(SmsLog.id == row.id).values(
                            twilio_sid=case(
                                (SmsLog.twilio_sid.is_(None), sid),
                                else_=SmsLog.twilio_sid,
                            ),
                            status=case(
                                (SmsLog.status == "submitting", "uncertain"),
                                else_=SmsLog.status,
                            ),
                            last_error=case(
                                (SmsLog.status == "submitting", "Twilio returned an unrecognized status; reconcile with the stored SID."),
                                else_=SmsLog.last_error,
                            ),
                        )
                    )
                else:
                    # A fast callback may have already recorded a later provider state.
                    # Never regress it, and never overwrite an existing provider SID.
                    await db.execute(
                        update(SmsLog).where(SmsLog.id == row.id).values(
                            twilio_sid=case(
                                (SmsLog.twilio_sid.is_(None), sid),
                                else_=SmsLog.twilio_sid,
                            ),
                            status=case(
                                (SmsLog.status == "submitting", provider_status),
                                else_=SmsLog.status,
                            ),
                            last_error=case(
                                (SmsLog.status == "submitting", None),
                                else_=SmsLog.last_error,
                            ),
                        )
                    )
                    accepted += 1
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                # A 429 is an explicit rate-limit rejection and is safe to retry.
                # Other 4xx responses are permanent request rejections. A 408, 5xx,
                # or redirect can be ambiguous, so park it instead of risking a duplicate.
                if status_code == 429:
                    next_status = "failed"
                    message = "Twilio rate-limited this request; retry is safe."
                elif 400 <= status_code < 500 and status_code != 408:
                    next_status = "undelivered"
                    message = "Twilio rejected this request permanently."
                else:
                    next_status = "uncertain"
                    message = "Provider HTTP response may be ambiguous; reconcile before retry."
                await db.execute(
                    update(SmsLog).where(SmsLog.id == row.id, SmsLog.status == "submitting").values(
                        status=next_status,
                        last_error=f"{message} HTTP {status_code}: {exc.response.text[:300]}",
                    )
                )
                logger.warning("Twilio returned HTTP %s for outbox message %s (%s)", status_code, row.id, next_status)
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                await db.execute(
                    update(SmsLog).where(SmsLog.id == row.id, SmsLog.status == "submitting").values(
                        status="failed", last_error=f"Connection failure: {str(exc)[:300]}",
                    )
                )
            except (httpx.HTTPError, ValueError) as exc:
                await db.execute(
                    update(SmsLog).where(SmsLog.id == row.id, SmsLog.status == "submitting").values(
                        status="uncertain",
                        last_error=f"Provider outcome uncertain; reconcile before retry: {str(exc)[:300]}",
                    )
                )
                logger.exception("SMS delivery outcome uncertain for outbox entry %s", row.id)
            await db.commit()
    return accepted
