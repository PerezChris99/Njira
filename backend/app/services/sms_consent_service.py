import re

from sqlalchemy import and_, delete, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import utcnow
from app.models.consent_event import ConsentEvent
from app.models.alert import LoadAlert
from app.models.sms import SmsLog
from app.models.sms_opt_out import SmsOptOut

STOP_KEYWORDS = {"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT"}
START_KEYWORDS = {"START", "UNSTOP"}


def is_e164(phone: str) -> bool:
    return bool(re.fullmatch(r"\+[1-9]\d{7,14}", phone or ""))


async def lock_sms_phone(db: AsyncSession, phone: str) -> None:
    """Serialize opt-out and opt-in writes for one number on PostgreSQL."""
    if db.get_bind().dialect.name == "postgresql":
        await db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:phone, 0))"),
            {"phone": phone},
        )


async def record_consent_once(
    db: AsyncSession,
    *,
    phone: str,
    purpose: str,
    action: str,
    channel: str,
    wording_version: str,
    wording: str,
    source_ref: str | None,
    metadata_json: dict | None = None,
    actor_operator_id: str | None = None,
) -> bool:
    """Append one consent event per phone/purpose/action/channel/source reference."""
    if source_ref is not None:
        existing = (await db.execute(
            select(ConsentEvent.id).where(
                ConsentEvent.phone == phone,
                ConsentEvent.purpose == purpose,
                ConsentEvent.action == action,
                ConsentEvent.channel == channel,
                ConsentEvent.source_ref == source_ref,
            ).limit(1)
        )).scalar_one_or_none()
        if existing is not None:
            return False

    db.add(ConsentEvent(
        actor_operator_id=actor_operator_id,
        phone=phone,
        purpose=purpose,
        action=action,
        channel=channel,
        wording_version=wording_version,
        wording=wording,
        source_ref=source_ref,
        metadata_json=metadata_json or {},
    ))
    return True


async def apply_sms_keyword(
    db: AsyncSession,
    phone: str,
    keyword: str,
    source_ref: str | None = None,
) -> str:
    """Apply an idempotent inbound SMS consent command for one E.164 recipient."""
    normalized_phone = re.sub(r"[\s()-]", "", phone or "")
    command = (keyword or "").strip().upper()
    if not is_e164(normalized_phone):
        return "ignored"

    # Alert registration uses the same transaction-scoped lock. STOP and an
    # affirmative alert opt-in therefore have a deterministic order per number.
    await lock_sms_phone(db, normalized_phone)

    if command in STOP_KEYWORDS:
        values = {
            "phone": normalized_phone,
            "opted_out_at": utcnow(),
            "source": "inbound_keyword",
        }
        dialect = db.get_bind().dialect.name
        if dialect == "postgresql":
            statement = pg_insert(SmsOptOut).values(**values).on_conflict_do_nothing(
                index_elements=[SmsOptOut.phone]
            )
            await db.execute(statement)
        elif dialect == "sqlite":
            statement = sqlite_insert(SmsOptOut).values(**values).on_conflict_do_nothing(
                index_elements=[SmsOptOut.phone]
            )
            await db.execute(statement)
        elif await db.get(SmsOptOut, normalized_phone) is None:
            db.add(SmsOptOut(**values))
        await db.execute(
            update(LoadAlert)
            .where(LoadAlert.phone == normalized_phone, LoadAlert.active.is_(True))
            .values(active=False)
        )
        # Pending/retryable items are safe to cancel. A currently sending row is
        # marked uncertain because the provider request may already be in flight.
        await db.execute(
            update(SmsLog)
            .where(
                SmsLog.to_phone == normalized_phone,
                or_(
                    and_(SmsLog.status == "pending", SmsLog.twilio_sid.is_(None)),
                    and_(SmsLog.status == "failed", SmsLog.twilio_sid.is_(None)),
                ),
            )
            .values(
                status="cancelled",
                last_error="Recipient opted out before provider submission.",
            )
        )
        await db.execute(
            update(SmsLog)
            .where(
                SmsLog.to_phone == normalized_phone,
                SmsLog.status == "submitting",
            )
            .values(
                status="uncertain",
                last_error="Recipient opted out while provider submission may have been in flight; reconcile status.",
            )
        )
        for purpose in ("transactional_sms", "load_alerts"):
            await record_consent_once(
                db,
                phone=normalized_phone,
                purpose=purpose,
                action="revoked",
                channel="sms",
                wording_version="sms-keyword-v1",
                wording="The recipient sent a STOP-family keyword to withdraw SMS permission.",
                source_ref=source_ref,
                metadata_json={"keyword": command},
            )
        return "opted_out"

    if command in START_KEYWORDS:
        await db.execute(delete(SmsOptOut).where(SmsOptOut.phone == normalized_phone))
        # START restores general transactional SMS permission, but does not
        # re-enrol a separate load-alert subscription.
        await record_consent_once(
            db,
            phone=normalized_phone,
            purpose="transactional_sms",
            action="granted",
            channel="sms",
            wording_version="sms-keyword-v1",
            wording="The recipient sent START to restore SMS permission.",
            source_ref=source_ref,
            metadata_json={"keyword": command},
        )
        return "opted_in"

    return "ignored"
