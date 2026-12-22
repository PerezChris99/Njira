"""Opt-in concurrency verification against a migrated PostgreSQL test database."""
import asyncio
import os
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.models.load import Load
from app.models.reservation import Reservation
from app.models.sms import SmsLog
from app.services.reservation_service import reserve_load

DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(
    not DATABASE_URL.startswith("postgresql+asyncpg://"),
    reason="Set TEST_DATABASE_URL to an isolated, migrated PostgreSQL test database.",
)
EAT = ZoneInfo("Africa/Kampala")

@pytest.mark.asyncio
async def test_two_independent_sessions_cannot_reserve_one_load_twice(monkeypatch):
    from app.services import sms_service
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    engine = create_async_engine(DATABASE_URL, pool_size=5, max_overflow=0)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    load_id = None
    reservation_id = None
    try:
        async with factory() as setup:
            load = Load(
                origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
                cargo=f"concurrency-test-{uuid4().hex[:8]}", weight_tonnes=Decimal("10"),
                pickup_date=(datetime.now(EAT) + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0),
                price=Decimal("1000"), currency="UGX", shipper_phone="+256700000001",
                shipper_sms_consent=True, status="open",
            )
            setup.add(load)
            await setup.commit()
            load_id = load.id

        barrier = asyncio.Barrier(2)
        async def reserve(call_sid: str, phone: str):
            async with factory() as session:
                await barrier.wait()
                return await reserve_load(session, load_id, call_sid, phone)

        first, second = await asyncio.gather(
            reserve(f"CA-{uuid4().hex}", "+256700000002"),
            reserve(f"CA-{uuid4().hex}", "+256700000003"),
        )
        winners = [item for item in (first, second) if item is not None]
        assert len(winners) == 1
        reservation_id = winners[0].id

        async with factory() as verify:
            count = (await verify.execute(
                select(func.count()).select_from(Reservation).where(Reservation.load_id == load_id)
            )).scalar_one()
            stored = await verify.get(Load, load_id)
            assert count == 1
            assert stored.status == "reserved"
    finally:
        if load_id:
            async with factory() as cleanup:
                if reservation_id:
                    await cleanup.execute(
                        SmsLog.__table__.delete().where(
                            SmsLog.idempotency_key.like(f"reservation:{reservation_id}:%")
                        )
                    )
                await cleanup.execute(Reservation.__table__.delete().where(Reservation.load_id == load_id))
                await cleanup.execute(Load.__table__.delete().where(Load.id == load_id))
                await cleanup.commit()
        await engine.dispose()



@pytest.mark.asyncio
async def test_concurrent_replay_of_same_call_returns_one_reservation_and_two_sms(monkeypatch):
    from app.services import sms_service
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "")
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "")
    engine = create_async_engine(DATABASE_URL, pool_size=5, max_overflow=0)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    load_id = None
    reservation_id = None
    try:
        async with factory() as setup:
            load = Load(
                origin="Gulu", origin_key="gulu", destination="Kampala", destination_key="kampala",
                cargo=f"same-call-replay-{uuid4().hex[:8]}", weight_tonnes=Decimal("10"),
                pickup_date=(datetime.now(EAT) + timedelta(days=1)).replace(
                    hour=8, minute=0, second=0, microsecond=0
                ),
                price=Decimal("1000"), currency="UGX", shipper_phone="+256700000001",
                shipper_sms_consent=True, status="open",
            )
            setup.add(load)
            await setup.commit()
            load_id = load.id

        call_sid = f"CA-{uuid4().hex}"
        barrier = asyncio.Barrier(2)

        async def reserve_replay():
            async with factory() as session:
                await barrier.wait()
                return await reserve_load(session, load_id, call_sid, "+256700000002")

        first, second = await asyncio.gather(reserve_replay(), reserve_replay())
        assert first is not None
        assert second is not None
        assert first.id == second.id
        reservation_id = first.id

        async with factory() as verify:
            reservation_count = (await verify.execute(
                select(func.count()).select_from(Reservation).where(
                    Reservation.load_id == load_id
                )
            )).scalar_one()
            sms_count = (await verify.execute(
                select(func.count()).select_from(SmsLog).where(
                    SmsLog.idempotency_key.like(f"reservation:{reservation_id}:%")
                )
            )).scalar_one()
            assert reservation_count == 1
            assert sms_count == 2
    finally:
        if load_id:
            async with factory() as cleanup:
                if reservation_id:
                    await cleanup.execute(
                        SmsLog.__table__.delete().where(
                            SmsLog.idempotency_key.like(f"reservation:{reservation_id}:%")
                        )
                    )
                await cleanup.execute(Reservation.__table__.delete().where(Reservation.load_id == load_id))
                await cleanup.execute(Load.__table__.delete().where(Load.id == load_id))
                await cleanup.commit()
        await engine.dispose()
