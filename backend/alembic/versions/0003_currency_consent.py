"""Add explicit shipper SMS consent and constrain load lifecycle states."""
from alembic import op
import sqlalchemy as sa

revision = "0003_currency_consent"
down_revision = "0002_sms_last_attempt"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column(
        "loads",
        sa.Column("shipper_sms_consent", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    # Existing rows are safely backfilled as not consented. Remove the temporary
    # default so future inserts must explicitly supply the consent state.
    op.alter_column("loads", "shipper_sms_consent", server_default=None)
    op.create_check_constraint(
        "ck_loads_status", "loads", "status IN ('open','reserved','confirmed','cancelled')"
    )

def downgrade():
    op.drop_constraint("ck_loads_status", "loads", type_="check")
    op.drop_column("loads", "shipper_sms_consent")
