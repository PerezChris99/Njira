from datetime import datetime
from decimal import Decimal
from sqlalchemy import DateTime, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, CreatedAtMixin, IdMixin

class Load(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "loads"
    __table_args__ = (
        Index("ix_loads_route_status_pickup", "status", "origin_key", "destination_key", "pickup_date"),
        Index("ix_loads_status_weight", "status", "weight_tonnes"),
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
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    notes: Mapped[str | None] = mapped_column(Text)
    reserved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
