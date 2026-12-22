import pytest
from fastapi import HTTPException

from app.models.sms import SmsLog
from app.services import sms_service
from app.services.sms_service import reconcile_sms


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeClient:
    def __init__(self, *args, payload=None, **kwargs):
        self.payload = payload
        self.requested_url = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def get(self, url, **kwargs):
        self.requested_url = url
        return FakeResponse(self.payload)


@pytest.mark.asyncio
async def test_reconcile_updates_uncertain_row_from_twilio_without_resubmitting(
    db_session, monkeypatch
):
    sid = "SM" + ("d" * 32)
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "AC" + ("a" * 32))
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "t" * 32)
    client = FakeClient(payload={"sid": sid, "status": "delivered", "error_code": None})
    monkeypatch.setattr(sms_service.httpx, "AsyncClient", lambda *a, **kw: client)

    row = SmsLog(
        idempotency_key="sms-reconcile-001",
        to_phone="+256700000002",
        body="test",
        twilio_sid=sid,
        status="uncertain",
        attempts=1,
    )
    db_session.add(row)
    await db_session.commit()

    reconciled = await reconcile_sms(db_session, row.id)

    assert client.requested_url.endswith(f"/Messages/{sid}.json")
    assert reconciled.status == "delivered"
    assert reconciled.twilio_sid == sid
    assert reconciled.sent_at is not None


@pytest.mark.asyncio
async def test_reconcile_never_regresses_a_delivered_message(db_session, monkeypatch):
    sid = "SM" + ("e" * 32)
    monkeypatch.setattr(sms_service.settings, "twilio_account_sid", "AC" + ("a" * 32))
    monkeypatch.setattr(sms_service.settings, "twilio_auth_token", "t" * 32)
    client = FakeClient(payload={"sid": sid, "status": "queued"})
    monkeypatch.setattr(sms_service.httpx, "AsyncClient", lambda *a, **kw: client)

    row = SmsLog(
        idempotency_key="sms-reconcile-002",
        to_phone="+256700000003",
        body="test",
        twilio_sid=sid,
        status="delivered",
        attempts=1,
    )
    db_session.add(row)
    await db_session.commit()

    reconciled = await reconcile_sms(db_session, row.id)

    assert reconciled.status == "delivered"


@pytest.mark.asyncio
async def test_reconcile_without_provider_sid_returns_conflict(db_session, monkeypatch):
    row = SmsLog(
        idempotency_key="sms-reconcile-003",
        to_phone="+256700000004",
        body="test",
        status="uncertain",
        attempts=1,
    )
    db_session.add(row)
    await db_session.commit()

    with pytest.raises(HTTPException) as error:
        await reconcile_sms(db_session, row.id)

    assert error.value.status_code == 409
