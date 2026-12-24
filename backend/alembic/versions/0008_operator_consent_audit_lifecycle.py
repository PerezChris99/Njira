"""Add operator governance, consent evidence and complete reservation states."""
from alembic import op
import sqlalchemy as sa

revision = "0008_operator_consent_audit_lifecycle"
down_revision = "0007_expired_loads"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "operators",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("password_hash", sa.String(length=60), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("email", name="uq_operators_email"),
        sa.CheckConstraint(
            "role IN ('owner','dispatcher','viewer','auditor')",
            name="ck_operators_role",
        ),
    )

    # ORM defaults populate this field; remove the temporary DDL default so
    # schema metadata and database behavior stay aligned.
    op.alter_column("operators", "is_active", server_default=None)
    op.alter_column("operators", "token_version", server_default=None)

    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_operator_id", sa.String(length=36), nullable=True),
        sa.Column("actor_email", sa.String(length=254), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=48), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("request_id", sa.String(length=128), nullable=True),
        sa.Column("remote_ip", sa.String(length=64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_operator_id"], ["operators.id"],
            name="fk_audit_events_operator",
            ondelete="SET NULL",
        ),
    )
    op.create_index(
        "ix_audit_events_entity",
        "audit_events",
        ["entity_type", "entity_id", "created_at"],
    )
    op.create_index("ix_audit_events_actor_time", "audit_events", ["actor_email", "created_at"])

    op.create_table(
        "consent_events",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_operator_id", sa.String(length=36), nullable=True),
        sa.Column("phone", sa.String(length=20), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=16), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("wording_version", sa.String(length=32), nullable=False),
        sa.Column("wording", sa.String(length=1000), nullable=False),
        sa.Column("source_ref", sa.String(length=128), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_operator_id"], ["operators.id"],
            name="fk_consent_events_operator",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "purpose IN ('transactional_sms','load_alerts')",
            name="ck_consent_events_purpose",
        ),
        sa.CheckConstraint(
            "action IN ('granted','revoked')",
            name="ck_consent_events_action",
        ),
        sa.CheckConstraint(
            "channel IN ('web','voice','sms','operator','migration')",
            name="ck_consent_events_channel",
        ),
    )
    op.create_index(
        "ix_consent_phone_purpose_time",
        "consent_events",
        ["phone", "purpose", "occurred_at"],
    )

    # Audit and consent records are evidence, not mutable application state.
    op.execute("""
        CREATE FUNCTION njia_reject_immutable_event_change()
        RETURNS trigger AS $$
        BEGIN
            IF TG_OP = 'UPDATE'
               AND TG_TABLE_NAME IN ('audit_events', 'consent_events')
               AND OLD.actor_operator_id IS NOT NULL
               AND NEW.actor_operator_id IS NULL
               AND (to_jsonb(OLD) - 'actor_operator_id') = (to_jsonb(NEW) - 'actor_operator_id') THEN
                RETURN NEW;
            END IF;
            RAISE EXCEPTION 'Immutable evidence records cannot be updated or deleted';
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_audit_events_immutable
        BEFORE UPDATE OR DELETE ON audit_events
        FOR EACH ROW EXECUTE FUNCTION njira_reject_immutable_event_change()
    """)
    op.execute("""
        CREATE TRIGGER trg_consent_events_immutable
        BEFORE UPDATE OR DELETE ON consent_events
        FOR EACH ROW EXECUTE FUNCTION njira_reject_immutable_event_change()
    """)

    # Do not fabricate wording for historical checkbox records. Mark them as
    # legacy assertions and preserve their original load/alert record references.
    op.execute("""
        INSERT INTO consent_events (
            id, created_at, occurred_at, actor_operator_id, phone, purpose, action, channel,
            wording_version, wording, source_ref, metadata_json
        )
        SELECT
            gen_random_uuid()::text, now(), now(), NULL, shipper_phone,
            'transactional_sms', 'granted', 'migration',
            'legacy-boolean-v0',
            'Legacy load record stored a shipper SMS-consent boolean. Exact disclosure wording and capture provenance were not retained.',
            id,
            json_build_object('migration', '0008', 'evidence', 'legacy_boolean')
        FROM loads
        WHERE shipper_sms_consent IS TRUE
    """)
    op.execute("""
        INSERT INTO consent_events (
            id, created_at, occurred_at, actor_operator_id, phone, purpose, action, channel,
            wording_version, wording, source_ref, metadata_json
        )
        SELECT
            gen_random_uuid()::text, now(), now(), NULL, phone,
            'load_alerts', 'granted', 'migration',
            'legacy-alert-v0',
            'Legacy active load-alert subscription existed. Exact spoken disclosure wording and call-session provenance were not retained.',
            id,
            json_build_object('migration', '0008', 'evidence', 'legacy_active_subscription')
        FROM load_alerts
        WHERE active IS TRUE
    """)

    op.add_column("reservations", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("reservations", sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("reservations", sa.Column("no_show_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("reservations", sa.Column("disputed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("reservations", sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("reservations", sa.Column("cancellation_reason", sa.String(length=500), nullable=True))
    op.add_column("reservations", sa.Column("no_show_reason", sa.String(length=500), nullable=True))
    op.add_column("reservations", sa.Column("dispute_reason", sa.String(length=1000), nullable=True))
    op.add_column("reservations", sa.Column("resolution", sa.String(length=1000), nullable=True))

    op.drop_constraint("ck_reservations_status", "reservations", type_="check")
    op.create_check_constraint(
        "ck_reservations_status",
        "reservations",
        "status IN ('reserved','confirmed','cancelled','completed','no_show','disputed')",
    )
    op.drop_constraint("ck_loads_status", "loads", type_="check")
    op.create_check_constraint(
        "ck_loads_status",
        "loads",
        "status IN ('open','reserved','confirmed','cancelled','expired','completed','no_show','disputed')",
    )


def downgrade():
    # Preserve operational history rather than silently converting new states.
    op.drop_constraint("ck_loads_status", "loads", type_="check")
    op.execute(
        "UPDATE loads SET status = 'cancelled' "
        "WHERE status IN ('completed','no_show','disputed')"
    )
    op.create_check_constraint(
        "ck_loads_status", "loads",
        "status IN ('open','reserved','confirmed','cancelled','expired')",
    )
    op.drop_constraint("ck_reservations_status", "reservations", type_="check")
    op.execute(
        "UPDATE reservations SET status = 'cancelled' "
        "WHERE status IN ('completed','no_show','disputed')"
    )
    op.create_check_constraint(
        "ck_reservations_status", "reservations",
        "status IN ('reserved','confirmed','cancelled')",
    )
    for column in (
        "resolution", "dispute_reason", "no_show_reason", "cancellation_reason",
        "resolved_at", "disputed_at", "no_show_at", "cancelled_at", "completed_at",
    ):
        op.drop_column("reservations", column)

    op.execute("DROP TRIGGER IF EXISTS trg_consent_events_immutable ON consent_events")
    op.execute("DROP TRIGGER IF EXISTS trg_audit_events_immutable ON audit_events")
    op.execute("DROP FUNCTION IF EXISTS njira_reject_immutable_event_change()")
    op.drop_index("ix_consent_phone_purpose_time", table_name="consent_events")
    op.drop_table("consent_events")
    op.drop_index("ix_audit_events_actor_time", table_name="audit_events")
    op.drop_index("ix_audit_events_entity", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_table("operators")
