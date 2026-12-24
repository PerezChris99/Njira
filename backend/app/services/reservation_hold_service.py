from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.load import Load
from app.models.reservation import Reservation
from app.services.audit_service import record_audit
from app.services.sms_consent_service import lock_sms_phone
from app.services.sms_service import enqueue_sms
from app.time_utils import as_utc


async def expire_stale_reservation_holds(
    db: AsyncSession,
    *,
    now: datetime | None = None,
    limit: int = 100,
    load_id: str | None = None,
) -> int:
    """Expire abandoned, unconfirmed holds and safely release their loads.

    Every mutation locks Load before Reservation, matching reserve/confirm/cancel
    operations. A hold expiry is committed with its audit and participant notices.
    """
    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500")

    reference = now or datetime.now(timezone.utc)
    expired_count = 0
    await db.rollback()

    async with db.begin():
        candidates = select(Reservation.load_id).join(
            Load, Load.id == Reservation.load_id
        ).where(
            Reservation.status == "reserved",
            Reservation.hold_expires_at.is_not(None),
            Reservation.hold_expires_at <= reference,
            Load.status == "reserved",
        ).order_by(Reservation.hold_expires_at, Reservation.load_id).limit(limit)

        if load_id is not None:
            candidates = candidates.where(Reservation.load_id == load_id)

        candidate_ids = (await db.execute(candidates)).scalars().all()

        for candidate_id in candidate_ids:
            load = (await db.execute(
                select(Load).where(Load.id == candidate_id).with_for_update()
            )).scalar_one_or_none()
            if load is None or load.status != "reserved":
                continue

            reservation = (await db.execute(
                select(Reservation).where(
                    Reservation.load_id == candidate_id
                ).with_for_update()
            )).scalar_one_or_none()
            if (
                reservation is None
                or reservation.status != "reserved"
                or reservation.hold_expires_at is None
                or as_utc(reservation.hold_expires_at) > reference
            ):
                continue

            reservation.status = "expired"
            reservation.expired_at = reference
            reopen = as_utc(load.pickup_date) > reference
            load.status = "open" if reopen else "expired"
            load.reserved_at = None

            message = (
                f"Njira update: the reservation for {load.origin} to {load.destination} "
                f"(load {load.id}) expired before dispatcher confirmation. "
                + ("The load is available again." if reopen else "The pickup window has passed.")
            )
            for phone in sorted({reservation.driver_phone, load.shipper_phone}):
                await lock_sms_phone(db, phone)
            await enqueue_sms(
                db,
                reservation.driver_phone,
                message,
                f"reservation-hold-expired:{reservation.id}:driver",
            )
            await enqueue_sms(
                db,
                load.shipper_phone,
                message,
                f"reservation-hold-expired:{reservation.id}:shipper",
            )
            await record_audit(
                db,
                None,
                action="reservation.hold_expired",
                entity_type="reservation",
                entity_id=reservation.id,
                details={
                    "load_id": load.id,
                    "reopened": reopen,
                    "pickup_window_passed": not reopen,
                    "hold_expired_at": reference.isoformat(),
                },
            )
            expired_count += 1

    return expired_count
