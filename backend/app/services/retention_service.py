from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, delete, or_

from app.config import get_settings
from app.models.audit_event import AuditEvent
from app.models.call import Call
from app.models.sms import SmsLog

settings = get_settings()
RETAINABLE_SMS_STATES = ("delivered", "read", "undelivered", "cancelled", "canceled")


async def apply_retention(db, now: datetime | None = None) -> dict[str, int]:
    """Purge only configured, old, terminal call/SMS logs; preserve business and consent evidence."""
    reference = now or datetime.now(timezone.utc)
    counts = {"calls_deleted": 0, "sms_deleted": 0}

    if settings.call_retention_days > 0:
        cutoff = reference - timedelta(days=settings.call_retention_days)
        result = await db.execute(
            delete(Call).where(
                Call.created_at < cutoff,
                Call.outcome != "in_progress",
            )
        )
        counts["calls_deleted"] = max(result.rowcount or 0, 0)

    if settings.sms_retention_days > 0:
        cutoff = reference - timedelta(days=settings.sms_retention_days)
        result = await db.execute(
            delete(SmsLog).where(
                SmsLog.created_at < cutoff,
                or_(
                    SmsLog.status.in_(RETAINABLE_SMS_STATES),
                    and_(SmsLog.status == "failed", SmsLog.twilio_sid.is_not(None)),
                ),
            )
        )
        counts["sms_deleted"] = max(result.rowcount or 0, 0)

    total = counts["calls_deleted"] + counts["sms_deleted"]
    if total:
        db.add(AuditEvent(
            actor_email="system:retention",
            action="privacy.retention.purged",
            entity_type="retention",
            entity_id=None,
            details={
                **counts,
                "call_retention_days": settings.call_retention_days,
                "sms_retention_days": settings.sms_retention_days,
                "cutoff_reference": reference.isoformat(),
            },
        ))
    await db.commit()
    return counts
