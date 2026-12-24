import hashlib
import json
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import OperatorPrincipal
from app.models.alert import LoadAlert
from app.models.load import Load
from app.models.reservation import Reservation
from app.models.sms_opt_out import SmsOptOut
from app.schemas.load import LoadCreate
from app.services.matching_service import currency_for_origin, normalize_place
from app.services.sms_consent_service import lock_sms_phone, record_consent_once
from app.services.transaction_lock_service import lock_load_operation
from app.services.audit_service import record_audit
from app.services.sms_service import enqueue_sms

EAT = ZoneInfo("Africa/Kampala")


async def expire_open_loads(db: AsyncSession) -> int:
    """Move unreserved listings past pickup into a terminal expired state."""
    result = await db.execute(
        update(Load)
        .where(
            Load.status == "open",
            Load.pickup_date <= datetime.now(timezone.utc),
        )
        .values(status="expired")
    )
    expired = max(result.rowcount or 0, 0)
    if expired:
        await db.commit()
    return expired


def _payload_fingerprint(payload: LoadCreate) -> str:
    canonical = json.dumps(
        payload.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def _existing_idempotent_load(
    db: AsyncSession, key: str, fingerprint: str
) -> Load | None:
    existing = (
        await db.execute(select(Load).where(Load.idempotency_key == key))
    ).scalar_one_or_none()
    if existing is not None and existing.request_fingerprint != fingerprint:
        raise HTTPException(
            status_code=409,
            detail="This Idempotency-Key was already used with a different load payload.",
        )
    return existing


async def create_load(
    db: AsyncSession,
    payload: LoadCreate,
    idempotency_key: str | None = None,
    actor: OperatorPrincipal | None = None,
    request=None,
) -> Load:
    if idempotency_key is not None and not re.fullmatch(r"[A-Za-z0-9._:-]{8,128}", idempotency_key):
        raise HTTPException(status_code=422, detail="Invalid Idempotency-Key format.")

    expected_currency = currency_for_origin(payload.origin)
    if expected_currency and payload.currency != expected_currency:
        raise HTTPException(
            status_code=422,
            detail=f"Loads originating in {payload.origin} must be priced in {expected_currency}.",
        )

    fingerprint = _payload_fingerprint(payload) if idempotency_key else None
    if idempotency_key:
        existing = await _existing_idempotent_load(db, idempotency_key, fingerprint)
        if existing is not None:
            return existing

    origin_key = normalize_place(payload.origin)
    destination_key = normalize_place(payload.destination)
    pickup_day = payload.pickup_date.astimezone(EAT).date()

    # Read matching subscriptions before creating the listing. Acquire all affected
    # phone locks in a single stable order, including the shipper, so privacy erasure,
    # STOP/START, reservation and listing creation serialize without lock inversion.
    alerts = (await db.execute(select(LoadAlert).where(
        LoadAlert.active.is_(True),
        LoadAlert.origin_key == origin_key,
        LoadAlert.destination_key == destination_key,
        LoadAlert.pickup_date == pickup_day,
        LoadAlert.max_weight_tonnes >= payload.weight_tonnes,
        or_(LoadAlert.expires_at.is_(None), LoadAlert.expires_at > datetime.now(timezone.utc)),
    ))).scalars().all()
    phones_to_lock = {payload.shipper_phone, *(alert.phone for alert in alerts)}
    for phone in sorted(phones_to_lock):
        await lock_sms_phone(db, phone)

    load = Load(
        **payload.model_dump(),
        origin_key=origin_key,
        destination_key=destination_key,
        status="open",
        idempotency_key=idempotency_key,
        request_fingerprint=fingerprint,
    )
    db.add(load)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        if idempotency_key:
            existing = await _existing_idempotent_load(db, idempotency_key, fingerprint)
            if existing is not None:
                return existing
        raise

    for alert in sorted(alerts, key=lambda item: (item.phone, item.id)):
        await db.refresh(alert)
        if not alert.active or await db.get(SmsOptOut, alert.phone):
            continue
        await enqueue_sms(
            db, alert.phone,
            f"Njira load alert: {load.cargo}, {load.weight_tonnes} tonnes, {load.origin} to {load.destination}, "
            f"pickup {load.pickup_date.isoformat()}. Call Njira to reserve. Load ID {load.id}.",
            f"load-alert:{alert.id}:{load.id}",
        )
    if payload.shipper_sms_consent:
        await record_consent_once(
            db,
            actor_operator_id=actor.id if actor else None,
            phone=load.shipper_phone,
            purpose="transactional_sms",
            action="granted",
            channel="operator",
            wording_version="shipper-sms-v1",
            wording=(
                "The operator attests that the shipper expressly agreed to receive "
                "SMS messages about this load reservation and its operational status."
            ),
            source_ref=load.id,
            metadata_json={
                "load_id": load.id,
                "operator_email": actor.email if actor else "api",
                "capture": "load-posting-consent-checkbox",
            },
        )
    if actor is not None:
        await record_audit(
            db, actor,
            action="load.created",
            entity_type="load",
            entity_id=load.id,
            details={"origin": load.origin, "destination": load.destination, "status": "open"},
            request=request,
        )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        if idempotency_key:
            existing = await _existing_idempotent_load(db, idempotency_key, fingerprint)
            if existing is not None:
                return existing
        raise
    await db.refresh(load)
    return load


async def cancel_load(
    db: AsyncSession,
    load_id: str,
    actor: OperatorPrincipal | None = None,
    request=None,
    reason: str | None = None,
) -> Load:
    """Cancel a listing with consistent locks, reasons and participant notices."""
    if not reason or len(reason.strip()) < 5:
        raise HTTPException(status_code=422, detail="A cancellation reason of at least five characters is required.")

    await db.rollback()
    async with db.begin():
        await lock_load_operation(db, load_id)

        preview = (await db.execute(
            select(Load.shipper_phone, Load.status).where(Load.id == load_id)
        )).one_or_none()
        if preview is None:
            raise HTTPException(status_code=404, detail="Load not found")

        reservation_preview = (await db.execute(
            select(Reservation.driver_phone, Reservation.status)
            .where(
                Reservation.load_id == load_id,
                Reservation.status.in_(["reserved", "confirmed", "disputed"]),
            )
            .order_by(Reservation.reserved_at.desc())
            .limit(1)
        )).one_or_none()

        recipients = {preview.shipper_phone}
        if reservation_preview is not None:
            recipients.add(reservation_preview.driver_phone)
        for phone in sorted(recipients):
            await lock_sms_phone(db, phone)

        load = (await db.execute(
            select(Load).where(Load.id == load_id).with_for_update()
        )).scalar_one_or_none()
        if load is None:
            raise HTTPException(status_code=404, detail="Load not found")
        if load.shipper_phone != preview.shipper_phone:
            raise HTTPException(status_code=409, detail="The load contact changed; refresh and retry.")

        reservation = (await db.execute(
            select(Reservation)
            .where(
                Reservation.load_id == load_id,
                Reservation.status.in_(["reserved", "confirmed", "disputed"]),
            )
            .order_by(Reservation.reserved_at.desc())
            .limit(1)
            .with_for_update()
        )).scalar_one_or_none()
        if (
            (reservation is None) != (reservation_preview is None)
            or (
                reservation is not None
                and reservation.driver_phone != reservation_preview.driver_phone
            )
        ):
            raise HTTPException(status_code=409, detail="Reservation participants changed; refresh and retry.")

        if load.status == "cancelled":
            if reservation is not None and reservation.status != "cancelled":
                raise HTTPException(status_code=409, detail="Load and reservation cancellation states are inconsistent.")
            return load

        if load.status not in {"open", "reserved", "confirmed"}:
            raise HTTPException(status_code=409, detail="This load cannot be cancelled from its current state.")

        if load.status == "open" and reservation is not None:
            raise HTTPException(status_code=409, detail="An open load unexpectedly has a reservation; investigate before cancelling.")
        if load.status in {"reserved", "confirmed"} and (
            reservation is None or reservation.status != load.status
        ):
            raise HTTPException(status_code=409, detail="Load and reservation states are inconsistent; investigate before cancelling.")

        previous_status = load.status
        if reservation is not None:
            reservation.status = "cancelled"
            reservation.cancelled_at = datetime.now(timezone.utc)
            reservation.cancellation_reason = reason.strip()
            await enqueue_sms(
                db,
                reservation.driver_phone,
                f"Njira update: your reservation for {load.origin} to {load.destination} "
                f"(load {load.id}) has been cancelled. Reason: {reason.strip()[:250]}. "
                "Contact the dispatcher before travelling.",
                f"load-cancel:{load.id}:driver",
            )
            await enqueue_sms(
                db,
                load.shipper_phone,
                f"Njira update: load {load.id} from {load.origin} to {load.destination} "
                f"has been cancelled. Reason: {reason.strip()[:250]}. "
                "No driver should be dispatched for this booking.",
                f"load-cancel:{load.id}:shipper",
            )

        load.status = "cancelled"
        if actor is not None:
            await record_audit(
                db, actor,
                action="load.cancelled",
                entity_type="load",
                entity_id=load.id,
                details={"reason": reason.strip(), "previous_status": previous_status},
                request=request,
            )

    await db.refresh(load)
    return load


async def list_loads(db: AsyncSession, limit: int = 25, offset: int = 0, status: str | None = None):
    await expire_open_loads(db)
    statement, count_statement = select(Load), select(func.count()).select_from(Load)
    if status:
        statement = statement.where(Load.status == status)
        count_statement = count_statement.where(Load.status == status)
    rows = (await db.execute(
        statement.order_by(Load.created_at.desc(), Load.id.desc()).limit(limit).offset(offset)
    )).scalars().all()
    total = (await db.execute(count_statement)).scalar_one()
    return rows, total


async def get_load(db: AsyncSession, load_id: str) -> Load | None:
    return (await db.execute(select(Load).where(Load.id == load_id))).scalar_one_or_none()
