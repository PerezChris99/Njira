from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ReservationReasonRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 5:
            raise ValueError("Reason must contain at least five non-space characters.")
        return value


class ReservationResolutionRequest(BaseModel):
    outcome: Literal["completed", "cancelled"]
    reason: str = Field(min_length=10, max_length=1000)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 10:
            raise ValueError("Resolution must contain at least ten non-space characters.")
        return value


class LoadCancellationRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 5:
            raise ValueError("Cancellation reason must contain at least five non-space characters.")
        return value
