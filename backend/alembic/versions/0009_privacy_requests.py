"""Add privacy request workflow and controlled consent evidence redaction."""
from alembic import op
import sqlalchemy as sa

revision = "0009_privacy_requests"
down_revision = "0008_operator_consent_audit_lifecycle"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "privacy_requests",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("subject_phone", sa.String(length=20), nullable=True),
        sa.Column("request_type", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="received"),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("requester_notes", sa.Text(), nullable=True),
        sa.Column("decision_notes", sa.Text(), nullable=True),
        sa.Column("received_by_operator_id", sa.String(length=36), nullable=True),
        sa.Column("identity_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("identity_verification_method", sa.String(length=32), nullable=True),
        sa.Column("identity_verification_reference", sa.String(length=128), nullable=True),
        sa.Column("identity_verified_by_operator_id", sa.String(length=36), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suppression_record_retained", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["received_by_operator_id"], ["operators.id"],
            name="fk_privacy_requests_operator",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["identity_verified_by_operator_id"], ["operators.id"],
            name="fk_privacy_requests_verified_by",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "request_type IN ('access','erasure','correction','objection')",
            name="ck_privacy_requests_type",
        ),
        sa.CheckConstraint(
            "status IN ('received','in_review','fulfilled','rejected')",
            name="ck_privacy_requests_status",
        ),
        sa.CheckConstraint(
            "channel IN ('web','voice','sms','operator','email')",
            name="ck_privacy_requests_channel",
        ),
        sa.CheckConstraint(
            "identity_verification_method IS NULL OR identity_verification_method IN "
            "('government_id','verified_callback','in_person','known_contact','other')",
            name="ck_privacy_requests_verification_method",
        ),
    )
    # Let SQLAlchemy/Pydantic defaults provide these values consistently.
    op.alter_column("privacy_requests", "status", server_default=None)
    op.alter_column("privacy_requests", "suppression_record_retained", server_default=None)

    op.create_index(
        "ix_privacy_requests_status_created",
        "privacy_requests",
        ["status", "created_at"],
    )
    op.create_index(
        "ix_privacy_requests_subject",
        "privacy_requests",
        ["subject_phone", "created_at"],
    )

    # Consent event wording, action and provenance remain immutable. Only the
    # subject identifier may be replaced with this explicit redaction marker.
    op.execute("""
        CREATE OR REPLACE FUNCTION njira_reject_immutable_event_change()
        RETURNS trigger AS $$
        BEGIN
            IF TG_OP = 'UPDATE'
               AND TG_TABLE_NAME IN ('audit_events', 'consent_events')
               AND OLD.actor_operator_id IS NOT NULL
               AND NEW.actor_operator_id IS NULL
               AND (to_jsonb(OLD) - 'actor_operator_id') = (to_jsonb(NEW) - 'actor_operator_id') THEN
                RETURN NEW;
            END IF;
            IF TG_OP = 'UPDATE'
               AND TG_TABLE_NAME = 'consent_events'
               AND OLD.phone <> '[redacted]'
               AND NEW.phone = '[redacted]'
               AND (to_jsonb(OLD) - 'phone') = (to_jsonb(NEW) - 'phone') THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'Immutable evidence records cannot be changed or deleted';
        END;
        $$ LANGUAGE plpgsql
    """)


def downgrade():
    op.drop_index("ix_privacy_requests_subject", table_name="privacy_requests")
    op.drop_index("ix_privacy_requests_status_created", table_name="privacy_requests")
    op.drop_table("privacy_requests")

    # Restore strict append-only behavior for all columns if this migration is reversed.
    op.execute("""
        CREATE OR REPLACE FUNCTION njira_reject_immutable_event_change()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Immutable evidence records cannot be changed or deleted';
        END;
        $$ LANGUAGE plpgsql
    """)
