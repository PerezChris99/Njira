from datetime import datetime
from pydantic import BaseModel, ConfigDict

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

class CallPage(BaseModel):
    items: list[CallRead]
    total: int
    limit: int
    offset: int
