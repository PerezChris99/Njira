from datetime import datetime

from sqlalchemy import DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin


class Call(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "calls"
    __table_args__ = (Index("ix_calls_created_at", "created_at"),)

    call_sid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    caller_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    origin: Mapped[str | None] = mapped_column(String(120))
    destination: Mapped[str | None] = mapped_column(String(120))
    capacity_tonnes: Mapped[float | None] = mapped_column(Float())
    pickup_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    matched_load_id: Mapped[str | None] = mapped_column(String(36))
    outcome: Mapped[str] = mapped_column(String(24), default="in_progress", nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    transcript_summary: Mapped[str | None] = mapped_column(Text)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
