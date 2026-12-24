import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.load import Load
from app.models.reservation import Reservation
from app.models.sms_opt_out import SmsOptOut
from app.services.sms_consent_service import lock_sms_phone
from app.services.sms_service import enqueue_sms
from app.services.transaction_lock_service import lock_load_operation
from app.time_utils import as_utc


class ReservationSmsConsentError(Exception):
    """Raised when a participant cannot receive the required booking notification."""


def _valid_e164(phone: str) -> bool:
    return bool(re.fullmatch(r"\+[1-9]\d{7,14}", phone or ""))


async def reserve_load(
    db: AsyncSession,
    load_id: str,
    call_sid: str,
    driver_phone: str,
) -> Reservation | None:
    if not _valid_e164(driver_phone):
        return None

    # Global lock order for consent-sensitive operations is:
    # recipient advisory locks (sorted) -> load row -> reservation row.
    # Privacy erasure takes the same phone lock before updating these rows.
    await db.rollback()
    async with db.begin():
        await lock_load_operation(db, load_id)
        expected_shipper_phone = (await db.execute(
            select(Load.shipper_phone).where(Load.id == load_id)
        )).scalar_one_or_none()
        if expected_shipper_phone is None:
            return None

        for phone in sorted({driver_phone, expected_shipper_phone}):
            await lock_sms_phone(db, phone)

        load = (
            await db.execute(
                select(Load).where(Load.id == load_id).with_for_update()
            )
        ).scalar_one_or_none()
        if load is None or load.shipper_phone != expected_shipper_phone:
            # A concurrent verified erasure may have redacted the shipper after the
            # initial lookup; never reserve against a stale recipient identity.
            return None

        existing = (
            await db.execute(
                select(Reservation).where(
                    Reservation.call_sid == call_sid,
                    Reservation.load_id == load_id,
                ).with_for_update()
            )
        ).scalar_one_or_none()
        if existing is not None:
            if load.status == "cancelled" or existing.status in {"cancelled", "expired"}:
                return None
            if existing.driver_phone != driver_phone:
                return None
            if existing.status in {"reserved", "confirmed"}:
                return existing
            return None

        if (
            load.status != "open"
            or not load.shipper_sms_consent
            or as_utc(load.pickup_date) <= datetime.now(timezone.utc)
        ):
            return None

        if await db.get(SmsOptOut, driver_phone) or await db.get(SmsOptOut, load.shipper_phone):
            raise ReservationSmsConsentError(
                "A driver or shipper number is opted out of SMS notifications."
            )

        reserved_at = datetime.now(timezone.utc)
        reservation = Reservation(
            load_id=load.id,
            call_sid=call_sid,
            driver_phone=driver_phone,
            reserved_at=reserved_at,
            hold_expires_at=reserved_at + timedelta(
                minutes=get_settings().reservation_hold_minutes
            ),
            status="reserved",
        )
        load.status = "reserved"
        load.reserved_at = reserved_at
        db.add(reservation)
        await db.flush()

        await enqueue_sms(
            db, driver_phone,
            f"Njira reservation {reservation.id[:8]}: {load.cargo}, {load.weight_tonnes} tonnes. "
            f"{load.origin} to {load.destination}; pickup {load.pickup_date.isoformat()}. "
            f"Shipper: {load.shipper_name or 'Shipper'} {load.shipper_phone}. Load ID: {load.id}.",
            f"reservation:{reservation.id}:driver",
        )
        await enqueue_sms(
            db, load.shipper_phone,
            f"Njira: your load {load.id} has been reserved. Driver contact: {driver_phone}. "
            f"Route: {load.origin} to {load.destination}; {load.weight_tonnes} tonnes.",
            f"reservation:{reservation.id}:shipper",
        )
    return reservation
