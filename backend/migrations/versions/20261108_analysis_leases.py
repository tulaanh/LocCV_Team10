"""Persist task leases to avoid claiming an active task during deploy overlap."""
from alembic import op
import sqlalchemy as sa

revision = "20261108_analysis_leases"
down_revision = "20261108_private_data"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("analyses", sa.Column("lease_owner", sa.String(36), nullable=True))
    op.add_column("analyses", sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.drop_column("analyses", "lease_expires_at")
    op.drop_column("analyses", "lease_owner")
