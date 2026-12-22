from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, IdMixin, utcnow


class Reservation(IdMixin, Base):
    __tablename__ = "reservations"
    __table_args__ = (
        UniqueConstraint("load_id", name="uq_reservations_load_id"),
        UniqueConstraint("call_sid", "load_id", name="uq_reservations_call_load"),
        CheckConstraint("status IN ('reserved','confirmed','cancelled')", name="ck_reservations_status"),
    )

    load_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("loads.id", ondelete="RESTRICT"), nullable=False
    )
    call_sid: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    driver_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    reserved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="reserved", nullable=False)
