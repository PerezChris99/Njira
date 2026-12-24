"""Add operator token version for immediate session revocation."""

from alembic import op
import sqlalchemy as sa

revision = "0012_operator_token_version"
down_revision = "0011_operator_mfa"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "operators",
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade():
    op.drop_column("operators", "token_version")
