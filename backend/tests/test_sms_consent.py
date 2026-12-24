import pytest
from sqlalchemy import select

from app.models.alert import LoadAlert
from app.models.consent_event import ConsentEvent
from app.models.sms import SmsLog
from app.models.sms_opt_out import SmsOptOut
from app.services.sms_consent_service import apply_sms_keyword
from app.services.sms_service import _row_ready_for_submission, enqueue_sms


@pytest.mark.asyncio
async def test_stop_suppresses_future_sms_and_deactivates_alerts(db_session):
    phone = "+256700000010"
    provider_pending = SmsLog(
        to_phone=phone, body="provider-pending", idempotency_key="reservation:provider-pending",
        status="pending", twilio_sid="SM" + ("3" * 32),
    )
    db_session.add_all([
        provider_pending,
        LoadAlert(
            phone=phone, origin_key="gulu", destination_key="kampala",
            max_weight_tonnes=12, active=True,
        ),
        SmsLog(
            to_phone=phone, body="load alert", idempotency_key="load-alert:one",
            status="pending",
        ),
        SmsLog(
            to_phone=phone, body="reservation", idempotency_key="reservation:one",
            status="pending",
        ),
        SmsLog(
            to_phone=phone, body="in-flight", idempotency_key="reservation:in-flight",
            status="submitting",
        ),
        SmsLog(
            to_phone=phone, body="provider-sending", idempotency_key="reservation:provider-sending",
            status="sending", twilio_sid="SM" + ("2" * 32),
        ),
    ])
    await db_session.commit()

    stop_sid = "SM" + ("9" * 32)
    assert await apply_sms_keyword(db_session, phone, "STOP", stop_sid) == "opted_out"
    await db_session.commit()

    alert = (await db_session.execute(select(LoadAlert).where(LoadAlert.phone == phone))).scalar_one()
    assert alert.active is False
    opt_out = await db_session.get(SmsOptOut, phone)
    assert opt_out is not None
    revocations = (await db_session.execute(
        select(ConsentEvent).where(
            ConsentEvent.phone == phone,
            ConsentEvent.action == "revoked",
        )
    )).scalars().all()
    assert {row.purpose for row in revocations} == {"transactional_sms", "load_alerts"}
    messages = (await db_session.execute(select(SmsLog).where(SmsLog.to_phone == phone))).scalars().all()
    statuses = {row.idempotency_key: row.status for row in messages}
    assert statuses["load-alert:one"] == "cancelled"
    assert statuses["reservation:one"] == "cancelled"
    assert statuses["reservation:in-flight"] == "uncertain"
    assert statuses["reservation:provider-sending"] == "sending"
    await db_session.refresh(provider_pending)
    assert provider_pending.status == "pending"
    assert provider_pending.twilio_sid == "SM" + ("3" * 32)
    # START clears global suppression but must not revive a pre-STOP claimed row.
    assert await apply_sms_keyword(db_session, phone, "START", "SM" + ("8" * 32)) == "opted_in"
    await db_session.commit()
    in_flight = next(row for row in messages if row.idempotency_key == "reservation:in-flight")
    assert await _row_ready_for_submission(db_session, in_flight.id, phone) is False

    # Duplicate STOP webhooks are idempotent.
    assert await apply_sms_keyword(db_session, phone, "STOP", stop_sid) == "opted_out"
    await db_session.commit()
    repeated_revocations = (await db_session.execute(
        select(ConsentEvent).where(
            ConsentEvent.phone == phone,
            ConsentEvent.action == "revoked",
            ConsentEvent.source_ref == stop_sid,
        )
    )).scalars().all()
    assert len(repeated_revocations) == 2

    blocked = await enqueue_sms(db_session, phone, "future message", "future-key")
    assert blocked.status == "cancelled"


@pytest.mark.asyncio
async def test_start_clears_global_opt_out_but_does_not_reactivate_alerts(db_session):
    phone = "+256700000011"
    db_session.add(SmsOptOut(phone=phone))
    db_session.add(LoadAlert(
        phone=phone, origin_key="gulu", destination_key="kampala",
        max_weight_tonnes=12, active=False,
    ))
    await db_session.commit()

    assert await apply_sms_keyword(db_session, phone, "START") == "opted_in"
    await db_session.commit()

    assert await db_session.get(SmsOptOut, phone) is None
    restored = (await db_session.execute(
        select(ConsentEvent).where(
            ConsentEvent.phone == phone,
            ConsentEvent.action == "granted",
            ConsentEvent.channel == "sms",
        )
    )).scalars().all()
    assert len(restored) == 1
    assert restored[0].purpose == "transactional_sms"
    alert = (await db_session.execute(select(LoadAlert).where(LoadAlert.phone == phone))).scalar_one()
    assert alert.active is False
    allowed = await enqueue_sms(db_session, phone, "future message", "after-start")
    assert allowed.status == "pending"


@pytest.mark.asyncio
async def test_invalid_number_and_unknown_keywords_are_ignored(db_session):
    assert await apply_sms_keyword(db_session, "0700000001", "STOP") == "ignored"
    assert await apply_sms_keyword(db_session, "+256700000012", "HELLO") == "ignored"
    await db_session.commit()
    assert await db_session.get(SmsOptOut, "+256700000012") is None


@pytest.mark.asyncio
async def test_stop_does_not_relabel_provider_known_failed_message(db_session):
    phone = "+256700000013"
    row = SmsLog(
        to_phone=phone,
        body="already submitted",
        idempotency_key="provider-failed-before-stop",
        status="failed",
        twilio_sid="SM" + ("1" * 32),
        attempts=1,
    )
    db_session.add(row)
    await db_session.commit()

    assert await apply_sms_keyword(db_session, phone, "STOP") == "opted_out"
    await db_session.commit()

    await db_session.refresh(row)
    assert row.status == "failed"
    assert row.twilio_sid == "SM" + ("1" * 32)
