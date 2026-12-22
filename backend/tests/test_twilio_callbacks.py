import pytest

from app.routes.twilio_callbacks import duration_ms_from_form


@pytest.mark.parametrize(
    ("form", "expected"),
    [
        ({"SessionDuration": "17", "CallDuration": "21"}, 17_000),
        ({"CallDuration": "9"}, 9_000),
        ({"SessionDuration": "0"}, 0),
        ({"SessionDuration": "invalid", "CallDuration": "12"}, None),
        ({"SessionDuration": "-1"}, None),
        ({}, None),
    ],
)
def test_twilio_completion_duration_is_normalized_to_milliseconds(form, expected):
    assert duration_ms_from_form(form) == expected
