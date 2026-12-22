from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin


class SmsLog(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "sms_log"
    __table_args__ = (
        Index("ix_sms_log_to_phone_created", "to_phone", "created_at"),
        CheckConstraint(
            "status IN ('pending','submitting','sending','scheduled','accepted','queued','sent','delivered',"
            "'read','failed','undelivered','uncertain','cancelled','canceled')",
            name="ck_sms_log_status",
        ),
    )

    idempotency_key: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    to_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    twilio_sid: Mapped[str | None] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
