from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, Index, Numeric, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin


class Load(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "loads"
    __table_args__ = (
        Index("ix_loads_route_status_pickup", "status", "origin_key", "destination_key", "pickup_date"),
        Index("ix_loads_status_weight", "status", "weight_tonnes"),
        UniqueConstraint("idempotency_key", name="uq_loads_idempotency_key"),
        CheckConstraint("status IN ('open','reserved','confirmed','cancelled','expired','completed','no_show','disputed')", name="ck_loads_status"),
        CheckConstraint("weight_tonnes > 0 AND weight_tonnes <= 100", name="ck_loads_weight_range"),
        CheckConstraint("price > 0 AND price <= 100000000000", name="ck_loads_positive_price"),
        CheckConstraint("origin_key <> destination_key", name="ck_loads_distinct_route"),
        CheckConstraint(
            "(idempotency_key IS NULL AND request_fingerprint IS NULL) OR "
            "(idempotency_key IS NOT NULL AND request_fingerprint IS NOT NULL)",
            name="ck_loads_idempotency_pair",
        ),
    )
    origin: Mapped[str] = mapped_column(String(120), nullable=False)
    origin_key: Mapped[str] = mapped_column(String(120), nullable=False)
    destination: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_key: Mapped[str] = mapped_column(String(120), nullable=False)
    cargo: Mapped[str] = mapped_column(String(160), nullable=False)
    weight_tonnes: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    pickup_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="UGX")
    shipper_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    shipper_name: Mapped[str | None] = mapped_column(String(160))
    shipper_sms_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    notes: Mapped[str | None] = mapped_column(Text)
    reserved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    request_fingerprint: Mapped[str | None] = mapped_column(String(64))
