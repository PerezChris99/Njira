import re
from datetime import datetime, timezone
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.matching_service import PLACE_ALIASES, normalize_place

class LoadCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    origin: str = Field(min_length=2, max_length=120)
    destination: str = Field(min_length=2, max_length=120)
    cargo: str = Field(min_length=2, max_length=160)
    weight_tonnes: Decimal = Field(gt=0, le=100)
    pickup_date: datetime
    price: Decimal = Field(gt=0, le=100000000000)
    currency: str = Field(default="UGX", min_length=3, max_length=3)
    shipper_phone: str = Field(min_length=9, max_length=20)
    shipper_name: str | None = Field(default=None, max_length=160)
    shipper_sms_consent: bool
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("origin", "destination")
    @classmethod
    def supported_market_town(cls, value: str) -> str:
        if normalize_place(value) not in PLACE_ALIASES.values():
            raise ValueError("This first release supports only the towns listed in Njira's corridor coverage.")
        return value.strip()

    @model_validator(mode="after")
    def distinct_route(self):
        if normalize_place(self.origin) == normalize_place(self.destination):
            raise ValueError("Origin and destination must be different towns.")
        return self

    @field_validator("cargo")
    @classmethod
    def nonblank_cargo(cls, value: str) -> str:
        if len(value) < 2:
            raise ValueError("Cargo description must contain at least two non-space characters.")
        return value

    @field_validator("shipper_name", "notes")
    @classmethod
    def optional_text_or_none(cls, value: str | None) -> str | None:
        return value or None

    @field_validator("shipper_phone")
    @classmethod
    def valid_phone(cls, value: str) -> str:
        cleaned = re.sub(r"[\s()-]", "", value)
        if not re.fullmatch(r"\+[1-9]\d{7,14}", cleaned):
            raise ValueError("Use an international E.164 phone number, e.g. +256...")
        return cleaned

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        value = value.upper()
        if not value.isascii() or not value.isalpha():
            raise ValueError("Currency must be a 3-letter ASCII code")
        return value

    @field_validator("pickup_date")
    @classmethod
    def aware_future_pickup(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Pickup date must include a timezone offset")
        if value.astimezone(timezone.utc) <= datetime.now(timezone.utc):
            raise ValueError("Pickup date must be in the future")
        return value

    @field_validator("shipper_sms_consent")
    @classmethod
    def consent_required(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("Shipper SMS consent is required for reservation notifications")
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
    shipper_name: str | None
    status: str
    notes: str | None
    created_at: datetime

class LoadPage(BaseModel):
    items: list[LoadRead]
    total: int
    limit: int
    offset: int
