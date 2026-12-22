"""Create Njira marketplace, call, alert and SMS tables."""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "loads",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("origin", sa.String(120), nullable=False),
        sa.Column("origin_key", sa.String(120), nullable=False),
        sa.Column("destination", sa.String(120), nullable=False),
        sa.Column("destination_key", sa.String(120), nullable=False),
        sa.Column("cargo", sa.String(160), nullable=False),
        sa.Column("weight_tonnes", sa.Numeric(8, 2), nullable=False),
        sa.Column("pickup_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("price", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("shipper_phone", sa.String(20), nullable=False),
        sa.Column("shipper_name", sa.String(160)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("reserved_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_loads_route_status_pickup", "loads", ["status", "origin_key", "destination_key", "pickup_date"])
    op.create_index("ix_loads_status_weight", "loads", ["status", "weight_tonnes"])
    op.create_table(
        "reservations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("load_id", sa.String(36), sa.ForeignKey("loads.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("call_sid", sa.String(64), nullable=False),
        sa.Column("driver_phone", sa.String(20), nullable=False),
        sa.Column("reserved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.UniqueConstraint("load_id", name="uq_reservations_load_id"),
        sa.UniqueConstraint("call_sid", "load_id", name="uq_reservations_call_load"),
    )
    op.create_index("ix_reservations_load_id", "reservations", ["load_id"])
    op.create_index("ix_reservations_call_sid", "reservations", ["call_sid"])
    op.create_table(
        "calls",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("call_sid", sa.String(64), nullable=False, unique=True),
        sa.Column("caller_phone", sa.String(20), nullable=False),
        sa.Column("origin", sa.String(120)), sa.Column("destination", sa.String(120)),
        sa.Column("capacity_tonnes", sa.Float()), sa.Column("pickup_date", sa.DateTime(timezone=True)),
        sa.Column("matched_load_id", sa.String(36)), sa.Column("outcome", sa.String(24), nullable=False),
        sa.Column("duration_ms", sa.Integer()), sa.Column("transcript_summary", sa.Text()),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_calls_call_sid", "calls", ["call_sid"])
    op.create_table(
        "sms_log",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(160), nullable=False, unique=True),
        sa.Column("to_phone", sa.String(20), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("twilio_sid", sa.String(64), unique=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.Text()), sa.Column("sent_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_sms_log_status", "sms_log", ["status"])
    op.create_table(
        "load_alerts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("origin_key", sa.String(120), nullable=False),
        sa.Column("destination_key", sa.String(120), nullable=False),
        sa.Column("max_weight_tonnes", sa.Numeric(8, 2), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_load_alerts_phone", "load_alerts", ["phone"])

def downgrade():
    op.drop_index("ix_load_alerts_phone", table_name="load_alerts")
    op.drop_table("load_alerts")
    op.drop_index("ix_sms_log_status", table_name="sms_log")
    op.drop_table("sms_log")
    op.drop_index("ix_calls_call_sid", table_name="calls")
    op.drop_table("calls")
    op.drop_index("ix_reservations_call_sid", table_name="reservations")
    op.drop_index("ix_reservations_load_id", table_name="reservations")
    op.drop_table("reservations")
    op.drop_index("ix_loads_status_weight", table_name="loads")
    op.drop_index("ix_loads_route_status_pickup", table_name="loads")
    op.drop_table("loads")
