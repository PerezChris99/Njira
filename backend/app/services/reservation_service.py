import re
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.load import Load
from app.models.reservation import Reservation
from app.services.sms_service import enqueue_sms

def _valid_e164(phone: str) -> bool:
    return bool(re.fullmatch(r"\+[1-9]\d{7,14}", phone or ""))

async def reserve_load(db: AsyncSession, load_id: str, call_sid: str, driver_phone: str) -> Reservation | None:
    if not _valid_e164(driver_phone):
        return None
    # Release the read-only matching transaction before opening the reservation transaction.
    await db.rollback()
    reservation = None
    async with db.begin():
        reservation = (await db.execute(select(Reservation).where(
            Reservation.call_sid == call_sid, Reservation.load_id == load_id
        ))).scalar_one_or_none()
        if reservation is None:
            load = (await db.execute(select(Load).where(
                Load.id == load_id, Load.status == "open",
                Load.shipper_sms_consent.is_(True),
            ).with_for_update(skip_locked=True))).scalar_one_or_none()
            if load is None:
                return None
            reserved_at = datetime.now(timezone.utc)
            reservation = Reservation(
                load_id=load.id,
                call_sid=call_sid,
                driver_phone=driver_phone,
                reserved_at=reserved_at,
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
