from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
import pytest
from sqlalchemy import func, select
from app.models.load import Load
from app.services import sms_service
from app.services.reservation_service import reserve_load

EAT = ZoneInfo("Africa/Kampala")

@pytest.mark.asyncio
async def test_load_can_only_be_reserved_once_and_replay_is_idempotent(db_session, monkeypatch):
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    pickup = (datetime.now(EAT) + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
    load = Load(origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
                cargo="maize", weight_tonnes=Decimal("10"), pickup_date=pickup, price=Decimal("45000"),
                currency="UGX", shipper_phone="+256700000001", shipper_sms_consent=True, status="open")
    db_session.add(load)
    await db_session.commit()
    first = await reserve_load(db_session, load.id, "CA-test-1", "+256700000002")
    replay = await reserve_load(db_session, load.id, "CA-test-1", "+256700000002")
    competitor = await reserve_load(db_session, load.id, "CA-test-2", "+256700000003")
    assert first is not None
    assert replay.id == first.id
    assert competitor is None
    assert load.status == "reserved"



@pytest.mark.asyncio
@pytest.mark.parametrize("opted_out_party", ["driver", "shipper"])
async def test_opted_out_participant_prevents_reservation_without_partial_writes(
    db_session, monkeypatch, opted_out_party
):
    from app.models.reservation import Reservation
    from app.models.sms import SmsLog
    from app.models.sms_opt_out import SmsOptOut
    from app.services.reservation_service import ReservationSmsConsentError

    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    pickup = (datetime.now(EAT) + timedelta(days=1)).replace(
        hour=8, minute=0, second=0, microsecond=0
    )
    load = Load(
        origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
        cargo="maize", weight_tonnes=Decimal("10"), pickup_date=pickup,
        price=Decimal("45000"), currency="UGX", shipper_phone="+256700000001",
        shipper_sms_consent=True, status="open",
    )
    db_session.add(load)
    opted_out_phone = "+256700000002" if opted_out_party == "driver" else "+256700000001"
    db_session.add(SmsOptOut(phone=opted_out_phone))
    await db_session.commit()

    with pytest.raises(ReservationSmsConsentError):
        await reserve_load(
            db_session, load.id, f"CA-optout-{opted_out_party}", "+256700000002"
        )

    await db_session.refresh(load)
    reservation_count = (await db_session.execute(
        select(func.count()).select_from(Reservation)
    )).scalar_one()
    sms_count = (await db_session.execute(
        select(func.count()).select_from(SmsLog)
    )).scalar_one()
    assert load.status == "open"
    assert reservation_count == 0
    assert sms_count == 0
