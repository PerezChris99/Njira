from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
from sqlalchemy import func, select
from app.models.alert import LoadAlert
from app.models.call import Call
from app.models.consent_event import ConsentEvent
from app.models.sms import SmsLog
from app.schemas.load import LoadCreate
from app.schemas.session import SessionState
from app.services.agent_service import process_utterance
from app.services.load_service import create_load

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
    alert = (await db_session.execute(select(LoadAlert))).scalar_one()
    assert alert.pickup_date == state.pickup_date.date()
    assert alert.expires_at.date() == (state.pickup_date + timedelta(days=1)).date()
    voice_evidence = (await db_session.execute(
        select(ConsentEvent).where(
            ConsentEvent.source_ref == call_sid,
            ConsentEvent.purpose == "load_alerts",
            ConsentEvent.action == "granted",
        )
    )).scalars().all()
    assert len(voice_evidence) == 1
    assert voice_evidence[0].channel == "voice"
    assert "text this number" in voice_evidence[0].wording.lower()

    # A repeated affirmative for the same subscription must reuse the active row.
    state.alert_opt_in_pending = True
    repeated_reply = await process_utterance(db_session, state, "Yes")
    repeated_count = (await db_session.execute(
        select(func.count()).select_from(LoadAlert).where(LoadAlert.active.is_(True))
    )).scalar_one()
    assert "will send a text" in repeated_reply.lower()
    assert repeated_count == 1
    repeated_voice_evidence = (await db_session.execute(
        select(ConsentEvent).where(
            ConsentEvent.source_ref == call_sid,
            ConsentEvent.purpose == "load_alerts",
            ConsentEvent.action == "granted",
        )
    )).scalars().all()
    assert len(repeated_voice_evidence) == 1

    async def post_for(pickup_date, cargo):
        payload = LoadCreate(
            origin="Gulu", destination="Kampala", cargo=cargo, weight_tonnes=10,
            pickup_date=pickup_date, price=1000, currency="UGX",
            shipper_phone="+256700000003", shipper_sms_consent=True,
        )
        return await create_load(db_session, payload)

    wrong_day = state.pickup_date.replace(hour=8) + timedelta(days=1)
    await post_for(wrong_day, "wrong-day-cargo")
    assert (await db_session.execute(select(func.count()).select_from(SmsLog))).scalar_one() == 0

    exact_day = state.pickup_date.replace(hour=8)
    await post_for(exact_day, "exact-day-cargo")
    assert (await db_session.execute(select(func.count()).select_from(SmsLog))).scalar_one() == 1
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
