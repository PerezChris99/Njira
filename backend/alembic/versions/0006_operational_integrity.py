"""Add request idempotency and enforce operational integrity."""
from alembic import op
import sqlalchemy as sa

revision = "0006_operational_integrity"
down_revision = "0005_alert_pickup_date"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("loads", sa.Column("idempotency_key", sa.String(length=128), nullable=True))
    op.add_column("loads", sa.Column("request_fingerprint", sa.String(length=64), nullable=True))
    op.create_unique_constraint("uq_loads_idempotency_key", "loads", ["idempotency_key"])
    op.create_check_constraint(
        "ck_loads_idempotency_pair",
        "loads",
        "(idempotency_key IS NULL AND request_fingerprint IS NULL) OR "
        "(idempotency_key IS NOT NULL AND request_fingerprint IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_loads_weight_range", "loads", "weight_tonnes > 0 AND weight_tonnes <= 100"
    )
    op.create_check_constraint(
        "ck_loads_positive_price", "loads", "price > 0 AND price <= 100000000000"
    )
    op.create_check_constraint(
        "ck_load_alerts_max_weight",
        "load_alerts",
        "max_weight_tonnes > 0 AND max_weight_tonnes <= 100",
    )
    op.create_check_constraint(
        "ck_load_alerts_distinct_route",
        "load_alerts",
        "origin_key <> destination_key",
    )
    op.create_check_constraint(
        "ck_loads_distinct_route", "loads", "origin_key <> destination_key"
    )
    op.create_check_constraint(
        "ck_reservations_status", "reservations", "status IN ('reserved','confirmed','cancelled')"
    )
    # Pre-existing "sending" rows used to represent the worker's local claim as
    # well as Twilio's provider state. Their exact provider outcome is ambiguous;
    # retain them for operator reconciliation rather than retrying after upgrade.
    op.execute(
        "UPDATE sms_log SET status = 'uncertain', "
        "last_error = COALESCE(last_error, 'Legacy in-flight row requires provider reconciliation.') "
        "WHERE status = 'sending' AND twilio_sid IS NULL"
    )
    op.execute(
        "UPDATE sms_log SET status = 'uncertain', "
        "last_error = COALESCE(last_error, 'Legacy provider state requires reconciliation after state split.') "
        "WHERE status = 'sending' AND twilio_sid IS NOT NULL"
    )
    # Older STOP handling could mark a row cancelled even after Twilio had
    # assigned a SID. Reclassify those provider-known rows for reconciliation;
    # preserve Twilio's distinct provider terminal state "canceled".
    op.execute(
        "UPDATE sms_log SET status = 'uncertain', "
        "last_error = COALESCE(last_error, 'Legacy cancelled row has a provider SID and requires reconciliation.') "
        "WHERE status = 'cancelled' AND twilio_sid IS NOT NULL"
    )
    op.create_check_constraint(
        "ck_sms_log_status",
        "sms_log",
        "status IN ('pending','submitting','sending','scheduled','accepted','queued','sent','delivered',"
        "'read','failed','undelivered','uncertain','cancelled','canceled')",
    )

    # Keep one active row for each exact opt-in subscription. Preserve old rows for
    # audit/history by deactivating duplicates before creating the partial index.
    op.execute(sa.text("""
        WITH ranked AS (
            SELECT id,
                   row_number() OVER (
                       PARTITION BY phone, origin_key, destination_key, max_weight_tonnes, pickup_date
                       ORDER BY created_at, id
                   ) AS position
            FROM load_alerts
            WHERE active IS TRUE
        )
        UPDATE load_alerts AS alert
           SET active = FALSE
          FROM ranked
         WHERE alert.id = ranked.id
           AND ranked.position > 1
    """))
    op.create_index(
        "uq_load_alerts_active_subscription",
        "load_alerts",
        ["phone", "origin_key", "destination_key", "max_weight_tonnes", "pickup_date"],
        unique=True,
        postgresql_where=sa.text("active IS TRUE"),
    )
    op.create_index("ix_calls_created_at", "calls", ["created_at"])
    op.create_index("ix_sms_log_to_phone_created", "sms_log", ["to_phone", "created_at"])


def downgrade():
    op.drop_index("ix_sms_log_to_phone_created", table_name="sms_log")
    op.drop_index("ix_calls_created_at", table_name="calls")
    op.drop_index("uq_load_alerts_active_subscription", table_name="load_alerts")
    op.drop_constraint("ck_load_alerts_distinct_route", "load_alerts", type_="check")
    op.drop_constraint("ck_load_alerts_max_weight", "load_alerts", type_="check")
    op.drop_constraint("ck_sms_log_status", "sms_log", type_="check")
    op.drop_constraint("ck_reservations_status", "reservations", type_="check")
    op.drop_constraint("ck_loads_distinct_route", "loads", type_="check")
    op.drop_constraint("ck_loads_positive_price", "loads", type_="check")
    op.drop_constraint("ck_loads_weight_range", "loads", type_="check")
    op.drop_constraint("ck_loads_idempotency_pair", "loads", type_="check")
    op.drop_constraint("uq_loads_idempotency_key", "loads", type_="unique")
    op.drop_column("loads", "request_fingerprint")
    op.drop_column("loads", "idempotency_key")
