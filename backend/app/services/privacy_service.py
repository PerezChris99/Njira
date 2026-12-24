import re
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import case, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import OperatorPrincipal
from app.models.alert import LoadAlert
from app.models.call import Call
from app.models.consent_event import ConsentEvent
from app.models.load import Load
from app.models.privacy_request import PrivacyRequest
from app.models.reservation import Reservation
from app.models.sms import SmsLog
from app.models.sms_opt_out import SmsOptOut
from app.services.audit_service import record_audit
from app.services.sms_consent_service import lock_sms_phone

REDACTED_PHONE = "+000000000000"
REDACTED_CONSENT_PHONE = "[redacted]"
_PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+[1-9](?:[\s().-]?\d){7,14}|0\d(?:[\s().-]?\d){7,11})(?!\w)"
)


def mask_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    return f"•••• {phone[-4:]}"


def _redact_embedded_phone_numbers(value: str | None) -> str | None:
    if value is None:
        return None
    return _PHONE_PATTERN.sub("[redacted contact]", value)


async def build_subject_export(db: AsyncSession, phone: str) -> dict:
    """Export only the requesting subject's records; redact other parties' contacts."""
    loads = (await db.execute(
        select(Load).where(Load.shipper_phone == phone).order_by(Load.created_at)
    )).scalars().all()
    reservations = (await db.execute(
        select(Reservation)
        .join(Load, Load.id == Reservation.load_id)
        .where(or_(Reservation.driver_phone == phone, Load.shipper_phone == phone))
        .order_by(Reservation.reserved_at)
    )).scalars().all()
    calls = (await db.execute(
        select(Call).where(Call.caller_phone == phone).order_by(Call.created_at)
    )).scalars().all()
    sms_rows = (await db.execute(
        select(SmsLog).where(SmsLog.to_phone == phone).order_by(SmsLog.created_at)
    )).scalars().all()
    alerts = (await db.execute(
        select(LoadAlert).where(LoadAlert.phone == phone).order_by(LoadAlert.created_at)
    )).scalars().all()
    consent_rows = (await db.execute(
        select(ConsentEvent).where(ConsentEvent.phone == phone).order_by(ConsentEvent.occurred_at)
    )).scalars().all()
    opted_out = await db.get(SmsOptOut, phone) is not None

    reservation_export = []
    for reservation in reservations:
        load = await db.get(Load, reservation.load_id)
        reservation_export.append({
            "id": reservation.id,
            "load_id": reservation.load_id,
            "route": f"{load.origin} to {load.destination}" if load else None,
            "cargo": load.cargo if load else None,
            "status": reservation.status,
            "reserved_at": reservation.reserved_at,
            "confirmed_at": reservation.confirmed_at,
            "completed_at": reservation.completed_at,
            "cancelled_at": reservation.cancelled_at,
            "no_show_at": reservation.no_show_at,
            "disputed_at": reservation.disputed_at,
            "resolved_at": reservation.resolved_at,
            "cancellation_reason": _redact_embedded_phone_numbers(reservation.cancellation_reason),
            "no_show_reason": _redact_embedded_phone_numbers(reservation.no_show_reason),
            "dispute_reason": _redact_embedded_phone_numbers(reservation.dispute_reason),
            "resolution": _redact_embedded_phone_numbers(reservation.resolution),
        })

    return {
        "generated_at": datetime.now(timezone.utc),
        "subject_phone": mask_phone(phone),
        "load_listings": [
            {
                "id": row.id,
                "origin": row.origin,
                "destination": row.destination,
                "cargo": row.cargo,
                "weight_tonnes": row.weight_tonnes,
                "pickup_date": row.pickup_date,
                "price": row.price,
                "currency": row.currency,
                "status": row.status,
                "notes": _redact_embedded_phone_numbers(row.notes),
                "created_at": row.created_at,
            }
            for row in loads
        ],
        "driver_reservations": reservation_export,
        "calls": [
            {
                "id": row.id,
                "origin": row.origin,
                "destination": row.destination,
                "capacity_tonnes": row.capacity_tonnes,
                "pickup_date": row.pickup_date,
                "matched_load_id": row.matched_load_id,
                "outcome": row.outcome,
                "duration_ms": row.duration_ms,
                "transcript_summary": _redact_embedded_phone_numbers(row.transcript_summary),
                "created_at": row.created_at,
                "ended_at": row.ended_at,
            }
            for row in calls
        ],
        "sms_messages": [
            {
                "id": row.id,
                "status": row.status,
                "body": _redact_embedded_phone_numbers(row.body),
                "created_at": row.created_at,
                "sent_at": row.sent_at,
            }
            for row in sms_rows
        ],
        "load_alert_subscriptions": [
            {
                "origin": row.origin_key,
                "destination": row.destination_key,
                "max_weight_tonnes": row.max_weight_tonnes,
                "pickup_date": row.pickup_date,
                "active": row.active,
                "expires_at": row.expires_at,
                "created_at": row.created_at,
            }
            for row in alerts
        ],
        "consent_history": [
            {
                "purpose": row.purpose,
                "action": row.action,
                "channel": row.channel,
                "wording_version": row.wording_version,
                "wording": row.wording,
                "source_ref": row.source_ref,
                "occurred_at": row.occurred_at,
            }
            for row in consent_rows
        ],
        "sms_opted_out": opted_out,
    }


async def anonymize_subject(
    db: AsyncSession,
    privacy_request: PrivacyRequest,
    actor: OperatorPrincipal,
    request,
) -> dict:
    """Redact closed subject records while preserving freight and STOP safeguards."""
    phone = privacy_request.subject_phone
    if not phone or privacy_request.request_type != "erasure":
        raise HTTPException(status_code=409, detail="This is not an open erasure request.")
    if (
        privacy_request.identity_verified_at is None
        or privacy_request.identity_verification_method is None
        or privacy_request.identity_verification_reference is None
        or privacy_request.identity_verified_by_operator_id is None
    ):
        raise HTTPException(status_code=409, detail="Record identity verification method and evidence before erasure.")

    await db.rollback()
    async with db.begin():
        # Match call/load/reservation creation's per-phone lock. Erasure cannot race
        # with another transaction recreating this subject's operational records.
        await lock_sms_phone(db, phone)
        privacy_row = (await db.execute(
            select(PrivacyRequest).where(PrivacyRequest.id == privacy_request.id).with_for_update()
        )).scalar_one_or_none()
        if (
            privacy_row is None
            or privacy_row.status not in {"received", "in_review"}
            or privacy_row.subject_phone != phone
            or privacy_row.identity_verified_at is None
            or privacy_row.identity_verification_method is None
            or privacy_row.identity_verification_reference is None
            or privacy_row.identity_verified_by_operator_id is None
        ):
            raise HTTPException(status_code=409, detail="Privacy request changed; refresh before proceeding.")

        active_call = (await db.execute(
            select(Call.id).where(
                Call.caller_phone == phone,
                Call.outcome == "in_progress",
            ).limit(1)
        )).scalar_one_or_none()
        active_shipper_load = (await db.execute(
            select(Load.id).where(
                Load.shipper_phone == phone,
                Load.status.in_(["open", "reserved", "confirmed", "disputed"]),
            ).limit(1)
        )).scalar_one_or_none()
        active_linked_reservation = (await db.execute(
            select(Reservation.id)
            .join(Load, Load.id == Reservation.load_id)
            .where(
                or_(
                    Reservation.driver_phone == phone,
                    Load.shipper_phone == phone,
                ),
                or_(
                    Reservation.status.in_(["reserved", "confirmed", "disputed"]),
                    Load.status.in_(["open", "reserved", "confirmed", "disputed"]),
                ),
            )
            .limit(1)
        )).scalar_one_or_none()
        if active_call or active_shipper_load or active_linked_reservation:
            raise HTTPException(
                status_code=409,
                detail="Erasure is blocked while this person has an active call or is attached to open, active or disputed freight work.",
            )

        suppression_exists = await db.get(SmsOptOut, phone) is not None
        counts = {}

        counts["loads"] = max((await db.execute(
            update(Load).where(Load.shipper_phone == phone).values(
                shipper_phone=REDACTED_PHONE,
                shipper_name=None,
                notes=None,
            )
        )).rowcount or 0, 0)

        linked_reservation_ids = (
            select(Reservation.id)
            .join(Load, Load.id == Reservation.load_id)
            .where(or_(Reservation.driver_phone == phone, Load.shipper_phone == phone))
        )
        counts["reservations"] = max((await db.execute(
            update(Reservation)
            .where(Reservation.id.in_(linked_reservation_ids))
            .values(
                driver_phone=case(
                    (Reservation.driver_phone == phone, REDACTED_PHONE),
                    else_=Reservation.driver_phone,
                ),
                cancellation_reason=None,
                no_show_reason=None,
                dispute_reason=None,
                resolution=None,
            )
        )).rowcount or 0, 0)

        # Voice-call details and alert preferences are not freight transaction
        # evidence. Delete them after verifying no active call is running.
        counts["calls"] = max((await db.execute(
            delete(Call).where(Call.caller_phone == phone)
        )).rowcount or 0, 0)

        counts["sms_messages"] = max((await db.execute(
            update(SmsLog).where(SmsLog.to_phone == phone).values(
                to_phone=REDACTED_PHONE,
                body="[REDACTED after verified data erasure request]",
                last_error=None,
                status=case(
                    (SmsLog.status == "submitting", "uncertain"),
                    (
                        SmsLog.status.in_(["pending", "failed"]) & SmsLog.twilio_sid.is_(None),
                        "cancelled",
                    ),
                    else_=SmsLog.status,
                ),
            )
        )).rowcount or 0, 0)

        counts["load_alerts"] = max((await db.execute(
            delete(LoadAlert).where(LoadAlert.phone == phone)
        )).rowcount or 0, 0)

        counts["consent_events"] = max((await db.execute(
            update(ConsentEvent).where(ConsentEvent.phone == phone).values(
                phone=REDACTED_CONSENT_PHONE,
            )
        )).rowcount or 0, 0)

        privacy_row.subject_phone = None
        privacy_row.requester_notes = "Redacted after verified data erasure."
        privacy_row.status = "fulfilled"
        privacy_row.completed_at = datetime.now(timezone.utc)
        privacy_row.suppression_record_retained = suppression_exists
        privacy_row.decision_notes = (
            "Personal identifiers were redacted from Njira operational records. "
            + (
                "The STOP suppression record was retained solely to prevent future unsolicited SMS."
                if suppression_exists else
                "No separate STOP suppression record existed."
            )
        )

        await record_audit(
            db,
            actor,
            action="privacy.erasure.completed",
            entity_type="privacy_request",
            entity_id=privacy_row.id,
            details={
                "redacted_record_counts": counts,
                "suppression_record_retained": suppression_exists,
            },
            request=request,
        )

    return {
        "request_id": privacy_row.id,
        "status": privacy_row.status,
        "redacted_record_counts": counts,
        "suppression_record_retained": suppression_exists,
    }
