"""Index job descriptions for finding similar vacancy notices."""
from alembic import op
import sqlalchemy as sa

revision = "20261130_skill_suggestions"
down_revision = "20261129_criterion_suggestions"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("criterion_suggestion_indexes", sa.Column("job_items", sa.JSON(), nullable=True))
    op.add_column("criterion_suggestion_indexes", sa.Column("job_vectors", sa.LargeBinary(), nullable=True))


def downgrade():
    op.drop_column("criterion_suggestion_indexes", "job_vectors")
    op.drop_column("criterion_suggestion_indexes", "job_items")
