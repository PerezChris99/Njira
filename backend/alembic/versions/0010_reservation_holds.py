"""Allow reservation holds to expire while retaining booking history."""
from alembic import op
import sqlalchemy as sa

revision = "0010_reservation_holds"
down_revision = "0009_privacy_requests"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("uq_reservations_load_id", "reservations", type_="unique")
    op.add_column(
        "reservations",
        sa.Column("expired_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_constraint("ck_reservations_status", "reservations", type_="check")
    op.create_check_constraint(
        "ck_reservations_status",
        "reservations",
        "status IN ('reserved','confirmed','cancelled','completed','no_show','disputed','expired')",
    )
    op.create_index(
        "ix_reservations_load_status_time",
        "reservations",
        ["load_id", "status", "reserved_at"],
    )
    op.create_index(
        "uq_reservations_one_active_per_load",
        "reservations",
        ["load_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('reserved','confirmed','disputed')"),
        sqlite_where=sa.text("status IN ('reserved','confirmed','disputed')"),
    )


def downgrade():
    # A downgrade to the former one-reservation-per-load model is safe only when
    # no load has accumulated multiple historical reservations.
    duplicate = op.get_bind().execute(sa.text("""
        SELECT load_id
        FROM reservations
        GROUP BY load_id
        HAVING count(*) > 1
        LIMIT 1
    """)).first()
    if duplicate:
        raise RuntimeError(
            "Cannot downgrade reservation holds: multiple historical reservations exist for a load."
        )

    op.drop_index("uq_reservations_one_active_per_load", table_name="reservations")
    op.drop_index("ix_reservations_load_status_time", table_name="reservations")
    op.execute("UPDATE reservations SET status = 'cancelled' WHERE status = 'expired'")
    op.drop_constraint("ck_reservations_status", "reservations", type_="check")
    op.create_check_constraint(
        "ck_reservations_status",
        "reservations",
        "status IN ('reserved','confirmed','cancelled','completed','no_show','disputed')",
    )
    op.drop_column("reservations", "expired_at")
    op.create_unique_constraint("uq_reservations_load_id", "reservations", ["load_id"])
