from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.config import get_settings
from app.models.load import Load
from app.models.reservation import Reservation
from app.services.audit_service import record_audit
from app.services.sms_consent_service import lock_sms_phone
from app.services.sms_service import enqueue_sms
from app.services.transaction_lock_service import lock_load_operation
from app.time_utils import as_utc

settings = get_settings()


async def expire_stale_reservations(db, now: datetime | None = None) -> int:
    """Release unconfirmed holds after the configured window, retaining history."""
    reference = now or datetime.now(timezone.utc)
    cutoff = reference - timedelta(minutes=settings.reservation_hold_minutes)

    await db.rollback()
    expired_count = 0
    async with db.begin():
        candidates = (await db.execute(
            select(Load.id)
            .join(Reservation, Reservation.load_id == Load.id)
            .where(
                Load.status == "reserved",
                Reservation.status == "reserved",
                Reservation.reserved_at <= cutoff,
            )
            .order_by(Load.id)
        )).scalars().all()

        for load_id in candidates:
            await lock_load_operation(db, load_id)

            preview = (await db.execute(
                select(Load.shipper_phone, Reservation.driver_phone)
                .join(Reservation, Reservation.load_id == Load.id)
                .where(
                    Load.id == load_id,
                    Reservation.status == "reserved",
                )
            )).one_or_none()
            if preview is None:
                continue

            for phone in sorted({preview.shipper_phone, preview.driver_phone}):
                await lock_sms_phone(db, phone)

            load = (await db.execute(
                select(Load).where(Load.id == load_id).with_for_update()
            )).scalar_one_or_none()
            reservation = (await db.execute(
                select(Reservation)
                .where(
                    Reservation.load_id == load_id,
                    Reservation.status == "reserved",
                )
                .order_by(Reservation.reserved_at.desc())
                .limit(1)
                .with_for_update()
            )).scalar_one_or_none()

            if load is None or reservation is None:
                continue
            if (
                load.status != "reserved"
                or load.shipper_phone != preview.shipper_phone
                or reservation.driver_phone != preview.driver_phone
                or as_utc(reservation.reserved_at) > cutoff
            ):
                continue

            reservation.status = "expired"
            reservation.expired_at = reference
            load.status = "open" if as_utc(load.pickup_date) > reference else "expired"

            message = (
                f"Njira update: the reservation hold for load {load.id} "
                f"({load.origin} to {load.destination}) expired because it was not confirmed "
                f"within {settings.reservation_hold_minutes} minutes. "
                + (
                    "The load is available again."
                    if load.status == "open"
                    else "The pickup time has passed and the load is no longer available."
                )
            )
            for role, phone in (
                ("driver", reservation.driver_phone),
                ("shipper", load.shipper_phone),
            ):
                await enqueue_sms(
                    db,
                    phone,
                    message,
                    f"reservation-hold-expired:{reservation.id}:{role}",
                )

            await record_audit(
                db,
                None,
                action="reservation.hold_expired",
                entity_type="reservation",
                entity_id=reservation.id,
                details={
                    "load_id": load.id,
                    "hold_minutes": settings.reservation_hold_minutes,
                    "load_status_after_expiry": load.status,
                },
            )
            expired_count += 1

    return expired_count
