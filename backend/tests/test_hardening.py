import pytest
from pydantic import ValidationError
from app.schemas.load import LoadCreate

def test_load_schema_rejects_non_international_phone():
    with pytest.raises(ValidationError):
        LoadCreate(origin="Gulu", destination="Kampala", cargo="maize", weight_tonnes=12,
                   pickup_date="2027-01-24T08:00:00+03:00", price=45000, currency="UGX",
                   shipper_phone="not-a-phone")

def test_load_schema_rejects_capacity_over_one_hundred_tonnes():
    with pytest.raises(ValidationError):
        LoadCreate(origin="Gulu", destination="Kampala", cargo="maize", weight_tonnes=120,
                   pickup_date="2027-01-24T08:00:00+03:00", price=45000, currency="UGX",
                   shipper_phone="+256700000001")
