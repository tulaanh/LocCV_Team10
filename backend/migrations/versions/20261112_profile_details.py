"""Persist professional user and company profile fields."""
from alembic import op
import sqlalchemy as sa

revision = "20261112_profile_details"
down_revision = "20261112_optional_review_score"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("users", "companies"):
        op.add_column(table, sa.Column("details", sa.JSON(), nullable=False, server_default=sa.text("'{}'")))


def downgrade():
    for table in ("companies", "users"):
        op.drop_column(table, "details")
