from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models.audit_event import AuditEvent
from app.models.load import Load
from app.models.reservation import Reservation
from app.models.sms import SmsLog
from app.services import reservation_hold_service, sms_service
from app.services.reservation_hold_service import expire_stale_reservations
from app.services.reservation_service import reserve_load


async def create_reserved_load(db_session, *, pickup_delta_days=2):
    load = Load(
        origin="Gulu",
        origin_key="gulu",
        destination="Kampala",
        destination_key="kampala",
        cargo="maize",
        weight_tonnes=Decimal("12"),
        pickup_date=datetime.now(timezone.utc) + timedelta(days=pickup_delta_days),
        price=Decimal("45000"),
        currency="UGX",
        shipper_phone="+256700000001",
        shipper_name="Demo Shipper",
        shipper_sms_consent=True,
        status="open",
    )
    db_session.add(load)
    await db_session.commit()
    reservation = await reserve_load(
        db_session, load.id, f"CA-hold-{load.id[:8]}", "+256700000002"
    )
    assert reservation is not None
    return load, reservation


@pytest.mark.asyncio
async def test_unconfirmed_hold_expires_reopens_future_load_and_preserves_history(
    db_session, monkeypatch
):
    monkeypatch.setattr(reservation_hold_service.settings, "reservation_hold_minutes", 30)
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    load, reservation = await create_reserved_load(db_session)
    now = datetime.now(timezone.utc)
    reservation.reserved_at = now - timedelta(minutes=31)
    await db_session.commit()

    expired = await expire_stale_reservations(db_session, now)

    await db_session.refresh(load)
    await db_session.refresh(reservation)
    messages = (await db_session.execute(
        select(SmsLog).where(
            SmsLog.idempotency_key.like(f"reservation-hold-expired:{reservation.id}:%")
        )
    )).scalars().all()
    audits = (await db_session.execute(
        select(AuditEvent).where(
            AuditEvent.action == "reservation.hold_expired",
            AuditEvent.entity_id == reservation.id,
        )
    )).scalars().all()

    assert expired == 1
    assert load.status == "open"
    assert reservation.status == "expired"
    assert reservation.expired_at is not None
    assert len(messages) == 2
    assert len(audits) == 1
    assert await expire_stale_reservations(db_session, now) == 0

    replacement = await reserve_load(
        db_session, load.id, "CA-hold-replacement", "+256700000003"
    )
    history = (await db_session.execute(
        select(Reservation).where(Reservation.load_id == load.id)
        .order_by(Reservation.reserved_at)
    )).scalars().all()

    assert replacement is not None
    assert replacement.id != reservation.id
    assert len(history) == 2
    assert history[0].status == "expired"
    assert history[1].status == "reserved"


@pytest.mark.asyncio
async def test_hold_expiry_marks_past_pickup_load_expired(db_session, monkeypatch):
    monkeypatch.setattr(reservation_hold_service.settings, "reservation_hold_minutes", 30)
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    load, reservation = await create_reserved_load(db_session, pickup_delta_days=2)
    now = datetime.now(timezone.utc)
    load.pickup_date = now - timedelta(minutes=10)
    reservation.reserved_at = now - timedelta(minutes=40)
    await db_session.commit()

    expired = await expire_stale_reservations(db_session, now)

    await db_session.refresh(load)
    await db_session.refresh(reservation)
    assert expired == 1
    assert load.status == "expired"
    assert reservation.status == "expired"
    assert reservation.expired_at is not None
