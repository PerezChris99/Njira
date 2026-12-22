import pytest

from app.services.sms_service import should_apply_provider_status


@pytest.mark.parametrize(
    ("current", "incoming", "expected"),
    [
        ("pending", "queued", True),
        ("submitting", "queued", True),
        ("submitting", "sending", True),
        ("queued", "sending", True),
        ("sending", "queued", False),
        ("queued", "sent", True),
        ("sent", "delivered", True),
        ("delivered", "read", True),
        ("delivered", "queued", False),
        ("sent", "queued", False),
        ("delivered", "undelivered", False),
        ("queued", "undelivered", True),
        ("uncertain", "delivered", True),
        ("uncertain", "failed", True),
        ("pending", "unknown-provider-state", False),
    ],
)
def test_provider_status_callbacks_are_monotonic(current, incoming, expected):
    assert should_apply_provider_status(current, incoming) is expected
