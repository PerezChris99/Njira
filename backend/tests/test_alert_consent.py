from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
import pytest
from sqlalchemy import func, select
from app.models.call import Call
from app.models.load import Load
from app.models.alert import LoadAlert
from app.schemas.session import SessionState
from app.services.agent_service import process_utterance

EAT = ZoneInfo("Africa/Kampala")

@pytest.mark.asyncio
async def test_no_match_requires_explicit_sms_opt_in(db_session):
    call_sid = "CA-alert-consent-1"
    db_session.add(Call(call_sid=call_sid, caller_phone="+256700000001", outcome="in_progress"))
    await db_session.commit()
    state = SessionState(
        call_sid=call_sid,
        caller_phone="+256700000001",
        origin="gulu",
        destination="kampala",
        capacity_tonnes=12,
        pickup_date=(datetime.now(EAT) + timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0),
    )
    first_reply = await process_utterance(db_session, state, "I need a load")
    count_before = (await db_session.execute(select(func.count()).select_from(LoadAlert))).scalar_one()
    assert "say yes or no" in first_reply.lower()
    assert state.alert_opt_in_pending is True
    assert count_before == 0

    accepted_reply = await process_utterance(db_session, state, "Yes")
    count_after = (await db_session.execute(select(func.count()).select_from(LoadAlert))).scalar_one()
    assert "will send a text" in accepted_reply.lower()
    assert count_after == 1
    assert state.alert_registered is True

@pytest.mark.asyncio
async def test_driver_declining_sms_alert_is_not_enrolled(db_session):
    call_sid = "CA-alert-consent-2"
    db_session.add(Call(call_sid=call_sid, caller_phone="+256700000002", outcome="in_progress"))
    await db_session.commit()
    state = SessionState(
        call_sid=call_sid,
        caller_phone="+256700000002",
        origin="gulu",
        destination="kampala",
        capacity_tonnes=12,
        pickup_date=(datetime.now(EAT) + timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0),
        alert_opt_in_pending=True,
    )
    reply = await process_utterance(db_session, state, "No")
    count = (await db_session.execute(select(func.count()).select_from(LoadAlert))).scalar_one()
    assert "will not send" in reply.lower()
    assert count == 0
