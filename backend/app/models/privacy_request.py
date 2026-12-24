from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, IdMixin, utcnow


class PrivacyRequest(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "privacy_requests"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('web','voice','sms','operator','email')",
            name="ck_privacy_requests_channel",
        ),
        CheckConstraint(
            "request_type IN ('access','erasure','correction','objection')",
            name="ck_privacy_requests_type",
        ),
        CheckConstraint(
            "status IN ('received','in_review','fulfilled','rejected')",
            name="ck_privacy_requests_status",
        ),
        CheckConstraint(
            "identity_verification_method IS NULL OR identity_verification_method IN "
            "('government_id','verified_callback','in_person','known_contact','other')",
            name="ck_privacy_requests_verification_method",
        ),
        Index("ix_privacy_requests_status_created", "status", "created_at"),
        Index("ix_privacy_requests_subject", "subject_phone", "created_at"),
    )

    subject_phone: Mapped[str | None] = mapped_column(String(20))
    request_type: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="received")
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    requester_notes: Mapped[str | None] = mapped_column(Text)
    decision_notes: Mapped[str | None] = mapped_column(Text)
    received_by_operator_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey(
            "operators.id", ondelete="SET NULL", name="fk_privacy_requests_operator"
        )
    )
    identity_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    identity_verification_method: Mapped[str | None] = mapped_column(String(32))
    identity_verification_reference: Mapped[str | None] = mapped_column(String(128))
    identity_verified_by_operator_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey(
            "operators.id", ondelete="SET NULL", name="fk_privacy_requests_verified_by"
        )
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suppression_record_retained: Mapped[bool] = mapped_column(default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
