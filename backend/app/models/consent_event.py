from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, utcnow


class ConsentEvent(IdMixin, CreatedAtMixin, Base):
    """Append-only evidence of a consent grant or withdrawal."""

    __tablename__ = "consent_events"
    __table_args__ = (
        Index("ix_consent_phone_purpose_time", "phone", "purpose", "occurred_at"),
        CheckConstraint(
            "purpose IN ('transactional_sms','load_alerts')",
            name="ck_consent_events_purpose",
        ),
        CheckConstraint("action IN ('granted','revoked')", name="ck_consent_events_action"),
        CheckConstraint(
            "channel IN ('web','voice','sms','operator','migration')",
            name="ck_consent_events_channel",
        ),
    )

    actor_operator_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("operators.id", ondelete="SET NULL", name="fk_consent_events_operator")
    )
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    wording_version: Mapped[str] = mapped_column(String(32), nullable=False)
    wording: Mapped[str] = mapped_column(String(1000), nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(128))
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
