from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
import pytest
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
