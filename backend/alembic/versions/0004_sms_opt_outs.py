"""Persist inbound SMS opt-out state."""
from alembic import op
import sqlalchemy as sa

revision = "0004_sms_opt_outs"
down_revision = "0003_currency_consent"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "sms_opt_outs",
        sa.Column("phone", sa.String(length=20), primary_key=True, nullable=False),
        sa.Column("opted_out_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="inbound_keyword"),
    )
    op.alter_column("sms_opt_outs", "opted_out_at", server_default=None)
    op.alter_column("sms_opt_outs", "source", server_default=None)


def downgrade():
    op.drop_table("sms_opt_outs")
