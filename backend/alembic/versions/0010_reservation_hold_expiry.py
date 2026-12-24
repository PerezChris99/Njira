"""Expire unconfirmed reservation holds and permit safe rebooking."""

from alembic import op
import sqlalchemy as sa

revision = "0010_reservation_hold_expiry"
down_revision = "0009_privacy_requests"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "reservations",
        sa.Column("hold_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "reservations",
        sa.Column("expired_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Existing unconfirmed holds receive a one-time 20-minute grace period from
    # their original reservation timestamp. Confirmed and terminal rows are untouched.
    op.execute("""
        UPDATE reservations
        SET hold_expires_at = reserved_at + INTERVAL '20 minutes'
        WHERE status = 'reserved' AND hold_expires_at IS NULL
    """)

    op.drop_constraint("ck_reservations_status", "reservations", type_="check")
    op.create_check_constraint(
        "ck_reservations_status",
        "reservations",
        "status IN ('reserved','confirmed','cancelled','completed','no_show','disputed','expired')",
    )

    # Retain full reservation history while allowing a listing with an expired
    # or cancelled hold to be reserved again by a later call.
    op.drop_constraint("uq_reservations_load_id", "reservations", type_="unique")
    op.create_index(
        "uq_reservations_active_load",
        "reservations",
        ["load_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('reserved','confirmed','disputed')"),
        sqlite_where=sa.text("status IN ('reserved','confirmed','disputed')"),
    )
    op.create_index(
        "ix_reservations_hold_expiry",
        "reservations",
        ["status", "hold_expires_at"],
    )


def downgrade():
    # Rebooking introduces multiple historical reservations per load. Refuse a
    # downgrade that cannot restore the old one-row-per-load constraint safely.
    duplicate = op.get_bind().execute(sa.text(
        "SELECT load_id FROM reservations GROUP BY load_id HAVING COUNT(*) > 1 LIMIT 1"
    )).first()
    if duplicate:
        raise RuntimeError(
            "Cannot downgrade reservation hold expiry after a load has been rebooked; "
            "the historical reservation rows must be retained."
        )

    op.drop_index("ix_reservations_hold_expiry", table_name="reservations")
    op.drop_index("uq_reservations_active_load", table_name="reservations")
    op.create_unique_constraint(
        "uq_reservations_load_id", "reservations", ["load_id"]
    )
    op.drop_constraint("ck_reservations_status", "reservations", type_="check")
    op.execute("UPDATE reservations SET status = 'cancelled' WHERE status = 'expired'")
    op.create_check_constraint(
        "ck_reservations_status",
        "reservations",
        "status IN ('reserved','confirmed','cancelled','completed','no_show','disputed')",
    )
    op.drop_column("reservations", "expired_at")
    op.drop_column("reservations", "hold_expires_at")
