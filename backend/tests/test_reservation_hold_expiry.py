from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

from app.models.load import Load
from app.models.reservation import Reservation
from app.models.sms import SmsLog
from app.services import sms_service
from app.services.reservation_hold_service import expire_stale_reservation_holds
from app.services.reservation_service import reserve_load

EAT = ZoneInfo("Africa/Kampala")


async def make_load(db_session, pickup_days=1):
    pickup = datetime.now(EAT) + timedelta(days=pickup_days)
    load = Load(
        origin="Gulu",
        origin_key="gulu",
        destination="Kampala",
        destination_key="kampala",
        cargo="maize",
        weight_tonnes=Decimal("10"),
        pickup_date=pickup,
        price=Decimal("45000"),
        currency="UGX",
        shipper_phone="+256700000001",
        shipper_sms_consent=True,
        status="open",
    )
    db_session.add(load)
    await db_session.commit()
    return load


@pytest.mark.asyncio
async def test_expired_hold_reopens_future_load_and_allows_new_reservation(db_session, monkeypatch):
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    load = await make_load(db_session)
    first = await reserve_load(db_session, load.id, "CA-hold-first", "+256700000002")
    assert first is not None
    assert first.hold_expires_at is not None

    expired_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    first.hold_expires_at = expired_at
    await db_session.commit()

    count = await expire_stale_reservation_holds(
        db_session,
        now=datetime.now(timezone.utc),
    )

    await db_session.refresh(load)
    await db_session.refresh(first)
    assert count == 1
    assert first.status == "expired"
    assert first.expired_at is not None
    assert load.status == "open"
    assert load.reserved_at is None

    second = await reserve_load(db_session, load.id, "CA-hold-second", "+256700000003")
    assert second is not None
    assert second.id != first.id
    assert second.status == "reserved"

    notices = (await db_session.execute(
        select(func.count()).select_from(SmsLog).where(
            SmsLog.idempotency_key.like(f"reservation-hold-expired:{first.id}:%")
        )
    )).scalar_one()
    assert notices == 2


@pytest.mark.asyncio
async def test_expired_hold_does_not_reopen_a_load_after_pickup_window(db_session, monkeypatch):
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    load = await make_load(db_session, pickup_days=-1)
    # Move pickup into the future briefly so the reservation can be created.
    load.pickup_date = datetime.now(EAT) + timedelta(minutes=5)
    await db_session.commit()

    first = await reserve_load(db_session, load.id, "CA-hold-past", "+256700000004")
    assert first is not None
    first.hold_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    load.pickup_date = datetime.now(EAT) - timedelta(minutes=1)
    await db_session.commit()

    count = await expire_stale_reservation_holds(db_session)

    await db_session.refresh(load)
    await db_session.refresh(first)
    assert count == 1
    assert first.status == "expired"
    assert load.status == "expired"
    assert load.reserved_at is None


@pytest.mark.asyncio
async def test_confirmed_reservation_is_not_expired_by_hold_maintenance(db_session, monkeypatch):
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    load = await make_load(db_session)
    reservation = await reserve_load(
        db_session, load.id, "CA-hold-confirmed", "+256700000005"
    )
    reservation.status = "confirmed"
    reservation.hold_expires_at = datetime.now(timezone.utc) - timedelta(days=1)
    load.status = "confirmed"
    await db_session.commit()

    count = await expire_stale_reservation_holds(db_session)

    await db_session.refresh(load)
    await db_session.refresh(reservation)
    assert count == 0
    assert reservation.status == "confirmed"
    assert load.status == "confirmed"
