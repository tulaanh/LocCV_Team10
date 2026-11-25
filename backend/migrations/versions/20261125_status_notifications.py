"""Persist candidate notifications for recruiter decisions."""
import sqlalchemy as sa
from alembic import op

revision = "20261125_status_notifications"
down_revision = "20261125_hr_screening"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("status_notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("candidate_id", sa.String(64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("job_title", sa.String(200), nullable=False),
        sa.Column("previous_status", sa.String(30), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True)))
    op.create_index("ix_notifications_recipient_id", "status_notifications", ["candidate_id", "id"])
    op.create_index("ix_status_notifications_application_id", "status_notifications", ["application_id"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE status_notifications ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("status_notifications")
