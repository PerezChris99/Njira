from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.sms_consent_service import is_e164


class PrivacyRequestCreate(BaseModel):
    subject_phone: str = Field(min_length=9, max_length=20)
    request_type: Literal["access", "erasure", "correction", "objection"]
    channel: Literal["web", "voice", "sms", "operator", "email"] = "operator"
    requester_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("subject_phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        cleaned = value.strip()
        if not is_e164(cleaned):
            raise ValueError("Use a valid E.164 phone number.")
        return cleaned

    @field_validator("requester_notes")
    @classmethod
    def clean_notes(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class PrivacyIdentityVerificationRequest(BaseModel):
    verification_method: Literal[
        "government_id", "verified_callback", "in_person", "known_contact", "other"
    ]
    evidence_reference: str = Field(min_length=3, max_length=128)

    @field_validator("evidence_reference")
    @classmethod
    def clean_reference(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Evidence reference must contain at least three characters.")
        return value


class PrivacyRequestUpdate(BaseModel):
    status: Literal["in_review", "fulfilled", "rejected"]
    decision_notes: str = Field(min_length=5, max_length=2000)

    @field_validator("decision_notes")
    @classmethod
    def clean_decision(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 5:
            raise ValueError("Decision notes must contain at least five non-space characters.")
        return value


class PrivacyRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    subject_phone: str | None
    request_type: str
    status: str
    channel: str
    requester_notes: str | None
    decision_notes: str | None
    received_by_operator_id: str | None
    identity_verified_at: datetime | None
    identity_verification_method: str | None
    identity_verification_reference: str | None
    identity_verified_by_operator_id: str | None
    completed_at: datetime | None
    suppression_record_retained: bool
    created_at: datetime
