from datetime import datetime
from decimal import Decimal
import re
from pydantic import BaseModel, ConfigDict, Field, field_validator

class LoadCreate(BaseModel):
    origin: str = Field(min_length=2, max_length=120)
    destination: str = Field(min_length=2, max_length=120)
    cargo: str = Field(min_length=2, max_length=160)
    weight_tonnes: Decimal = Field(gt=0, le=100)
    pickup_date: datetime
    price: Decimal = Field(gt=0, le=100000000000)
    currency: str = Field(default="UGX", min_length=3, max_length=3)
    shipper_phone: str = Field(min_length=8, max_length=20)
    shipper_name: str | None = Field(default=None, max_length=160)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("shipper_phone")
    @classmethod
    def valid_phone(cls, value: str) -> str:
        cleaned = re.sub(r"[\s()-]", "", value)
        if not re.fullmatch(r"\+?[1-9]\d{7,14}", cleaned):
            raise ValueError("Use an international phone number, e.g. +256...")
        return cleaned

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        value = value.upper()
        if not value.isalpha():
            raise ValueError("Currency must be a 3-letter code")
        return value

class LoadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    origin: str
    destination: str
    cargo: str
    weight_tonnes: Decimal
    pickup_date: datetime
    price: Decimal
    currency: str
    shipper_phone: str
    shipper_name: str | None
    status: str
    notes: str | None
    created_at: datetime

class LoadPage(BaseModel):
    items: list[LoadRead]
    total: int
    limit: int
    offset: int
