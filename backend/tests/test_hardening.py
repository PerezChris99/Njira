from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.schemas.call import CallRead
from app.schemas.load import LoadCreate, LoadRead


def payload(**overrides):
    values = {
        "origin": "Gulu",
        "destination": "Kampala",
        "cargo": "maize",
        "weight_tonnes": 12,
        "pickup_date": "2027-01-24T08:00:00+03:00",
        "price": 45000,
        "currency": "UGX",
        "shipper_phone": "+256700000001",
        "shipper_sms_consent": True,
    }
    values.update(overrides)
    return values


def test_load_schema_rejects_non_international_phone():
    with pytest.raises(ValidationError):
        LoadCreate(**payload(shipper_phone="0700000001"))


def test_load_schema_rejects_capacity_over_one_hundred_tonnes():
    with pytest.raises(ValidationError):
        LoadCreate(**payload(weight_tonnes=120))


def test_load_schema_requires_timezone_aware_pickup():
    with pytest.raises(ValidationError):
        LoadCreate(**payload(pickup_date="2027-01-24T08:00:00"))


def test_load_schema_requires_shipper_sms_consent():
    with pytest.raises(ValidationError):
        LoadCreate(**payload(shipper_sms_consent=False))


def test_currency_validation_rejects_non_ascii_codes():
    with pytest.raises(ValidationError):
        LoadCreate(**payload(currency="UＧX"))


def test_call_response_masks_caller_phone_at_the_api_boundary():
    call = CallRead.model_validate(
        SimpleNamespace(
            id="call-id",
            call_sid="CA" + "a" * 32,
            caller_phone="+256700000001",
            origin="gulu",
            destination="kampala",
            capacity_tonnes=10,
            pickup_date=None,
            matched_load_id=None,
            outcome="completed",
            duration_ms=1000,
            created_at=datetime.now(timezone.utc),
        )
    )
    assert call.model_dump()["caller_phone"] == "•••• 0001"


def test_load_read_does_not_serialize_shipper_phone_or_consent_detail():
    assert "shipper_phone" not in LoadRead.model_fields
    assert "shipper_sms_consent" not in LoadRead.model_fields


def test_load_schema_rejects_same_origin_and_destination():
    with pytest.raises(ValidationError):
        LoadCreate(**payload(destination="GULU"))


def test_load_schema_rejects_blank_cargo_after_whitespace_normalization():
    with pytest.raises(ValidationError):
        LoadCreate(**payload(cargo="   "))


def test_load_schema_normalizes_user_supplied_text():
    load = LoadCreate(**payload(cargo="  maize  ", shipper_name="  Shipper  "))
    assert load.cargo == "maize"
    assert load.shipper_name == "Shipper"
