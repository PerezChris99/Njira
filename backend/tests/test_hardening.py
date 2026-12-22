import pytest
from pydantic import ValidationError
from app.schemas.load import LoadCreate

def payload(**overrides):
    values = {
        "origin":"Gulu", "destination":"Kampala", "cargo":"maize", "weight_tonnes":12,
        "pickup_date":"2027-01-24T08:00:00+03:00", "price":45000, "currency":"UGX",
        "shipper_phone":"+256700000001", "shipper_sms_consent":True,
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
