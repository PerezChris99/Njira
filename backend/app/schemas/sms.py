from datetime import datetime
from pydantic import BaseModel, ConfigDict

class SmsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    twilio_sid: str | None
    status: str
    attempts: int
    created_at: datetime
    last_attempt_at: datetime | None
    sent_at: datetime | None

class SmsPage(BaseModel):
    items: list[SmsRead]
    total: int
    limit: int
    offset: int
