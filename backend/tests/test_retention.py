from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.models.audit_event import AuditEvent
from app.models.call import Call
from app.models.sms import SmsLog
from app.services import retention_service
from app.services.retention_service import apply_retention


@pytest.mark.asyncio
async def test_retention_purges_only_old_terminal_call_and_sms_rows(db_session, monkeypatch):
    monkeypatch.setattr(retention_service.settings, "call_retention_days", 30)
    monkeypatch.setattr(retention_service.settings, "sms_retention_days", 30)
    old = datetime.now(timezone.utc) - timedelta(days=45)

    old_terminal_call = Call(
        call_sid="CA-retention-terminal",
        caller_phone="+256700000001",
        outcome="completed",
        created_at=old,
    )
    old_active_call = Call(
        call_sid="CA-retention-active",
        caller_phone="+256700000002",
        outcome="in_progress",
        created_at=old,
    )
    old_delivered_sms = SmsLog(
        to_phone="+256700000003",
        body="old delivered",
        idempotency_key="retention-delivered",
        status="delivered",
        created_at=old,
    )
    old_uncertain_sms = SmsLog(
        to_phone="+256700000004",
        body="old uncertain",
        idempotency_key="retention-uncertain",
        status="uncertain",
        created_at=old,
    )
    retryable_failed_sms = SmsLog(
        to_phone="+256700000006",
        body="retryable local failure",
        idempotency_key="retention-local-failed",
        status="failed",
        attempts=1,
        twilio_sid=None,
        created_at=old,
    )
    provider_failed_sms = SmsLog(
        to_phone="+256700000007",
        body="provider rejected",
        idempotency_key="retention-provider-failed",
        status="failed",
        attempts=1,
        twilio_sid="SM" + ("7" * 32),
        created_at=old,
    )
    db_session.add_all([
        old_terminal_call, old_active_call, old_delivered_sms, old_uncertain_sms,
        retryable_failed_sms, provider_failed_sms,
    ])
    await db_session.commit()

    counts = await apply_retention(db_session)

    assert counts == {"calls_deleted": 1, "sms_deleted": 2}
    assert await db_session.get(Call, old_terminal_call.id) is None
    assert await db_session.get(Call, old_active_call.id) is not None
    assert await db_session.get(SmsLog, old_delivered_sms.id) is None
    assert await db_session.get(SmsLog, old_uncertain_sms.id) is not None
    assert await db_session.get(SmsLog, retryable_failed_sms.id) is not None
    assert await db_session.get(SmsLog, provider_failed_sms.id) is None

    audit = (await db_session.execute(
        select(AuditEvent).where(AuditEvent.action == "privacy.retention.purged")
    )).scalar_one()
    assert audit.details["calls_deleted"] == 1
    assert audit.details["sms_deleted"] == 2


@pytest.mark.asyncio
async def test_zero_retention_configuration_does_not_delete_or_write_audit(
    db_session, monkeypatch
):
    monkeypatch.setattr(retention_service.settings, "call_retention_days", 0)
    monkeypatch.setattr(retention_service.settings, "sms_retention_days", 0)
    old = datetime.now(timezone.utc) - timedelta(days=100)

    call = Call(
        call_sid="CA-retention-disabled",
        caller_phone="+256700000005",
        outcome="completed",
        created_at=old,
    )
    db_session.add(call)
    await db_session.commit()

    counts = await apply_retention(db_session)

    assert counts == {"calls_deleted": 0, "sms_deleted": 0}
    assert await db_session.get(Call, call.id) is not None
    audits = (await db_session.execute(
        select(AuditEvent).where(AuditEvent.action == "privacy.retention.purged")
    )).scalars().all()
    assert audits == []
