from datetime import datetime, timezone
from pydantic import BaseModel, Field

class SessionState(BaseModel):
    call_sid: str
    caller_phone: str
    origin: str | None = None
    destination: str | None = None
    capacity_tonnes: float | None = None
    pickup_date: datetime | None = None
    selected_load_id: str | None = None
    confirmed: bool = False
    offered_load_ids: list[str] = Field(default_factory=list)
    # Replay cache retains only a SHA-256 fingerprint and the service response,
    # never the raw caller utterance.
    processed_turns: list[dict[str, str]] = Field(default_factory=list)
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    last_activity_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    alert_registered: bool = False
    alert_opt_in_pending: bool = False

    def touch(self) -> None:
        self.last_activity_at = datetime.now(timezone.utc)
