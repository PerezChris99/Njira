import pytest
from app.services.sms_service import enqueue_sms

@pytest.mark.asyncio
async def test_sms_outbox_idempotency_key_prevents_duplicate_rows(db_session):
    first = await enqueue_sms(db_session, "+256700000001", "Test", "same-key")
    second = await enqueue_sms(db_session, "+256700000001", "Test", "same-key")
    await db_session.commit()
    assert first.id == second.id
