"""Versioned recruiter-confirmed requirement rubric."""
from alembic import op
import sqlalchemy as sa

revision = "20261112_job_rubric"
down_revision = "20261111_analysis_reviews"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("jobs", sa.Column("rubric", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    op.add_column("jobs", sa.Column("rubric_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column("jobs", "rubric_confirmed")
    op.drop_column("jobs", "rubric")
