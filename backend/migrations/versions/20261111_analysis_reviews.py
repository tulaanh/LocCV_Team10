"""Store human verification separately from AI scores."""
from alembic import op
import sqlalchemy as sa

revision = "20261111_analysis_reviews"
down_revision = "20261110_unique_email"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("analysis_reviews",
        sa.Column("analysis_id", sa.String(36), sa.ForeignKey("analyses.id"), primary_key=True),
        sa.Column("reviewer_id", sa.String(64), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("verdict", sa.String(20), nullable=False),
        sa.Column("human_score", sa.Float(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE analysis_reviews ENABLE ROW LEVEL SECURITY")


def downgrade():
    op.drop_table("analysis_reviews")
