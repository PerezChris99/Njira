from datetime import datetime, timedelta, timezone

import pytest

from app.models.call import Call
from app.models.reservation import Reservation
from app.models.sms import SmsLog
from app.services.operations_service import get_operations_health


@pytest.mark.asyncio
async def test_operations_health_reports_sms_and_long_running_call_exceptions(db_session):
    old = datetime.now(timezone.utc) - timedelta(minutes=20)
    db_session.add_all([
        SmsLog(
            to_phone="+256700000001",
            body="ambiguous",
            idempotency_key="operations-uncertain-sms",
            status="uncertain",
        ),
        SmsLog(
            to_phone="+256700000002",
            body="pending",
            idempotency_key="operations-pending-sms",
            status="pending",
            created_at=old,
        ),
        Call(
            call_sid="CA-operations-long-call",
            caller_phone="+256700000003",
            outcome="in_progress",
            created_at=old,
        ),
    ])
    await db_session.commit()

    health = await get_operations_health(db_session)

    assert health["status"] == "critical"
    assert health["metrics"]["uncertain_sms"] == 1
    assert health["metrics"]["pending_sms_over_five_minutes"] == 1
    assert health["metrics"]["calls_over_ten_minutes"] == 1
    assert {item["code"] for item in health["alerts"]} >= {
        "sms_uncertain",
        "sms_queue_backlog",
        "long_running_calls",
    }


@pytest.mark.asyncio
async def test_operations_health_is_healthy_when_no_exceptions_exist(db_session):
    health = await get_operations_health(db_session)

    assert health["status"] == "healthy"
    assert health["alerts"] == []
