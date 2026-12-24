from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.auth import OperatorPrincipal
from app.models.audit_event import AuditEvent
from app.models.load import Load
from app.models.operator import Operator
from app.models.reservation import Reservation
from app.models.sms import SmsLog
from app.services.reservation_lifecycle_service import transition_reservation


async def make_context(db_session, status="confirmed", pickup_delta_minutes=-90):
    actor_row = Operator(
        email="dispatcher@example.org",
        full_name="Dispatcher",
        password_hash="$2b$12$" + ("a" * 53),
        role="dispatcher",
        is_active=True,
    )
    db_session.add(actor_row)
    load = Load(
        origin="Gulu",
        origin_key="gulu",
        destination="Kampala",
        destination_key="kampala",
        cargo="maize",
        weight_tonnes=Decimal("12"),
        pickup_date=datetime.now(timezone.utc) + timedelta(minutes=pickup_delta_minutes),
        price=Decimal("45000"),
        currency="UGX",
        shipper_phone="+256700000001",
        shipper_name="Shipper",
        shipper_sms_consent=True,
        status=status,
    )
    db_session.add(load)
    await db_session.flush()
    reservation = Reservation(
        load_id=load.id,
        call_sid=f"CA-lifecycle-{load.id[:8]}",
        driver_phone="+256700000002",
        status=status,
        confirmed_at=datetime.now(timezone.utc) if status == "confirmed" else None,
    )
    db_session.add(reservation)
    await db_session.commit()
    actor = OperatorPrincipal(
        id=actor_row.id,
        email=actor_row.email,
        full_name=actor_row.full_name,
        role=actor_row.role,
    )
    return load, reservation, actor


@pytest.mark.asyncio
async def test_complete_confirmed_reservation_is_atomic_and_audited(db_session):
    load, reservation, actor = await make_context(db_session)

    result = await transition_reservation(db_session, load.id, "complete", actor, None)

    await db_session.refresh(load)
    await db_session.refresh(reservation)
    messages = (await db_session.execute(
        select(SmsLog).where(
            SmsLog.idempotency_key.like(f"reservation-complete:{reservation.id}:%")
        )
    )).scalars().all()
    audit = (await db_session.execute(
        select(AuditEvent).where(
            AuditEvent.action == "reservation.complete",
            AuditEvent.entity_id == reservation.id,
        )
    )).scalar_one()

    assert result.status == "completed"
    assert load.status == "completed"
    assert reservation.status == "completed"
    assert reservation.completed_at is not None
    assert len(messages) == 2
    assert audit.actor_operator_id == actor.id


@pytest.mark.asyncio
async def test_no_show_requires_reason_and_grace_period(db_session):
    load, reservation, actor = await make_context(db_session, status="confirmed", pickup_delta_minutes=-30)

    with pytest.raises(HTTPException) as early:
        await transition_reservation(
            db_session, load.id, "no_show", actor, None, reason="Driver did not arrive"
        )
    assert early.value.status_code == 409

    # Advance the load's pickup time beyond the no-show grace period.
    load.pickup_date = datetime.now(timezone.utc) - timedelta(minutes=61)
    await db_session.commit()
    with pytest.raises(HTTPException) as missing_reason:
        await transition_reservation(db_session, load.id, "no_show", actor, None, reason="   ")
    assert missing_reason.value.status_code == 422

    result = await transition_reservation(
        db_session, load.id, "no_show", actor, None, reason="Driver did not arrive at pickup."
    )
    await db_session.refresh(reservation)

    assert result.status == "no_show"
    assert reservation.status == "no_show"
    assert reservation.no_show_at is not None
    assert reservation.no_show_reason == "Driver did not arrive at pickup."


@pytest.mark.asyncio
async def test_dispute_requires_reason_and_must_be_resolved(db_session):
    load, reservation, actor = await make_context(db_session)

    disputed = await transition_reservation(
        db_session,
        load.id,
        "dispute",
        actor,
        None,
        reason="The shipper reports the cargo was not ready at pickup.",
    )
    assert disputed.status == "disputed"

    with pytest.raises(HTTPException) as invalid:
        await transition_reservation(
            db_session, load.id, "resolve", actor, None,
            reason="Resolved", outcome="completed",
        )
    assert invalid.value.status_code == 422

    resolved = await transition_reservation(
        db_session,
        load.id,
        "resolve",
        actor,
        None,
        reason="Both parties confirmed that delivery was completed.",
        outcome="completed",
    )
    await db_session.refresh(reservation)

    assert resolved.status == "completed"
    assert reservation.status == "completed"
    assert reservation.resolved_at is not None
    assert reservation.resolution == "Both parties confirmed that delivery was completed."


@pytest.mark.asyncio
async def test_completion_cannot_be_applied_to_open_or_reserved_load(db_session):
    load, reservation, actor = await make_context(
        db_session, status="reserved", pickup_delta_minutes=-120
    )
    with pytest.raises(HTTPException) as error:
        await transition_reservation(db_session, load.id, "complete", actor, None)
    assert error.value.status_code == 409



@pytest.mark.asyncio
async def test_no_show_can_be_disputed_and_replayed_without_duplicate_events(db_session):
    load, reservation, actor = await make_context(
        db_session, status="confirmed", pickup_delta_minutes=-120
    )

    first_no_show = await transition_reservation(
        db_session, load.id, "no_show", actor, None,
        reason="Driver did not arrive at the agreed pickup location.",
    )
    replayed_no_show = await transition_reservation(
        db_session, load.id, "no_show", actor, None,
    )
    assert first_no_show.status == "no_show"
    assert replayed_no_show.status == "no_show"

    no_show_sms = (await db_session.execute(
        select(SmsLog).where(
            SmsLog.idempotency_key.like(f"reservation-no_show:{reservation.id}:%")
        )
    )).scalars().all()
    no_show_audit = (await db_session.execute(
        select(AuditEvent).where(
            AuditEvent.action == "reservation.no_show",
            AuditEvent.entity_id == reservation.id,
        )
    )).scalars().all()
    assert len(no_show_sms) == 2
    assert len(no_show_audit) == 1

    disputed = await transition_reservation(
        db_session,
        load.id,
        "dispute",
        actor,
        None,
        reason="The driver disputes the recorded no-show and provided arrival evidence.",
    )
    replayed_dispute = await transition_reservation(
        db_session, load.id, "dispute", actor, None,
    )
    assert disputed.status == "disputed"
    assert replayed_dispute.status == "disputed"

    dispute_sms = (await db_session.execute(
        select(SmsLog).where(
            SmsLog.idempotency_key.like(f"reservation-dispute:{reservation.id}:%")
        )
    )).scalars().all()
    dispute_audit = (await db_session.execute(
        select(AuditEvent).where(
            AuditEvent.action == "reservation.dispute",
            AuditEvent.entity_id == reservation.id,
        )
    )).scalars().all()
    assert len(dispute_sms) == 2
    assert len(dispute_audit) == 1


@pytest.mark.asyncio
async def test_unconfirmed_hold_cannot_be_marked_no_show(db_session):
    load, reservation, actor = await make_context(
        db_session, status="reserved", pickup_delta_minutes=-120
    )
    with pytest.raises(HTTPException) as error:
        await transition_reservation(
            db_session,
            load.id,
            "no_show",
            actor,
            None,
            reason="Driver did not arrive for pickup.",
        )
    assert error.value.status_code == 409
