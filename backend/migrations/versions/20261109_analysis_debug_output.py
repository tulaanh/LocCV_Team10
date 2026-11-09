"""Store bounded AI output for failed recruiter analyses."""
from alembic import op
import sqlalchemy as sa

revision = "20261109_analysis_debug_output"
down_revision = "20261108_analysis_leases"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("analyses", sa.Column("debug_output", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("analyses", "debug_output")
