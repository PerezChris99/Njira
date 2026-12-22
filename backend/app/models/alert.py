from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Index, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin


class LoadAlert(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "load_alerts"
    __table_args__ = (
        CheckConstraint(
            "max_weight_tonnes > 0 AND max_weight_tonnes <= 100",
            name="ck_load_alerts_max_weight",
        ),
        CheckConstraint(
            "origin_key <> destination_key",
            name="ck_load_alerts_distinct_route",
        ),
        Index(
            "ix_load_alerts_route_date_active",
            "origin_key",
            "destination_key",
            "pickup_date",
            "active",
        ),
        Index(
            "uq_load_alerts_active_subscription",
            "phone",
            "origin_key",
            "destination_key",
            "max_weight_tonnes",
            "pickup_date",
            unique=True,
            postgresql_where=text("active IS TRUE"),
            sqlite_where=text("active = 1"),
        ),
    )

    phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    origin_key: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_key: Mapped[str] = mapped_column(String(120), nullable=False)
    max_weight_tonnes: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    pickup_date: Mapped[date | None] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
