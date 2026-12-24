from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

from app.models.consent_event import ConsentEvent
from app.models.load import Load
from app.models.reservation import Reservation
from app.models.sms import SmsLog
from app.routes.loads import confirm_load
from app.schemas.load import LoadCreate
from app.services import sms_service
from app.services.load_service import cancel_load, create_load, list_loads
from app.services.reservation_service import reserve_load

EAT = ZoneInfo("Africa/Kampala")


def load_payload(**overrides):
    values = {
        "origin": "Gulu",
        "destination": "Kampala",
        "cargo": "maize",
        "weight_tonnes": Decimal("12"),
        "pickup_date": (datetime.now(EAT) + timedelta(days=2)).replace(
            hour=8, minute=0, second=0, microsecond=0
        ),
        "price": Decimal("45000"),
        "currency": "UGX",
        "shipper_phone": "+256700000001",
        "shipper_name": "Demo Shipper",
        "shipper_sms_consent": True,
    }
    values.update(overrides)
    return LoadCreate(**values)


@pytest.mark.asyncio
async def test_load_posting_is_idempotent_for_same_key_and_payload(db_session):
    payload = load_payload()
    first = await create_load(db_session, payload, "load-post:retry-0001")
    replay = await create_load(db_session, payload, "load-post:retry-0001")

    count = (await db_session.execute(select(func.count()).select_from(Load))).scalar_one()
    assert replay.id == first.id
    assert count == 1
    consent_count = (await db_session.execute(
        select(func.count()).select_from(ConsentEvent).where(
            ConsentEvent.source_ref == first.id,
            ConsentEvent.purpose == "transactional_sms",
            ConsentEvent.action == "granted",
        )
    )).scalar_one()
    assert consent_count == 1


@pytest.mark.asyncio
async def test_idempotency_key_cannot_be_reused_for_a_different_payload(db_session):
    first = await create_load(db_session, load_payload(), "load-post:retry-0002")

    with pytest.raises(HTTPException) as error:
        await create_load(
            db_session,
            load_payload(cargo="coffee"),
            "load-post:retry-0002",
        )

    assert error.value.status_code == 409
    assert (await db_session.get(Load, first.id)).cargo == "maize"


@pytest.mark.asyncio
async def test_cancelling_reserved_load_cancels_reservation_and_queues_notices(
    db_session, monkeypatch
):
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    load = await create_load(db_session, load_payload(), "load-post:retry-0003")

    reservation = await reserve_load(
        db_session, load.id, "CA-lifecycle-reservation", "+256700000002"
    )
    assert reservation is not None

    cancelled = await cancel_load(db_session, load.id, reason="Shipper requested cancellation.")
    await cancel_load(db_session, load.id, reason="Repeated cancellation request.")  # replay must not duplicate the notices

    stored_load = await db_session.get(Load, load.id)
    stored_reservation = await db_session.get(Reservation, reservation.id)
    messages = (await db_session.execute(
        select(SmsLog).where(
            SmsLog.idempotency_key.like(f"load-cancel:{load.id}:%")
        )
    )).scalars().all()

    assert cancelled.status == "cancelled"
    assert stored_load.status == "cancelled"
    assert stored_reservation.status == "cancelled"
    assert len(messages) == 2
    assert {row.to_phone for row in messages} == {"+256700000001", "+256700000002"}


@pytest.mark.asyncio
async def test_cancelling_open_load_is_idempotent_and_sends_no_sms(db_session):
    load = await create_load(db_session, load_payload(), "load-post:retry-0004")

    await cancel_load(db_session, load.id, reason="Load posting withdrawn.")
    await cancel_load(db_session, load.id, reason="Repeated cancellation request.")

    count = (await db_session.execute(select(func.count()).select_from(SmsLog))).scalar_one()
    stored = await db_session.get(Load, load.id)
    assert stored.status == "cancelled"
    assert count == 0



@pytest.mark.asyncio
async def test_open_listing_is_marked_expired_after_pickup_time(db_session):
    expired = Load(
        origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
        cargo="expired cargo", weight_tonnes=Decimal("10"),
        pickup_date=datetime.now(timezone.utc) - timedelta(days=1),
        price=Decimal("1000"), currency="UGX", shipper_phone="+256700000001",
        shipper_sms_consent=True, status="open",
    )
    db_session.add(expired)
    await db_session.commit()

    rows, total = await list_loads(db_session, status="expired")

    assert total == 1
    assert rows[0].id == expired.id
    assert rows[0].status == "expired"


@pytest.mark.asyncio
async def test_expired_listing_cannot_be_reserved(db_session, monkeypatch):
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    expired = Load(
        origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
        cargo="expired cargo", weight_tonnes=Decimal("10"),
        pickup_date=datetime.now(timezone.utc) - timedelta(days=1),
        price=Decimal("1000"), currency="UGX", shipper_phone="+256700000001",
        shipper_sms_consent=True, status="open",
    )
    db_session.add(expired)
    await db_session.commit()

    reservation = await reserve_load(
        db_session, expired.id, "CA-expired-booking", "+256700000002"
    )

    assert reservation is None
    assert expired.status == "open"



@pytest.mark.asyncio
async def test_operator_confirmation_updates_load_and_reservation_atomically(
    db_session, monkeypatch
):
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    load = await create_load(db_session, load_payload(), "load-post:confirm-0001")
    reservation = await reserve_load(
        db_session, load.id, "CA-operator-confirm-0001", "+256700000002"
    )
    assert reservation is not None

    confirmed = await confirm_load(load.id, db_session)
    replayed = await confirm_load(load.id, db_session)

    stored_load = await db_session.get(Load, load.id)
    stored_reservation = await db_session.get(Reservation, reservation.id)
    assert confirmed.status == "confirmed"
    assert replayed.status == "confirmed"
    assert stored_load.status == "confirmed"
    assert stored_reservation.status == "confirmed"
    assert stored_reservation.confirmed_at is not None


@pytest.mark.asyncio
async def test_operator_cannot_confirm_open_or_expired_reservation(db_session):
    open_load = await create_load(db_session, load_payload(), "load-post:confirm-0002")

    with pytest.raises(HTTPException) as error:
        await confirm_load(open_load.id, db_session)
    assert error.value.status_code == 409

    expired = Load(
        origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
        cargo="expired cargo", weight_tonnes=Decimal("10"),
        pickup_date=datetime.now(timezone.utc) - timedelta(days=1),
        price=Decimal("1000"), currency="UGX", shipper_phone="+256700000001",
        shipper_sms_consent=True, status="reserved",
    )
    db_session.add(expired)
    # Flush the load first so the reservation is constructed with its real FK.
    await db_session.flush()
    expired_reservation = Reservation(
        load_id=expired.id,
        call_sid="CA-expired-confirm",
        driver_phone="+256700000002",
        reserved_at=datetime.now(timezone.utc),
        status="reserved",
    )
    db_session.add(expired_reservation)
    await db_session.commit()

    with pytest.raises(HTTPException) as expired_error:
        await confirm_load(expired.id, db_session)
    assert expired_error.value.status_code == 409
