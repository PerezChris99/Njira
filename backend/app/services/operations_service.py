from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.call import Call
from app.models.load import Load
from app.models.reservation import Reservation
from app.models.sms import SmsLog


async def get_operations_health(db: AsyncSession) -> dict:
    """Return privacy-safe operational counts and actionable exception signals."""
    now = datetime.now(timezone.utc)
    active_sms = ("pending", "submitting", "sending", "scheduled", "queued", "accepted")
    failed_sms = ("failed", "undelivered", "uncertain")

    async def count(statement) -> int:
        return int((await db.scalar(statement)) or 0)

    stale_holds = await count(
        select(func.count()).select_from(Reservation).join(
            Load, Load.id == Reservation.load_id
        ).where(
            Reservation.status == "reserved",
            Reservation.hold_expires_at.is_not(None),
            Reservation.hold_expires_at <= now,
            Load.status == "reserved",
        )
    )
    disputed = await count(
        select(func.count()).select_from(Reservation).where(
            Reservation.status == "disputed"
        )
    )
    uncertain_sms = await count(
        select(func.count()).select_from(SmsLog).where(SmsLog.status == "uncertain")
    )
    failed_sms_count = await count(
        select(func.count()).select_from(SmsLog).where(
            SmsLog.status.in_(("failed", "undelivered"))
        )
    )
    pending_sms = await count(
        select(func.count()).select_from(SmsLog).where(SmsLog.status.in_(active_sms))
    )
    pending_sms_over_five_minutes = await count(
        select(func.count()).select_from(SmsLog).where(
            SmsLog.status.in_(active_sms),
            SmsLog.created_at <= now - timedelta(minutes=5),
        )
    )
    active_calls_over_ten_minutes = await count(
        select(func.count()).select_from(Call).where(
            Call.outcome == "in_progress",
            Call.created_at <= now - timedelta(minutes=10),
        )
    )

    alerts = []
    if uncertain_sms:
        alerts.append({
            "code": "sms_uncertain",
            "severity": "critical",
            "count": uncertain_sms,
            "message": "SMS submissions have an ambiguous provider outcome and need SID reconciliation.",
        })
    if stale_holds:
        alerts.append({
            "code": "reservation_hold_expiry_backlog",
            "severity": "warning",
            "count": stale_holds,
            "message": "Reservation holds passed their expiry time and are awaiting the maintenance worker.",
        })
    if disputed:
        alerts.append({
            "code": "reservation_disputes",
            "severity": "warning",
            "count": disputed,
            "message": "Reservations remain in dispute and need operator review.",
        })
    if pending_sms_over_five_minutes:
        alerts.append({
            "code": "sms_queue_backlog",
            "severity": "warning",
            "count": pending_sms_over_five_minutes,
            "message": "SMS outbox entries have been pending for more than five minutes.",
        })
    if failed_sms_count:
        alerts.append({
            "code": "sms_delivery_failures",
            "severity": "warning",
            "count": failed_sms_count,
            "message": "SMS delivery failures require review.",
        })
    if active_calls_over_ten_minutes:
        alerts.append({
            "code": "long_running_calls",
            "severity": "warning",
            "count": active_calls_over_ten_minutes,
            "message": "Calls have remained in progress for more than ten minutes.",
        })

    return {
        "generated_at": now,
        "status": "critical" if any(a["severity"] == "critical" for a in alerts) else (
            "degraded" if alerts else "healthy"
        ),
        "metrics": {
            "pending_sms": pending_sms,
            "pending_sms_over_five_minutes": pending_sms_over_five_minutes,
            "failed_sms": failed_sms_count,
            "uncertain_sms": uncertain_sms,
            "stale_reservation_holds": stale_holds,
            "open_disputes": disputed,
            "calls_over_ten_minutes": active_calls_over_ten_minutes,
        },
        "alerts": alerts,
    }
