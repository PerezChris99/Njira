"""Track SMS outbox claims for retry recovery."""
from alembic import op
import sqlalchemy as sa

revision = "0002_sms_last_attempt"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("sms_log", sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True))

def downgrade():
    op.drop_column("sms_log", "last_attempt_at")
