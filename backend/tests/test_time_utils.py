from datetime import datetime, timezone

from app.time_utils import as_utc


def test_naive_database_timestamp_is_interpreted_as_utc():
    value = datetime(2026, 12, 22, 9, 30)
    normalized = as_utc(value)

    assert normalized.tzinfo is timezone.utc
    assert normalized == datetime(2026, 12, 22, 9, 30, tzinfo=timezone.utc)


def test_aware_database_timestamp_is_converted_to_utc():
    from datetime import timedelta

    value = datetime(2026, 12, 22, 12, 30, tzinfo=timezone(timedelta(hours=3)))

    assert as_utc(value) == datetime(2026, 12, 22, 9, 30, tzinfo=timezone.utc)
