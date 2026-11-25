"""Replace numeric scoring with deterministic HR screening recommendations."""
from alembic import op
import sqlalchemy as sa

revision = "20261125_hr_screening"
down_revision = "20261112_profile_details"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("analyses", sa.Column("recommendation", sa.String(length=20), nullable=True))
    op.add_column("analysis_reviews", sa.Column("human_recommendation", sa.String(length=20), nullable=True))


def downgrade():
    op.drop_column("analysis_reviews", "human_recommendation")
    op.drop_column("analyses", "recommendation")
