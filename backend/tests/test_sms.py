import pytest
from app.services.sms_service import enqueue_sms, retry_delay_seconds

@pytest.mark.asyncio
async def test_sms_outbox_idempotency_key_prevents_duplicate_rows(db_session):
    first = await enqueue_sms(db_session, "+256700000001", "Test", "same-key")
    second = await enqueue_sms(db_session, "+256700000001", "Test", "same-key")
    await db_session.commit()
    assert first.id == second.id

def test_sms_retry_backoff_is_bounded():
    assert retry_delay_seconds(1) == 15
    assert retry_delay_seconds(2) == 30
    assert retry_delay_seconds(3) == 60
    assert retry_delay_seconds(10) == 300
