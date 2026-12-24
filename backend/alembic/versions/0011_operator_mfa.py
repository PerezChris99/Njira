"""Add encrypted operator TOTP MFA and one-time recovery code hashes."""

from alembic import op
import sqlalchemy as sa

revision = "0011_operator_mfa"
down_revision = "0010_reservation_hold_expiry"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "operators",
        sa.Column("mfa_secret_encrypted", sa.String(length=512), nullable=True),
    )
    op.add_column(
        "operators",
        sa.Column("mfa_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "operators",
        sa.Column("mfa_enrollment_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "operators",
        sa.Column("mfa_last_used_step", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "operators",
        sa.Column(
            "mfa_backup_code_hashes",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )
    op.add_column(
        "operators",
        sa.Column("mfa_enabled_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade():
    op.drop_column("operators", "mfa_enabled_at")
    op.drop_column("operators", "mfa_backup_code_hashes")
    op.drop_column("operators", "mfa_last_used_step")
    op.drop_column("operators", "mfa_enrollment_expires_at")
    op.drop_column("operators", "mfa_enabled")
    op.drop_column("operators", "mfa_secret_encrypted")
