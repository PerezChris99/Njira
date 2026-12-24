from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class Reservation(IdMixin, Base):
    __tablename__ = "reservations"
    __table_args__ = (
        # Expired/cancelled/terminal reservations remain as history. Only one
        # active reservation may exist for a load at a time.
        Index(
            "uq_reservations_active_load",
            "load_id",
            unique=True,
            postgresql_where=text("status IN ('reserved','confirmed','disputed')"),
            sqlite_where=text("status IN ('reserved','confirmed','disputed')"),
        ),
        Index("ix_reservations_hold_expiry", "status", "hold_expires_at"),
        UniqueConstraint("call_sid", "load_id", name="uq_reservations_call_load"),
        Index("ix_reservations_load_status_time", "load_id", "status", "reserved_at"),
        Index(
            "uq_reservations_one_active_per_load",
            "load_id",
            unique=True,
            postgresql_where=text("status IN ('reserved','confirmed','disputed')"),
            sqlite_where=text("status IN ('reserved','confirmed','disputed')"),
        ),
        CheckConstraint(
            "status IN ('reserved','confirmed','cancelled','completed','no_show','disputed','expired')",
            name="ck_reservations_status",
        ),
    )

    load_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("loads.id", ondelete="RESTRICT"), nullable=False
    )
    call_sid: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    driver_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    reserved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    no_show_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disputed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[str | None] = mapped_column(String(500))
    no_show_reason: Mapped[str | None] = mapped_column(String(500))
    dispute_reason: Mapped[str | None] = mapped_column(String(1000))
    resolution: Mapped[str | None] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(20), default="reserved", nullable=False)
