from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
import pytest
from app.models.load import Load
from app.services.matching_service import find_best_load, normalize_place

EAT = ZoneInfo("Africa/Kampala")

@pytest.mark.asyncio
async def test_matching_returns_highest_price_with_capacity_and_route(db_session):
    pickup = (datetime.now(EAT) + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
    db_session.add_all([
        Load(origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
             cargo="maize", weight_tonnes=Decimal("12"), pickup_date=pickup,
             price=Decimal("45000"), currency="UGX", shipper_phone="+256700000001", status="open"),
        Load(origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
             cargo="grain", weight_tonnes=Decimal("25"), pickup_date=pickup,
             price=Decimal("90000"), currency="UGX", shipper_phone="+256700000002", status="open"),
        Load(origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
             cargo="coffee", weight_tonnes=Decimal("10"), pickup_date=pickup,
             price=Decimal("40000"), currency="UGX", shipper_phone="+256700000003", status="open"),
    ])
    await db_session.commit()
    result = await find_best_load(db_session, "Gulu", "Kampala", 15, pickup)
    assert result is not None
    assert result.cargo == "maize"
    assert normalize_place(" GULU ") == "gulu"

@pytest.mark.asyncio
async def test_matching_excludes_declined_and_reserved_rows(db_session):
    pickup = (datetime.now(EAT) + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
    load = Load(origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
                cargo="maize", weight_tonnes=Decimal("10"), pickup_date=pickup, price=Decimal("100"),
                currency="UGX", shipper_phone="+256700000001", status="reserved")
    db_session.add(load)
    await db_session.commit()
    assert await find_best_load(db_session, "Gulu", "Kampala", 15, pickup) is None
