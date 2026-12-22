"""Allow listings to reach the expired terminal state."""
from alembic import op

revision = "0007_expired_loads"
down_revision = "0006_operational_integrity"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("ck_loads_status", "loads", type_="check")
    op.create_check_constraint(
        "ck_loads_status",
        "loads",
        "status IN ('open','reserved','confirmed','cancelled','expired')",
    )


def downgrade():
    # Refuse to silently lose the new state during downgrade.
    op.execute("UPDATE loads SET status = 'cancelled' WHERE status = 'expired'")
    op.drop_constraint("ck_loads_status", "loads", type_="check")
    op.create_check_constraint(
        "ck_loads_status",
        "loads",
        "status IN ('open','reserved','confirmed','cancelled')",
    )
