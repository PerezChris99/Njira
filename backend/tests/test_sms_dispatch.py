import pytest
from sqlalchemy import select

from app.models.sms import SmsLog
from app.services import sms_service
from app.services.sms_service import dispatch_pending_sms


class FakeResponse:
    status_code = 201
    text = ""

    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeAsyncClient:
    def __init__(self, *args, response_payload=None, **kwargs):
        self.response_payload = response_payload or {
            "sid": "SM" + ("a" * 32),
            "status": "queued",
        }
        self.calls = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def post(self, *args, **kwargs):
        self.calls += 1
        return FakeResponse(self.response_payload)


@pytest.mark.asyncio
async def test_unknown_twilio_status_retains_sid_and_moves_message_to_uncertain(
    db_session, monkeypatch
):
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "AC" + ("a" * 32))
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "t" * 32)
    monkeypatch.setattr(sms_service.settings, "twilio_phone_number", "+256700000001")
    monkeypatch.setattr(sms_service.settings, "twilio_messaging_service_sid", "")
    client = FakeAsyncClient(response_payload={
        "sid": "SM" + ("b" * 32),
        "status": "future-provider-state",
    })
    monkeypatch.setattr(sms_service.httpx, "AsyncClient", lambda *a, **kw: client)

    row = SmsLog(
        idempotency_key="sms-unknown-status-001",
        to_phone="+256700000002",
        body="test",
        status="pending",
    )
    db_session.add(row)
    await db_session.commit()

    await dispatch_pending_sms(db_session, limit=1)

    stored = await db_session.get(SmsLog, row.id)
    assert client.calls == 1
    assert stored.twilio_sid == "SM" + ("b" * 32)
    assert stored.status == "uncertain"
    assert "stored SID" in stored.last_error


@pytest.mark.asyncio
async def test_provider_failed_message_with_sid_is_never_submitted_again(db_session, monkeypatch):
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "AC" + ("a" * 32))
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "t" * 32)
    monkeypatch.setattr(sms_service.settings, "twilio_phone_number", "+256700000001")
    monkeypatch.setattr(sms_service.settings, "twilio_messaging_service_sid", "")

    client = FakeAsyncClient()
    monkeypatch.setattr(sms_service.httpx, "AsyncClient", lambda *a, **kw: client)

    row = SmsLog(
        idempotency_key="sms-provider-failed-001",
        to_phone="+256700000002",
        body="test",
        status="failed",
        attempts=1,
        twilio_sid="SM" + ("c" * 32),
    )
    db_session.add(row)
    await db_session.commit()

    attempted = await dispatch_pending_sms(db_session, limit=1)

    assert attempted == 0
    assert client.calls == 0
    stored = await db_session.get(SmsLog, row.id)
    assert stored.status == "failed"
    assert stored.twilio_sid == "SM" + ("c" * 32)


@pytest.mark.asyncio
async def test_pending_message_with_provider_sid_is_never_submitted_again(db_session, monkeypatch):
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "AC" + ("a" * 32))
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "t" * 32)
    monkeypatch.setattr(sms_service.settings, "twilio_phone_number", "+256700000001")
    monkeypatch.setattr(sms_service.settings, "twilio_messaging_service_sid", "")

    client = FakeAsyncClient()
    monkeypatch.setattr(sms_service.httpx, "AsyncClient", lambda *a, **kw: client)

    row = SmsLog(
        idempotency_key="sms-provider-pending-with-sid-001",
        to_phone="+256700000005",
        body="test",
        status="pending",
        attempts=1,
        twilio_sid="SM" + ("f" * 32),
    )
    db_session.add(row)
    await db_session.commit()

    attempted = await dispatch_pending_sms(db_session, limit=1)

    assert attempted == 0
    assert client.calls == 0
    stored = await db_session.get(SmsLog, row.id)
    assert stored.status == "pending"
    assert stored.twilio_sid == "SM" + ("f" * 32)
