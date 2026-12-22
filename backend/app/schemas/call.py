from datetime import datetime
from pydantic import BaseModel, ConfigDict, field_serializer

class CallRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    call_sid: str
    caller_phone: str
    origin: str | None
    destination: str | None
    capacity_tonnes: float | None
    pickup_date: datetime | None
    matched_load_id: str | None
    outcome: str
    duration_ms: int | None
    created_at: datetime

    @field_serializer("caller_phone")
    def mask_caller_phone(self, value: str) -> str:
        if not value or value == "unknown" or len(value) < 5:
            return "Private caller"
        return f"•••• {value[-4:]}"


class CallPage(BaseModel):
    items: list[CallRead]
    total: int
    limit: int
    offset: int
