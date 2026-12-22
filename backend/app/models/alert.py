from datetime import datetime
from sqlalchemy import Boolean, DateTime, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base, CreatedAtMixin, IdMixin

class LoadAlert(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "load_alerts"
    phone: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    origin_key: Mapped[str] = mapped_column(String(120), nullable=False)
    destination_key: Mapped[str] = mapped_column(String(120), nullable=False)
    max_weight_tonnes: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
