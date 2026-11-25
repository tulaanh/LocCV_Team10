"""Add recruiter notification inbox."""
import sqlalchemy as sa
from alembic import op

revision = "20261126_recruiter_notifications"
down_revision = "20261125_status_notifications"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("recruiter_notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recipient_id", sa.String(64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.id"), nullable=False),
        sa.Column("job_id", sa.String(100), sa.ForeignKey("jobs.id"), nullable=False),
        sa.Column("job_title", sa.String(200), nullable=False),
        sa.Column("candidate_name", sa.String(200), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True)))
    op.create_index("ix_recruiter_notifications_recipient_id", "recruiter_notifications", ["recipient_id", "id"])
    op.create_index("ix_recruiter_notifications_application_id", "recruiter_notifications", ["application_id"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE recruiter_notifications ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("recruiter_notifications")
