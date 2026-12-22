"""Add pickup-day scoping to driver load alerts."""
from alembic import op
import sqlalchemy as sa

revision = "0005_alert_pickup_date"
down_revision = "0004_sms_opt_outs"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("load_alerts", sa.Column("pickup_date", sa.Date(), nullable=True))
    # Legacy alerts lacked a pickup date and must not become broad, indefinite alerts.
    op.execute(sa.text("UPDATE load_alerts SET active = false"))
    op.create_index(
        "ix_load_alerts_route_date_active",
        "load_alerts",
        ["origin_key", "destination_key", "pickup_date", "active"],
    )


def downgrade():
    op.drop_index("ix_load_alerts_route_date_active", table_name="load_alerts")
    op.drop_column("load_alerts", "pickup_date")
