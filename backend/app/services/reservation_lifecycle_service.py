from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import OperatorPrincipal
from app.models.load import Load
from app.models.reservation import Reservation
from app.services.audit_service import record_audit
from app.services.sms_consent_service import lock_sms_phone
from app.services.sms_service import enqueue_sms
from app.services.transaction_lock_service import lock_load_operation
from app.time_utils import as_utc

NO_SHOW_GRACE_MINUTES = 60


async def _notify_participants(
    db: AsyncSession,
    load: Load,
    reservation: Reservation,
    *,
    event_key: str,
    message: str,
) -> None:
    for role, phone in (("driver", reservation.driver_phone), ("shipper", load.shipper_phone)):
        await enqueue_sms(
            db,
            phone,
            message,
            f"reservation-{event_key}:{reservation.id}:{role}",
        )


async def transition_reservation(
    db: AsyncSession,
    load_id: str,
    action: str,
    actor: OperatorPrincipal,
    request: Request,
    *,
    reason: str | None = None,
    outcome: str | None = None,
) -> Load:
    """Apply one audited, transactional freight reservation state transition."""
    await db.rollback()
    async with db.begin():
        await lock_load_operation(db, load_id)
        preview = (await db.execute(
            select(Load.shipper_phone, Load.status).where(Load.id == load_id)
        )).one_or_none()
        if preview is None:
            raise HTTPException(status_code=404, detail="Load not found.")
        reservation_preview = (await db.execute(
            select(Reservation.driver_phone, Reservation.status)
            .where(
                Reservation.load_id == load_id,
                Reservation.status.in_(["reserved", "confirmed", "completed", "no_show", "cancelled", "disputed"]),
            )
            .order_by(Reservation.reserved_at.desc())
            .limit(1)
        )).one_or_none()
        if reservation_preview is None:
            raise HTTPException(status_code=409, detail="This load has no reservation.")

        for phone in sorted({preview.shipper_phone, reservation_preview.driver_phone}):
            await lock_sms_phone(db, phone)

        load = (await db.execute(
            select(Load).where(Load.id == load_id).with_for_update()
        )).scalar_one_or_none()
        if load is None:
            raise HTTPException(status_code=404, detail="Load not found.")
        if load.shipper_phone != preview.shipper_phone:
            raise HTTPException(status_code=409, detail="Load contact changed; refresh and retry.")

        reservation = (await db.execute(
            select(Reservation)
            .where(
                Reservation.load_id == load_id,
                Reservation.status.in_(["reserved", "confirmed", "completed", "no_show", "cancelled", "disputed"]),
            )
            .order_by(Reservation.reserved_at.desc())
            .limit(1)
            .with_for_update()
        )).scalar_one_or_none()
        if (
            reservation is None
            or reservation.driver_phone != reservation_preview.driver_phone
        ):
            raise HTTPException(status_code=409, detail="Reservation participants changed; refresh and retry.")
        if load.status != reservation.status:
            raise HTTPException(
                status_code=409,
                detail="Load and reservation states are inconsistent; investigate before proceeding.",
            )

        now = datetime.now(timezone.utc)
        event_message = ""
        audit_details: dict = {"previous_reservation_status": reservation.status}

        if action == "complete":
            if reservation.status == "completed" and load.status == "completed":
                return load
            if reservation.status != "confirmed" or load.status != "confirmed":
                raise HTTPException(status_code=409, detail="Only a confirmed reservation can be completed.")
            if as_utc(load.pickup_date) > now:
                raise HTTPException(status_code=409, detail="Pickup time has not arrived; this reservation cannot be completed yet.")
            reservation.status = "completed"
            reservation.completed_at = now
            load.status = "completed"
            event_message = (
                f"Njira update: the reservation for {load.origin} to {load.destination} "
                f"(load {load.id}) has been marked completed."
            )

        elif action == "no_show":
            if reservation.status == "no_show" and load.status == "no_show":
                return load
            if not reason or len(reason.strip()) < 5:
                raise HTTPException(status_code=422, detail="A no-show reason of at least five characters is required.")
            if reservation.status not in {"reserved", "confirmed"} or load.status not in {"reserved", "confirmed"}:
                raise HTTPException(status_code=409, detail="Only an active reservation can be marked no-show.")
            eligible_at = as_utc(load.pickup_date) + timedelta(minutes=NO_SHOW_GRACE_MINUTES)
            if now < eligible_at:
                raise HTTPException(
                    status_code=409,
                    detail=f"No-show can only be recorded at least {NO_SHOW_GRACE_MINUTES} minutes after pickup time.",
                )
            reservation.status = "no_show"
            reservation.no_show_at = now
            reservation.no_show_reason = reason.strip()
            load.status = "no_show"
            audit_details["reason"] = reason.strip()
            event_message = (
                f"Njira update: load {load.id} from {load.origin} to {load.destination} "
                f"was marked no-show. Reason: {reason.strip()[:300]}"
            )

        elif action == "dispute":
            if reservation.status == "disputed" and load.status == "disputed":
                return load
            if not reason or len(reason.strip()) < 10:
                raise HTTPException(status_code=422, detail="A dispute reason of at least ten characters is required.")
            disputable_states = {"reserved", "confirmed", "completed", "no_show", "cancelled"}
            if reservation.status not in disputable_states or load.status not in disputable_states:
                raise HTTPException(status_code=409, detail="This reservation cannot enter dispute from its current state.")
            reservation.status = "disputed"
            reservation.disputed_at = now
            reservation.dispute_reason = reason.strip()
            load.status = "disputed"
            audit_details["reason"] = reason.strip()
            event_message = (
                f"Njira update: load {load.id} from {load.origin} to {load.destination} "
                "has been placed into dispute review. The dispatcher will follow up."
            )

        elif action == "resolve":
            if outcome not in {"completed", "cancelled"}:
                raise HTTPException(status_code=422, detail="Resolution outcome must be completed or cancelled.")
            if (
                reservation.status == outcome
                and load.status == outcome
                and reservation.resolved_at is not None
            ):
                return load
            if reservation.status != "disputed" or load.status != "disputed":
                raise HTTPException(status_code=409, detail="Only a disputed reservation can be resolved.")
            if not reason or len(reason.strip()) < 10:
                raise HTTPException(status_code=422, detail="A resolution explanation of at least ten characters is required.")
            if outcome == "completed":
                reservation.status = "completed"
                reservation.completed_at = now
                load.status = "completed"
            else:
                reservation.status = "cancelled"
                reservation.cancelled_at = now
                reservation.cancellation_reason = reason.strip()
                load.status = "cancelled"
            reservation.resolved_at = now
            reservation.resolution = reason.strip()
            audit_details.update({"outcome": outcome, "resolution": reason.strip()})
            event_message = (
                f"Njira update: the dispute for load {load.id} has been resolved. "
                f"Outcome: {outcome}. The dispatcher will contact you if more details are required."
            )
        else:
            raise HTTPException(status_code=422, detail="Unsupported reservation transition.")

        await _notify_participants(
            db,
            load,
            reservation,
            event_key=action,
            message=event_message,
        )
        audit_details.update({
            "reservation_id": reservation.id,
            "new_reservation_status": reservation.status,
            "new_load_status": load.status,
        })
        await record_audit(
            db,
            actor,
            action=f"reservation.{action}",
            entity_type="reservation",
            entity_id=reservation.id,
            details=audit_details,
            request=request,
        )

    await db.refresh(load)
    return load
