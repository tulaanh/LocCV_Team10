"""Ensure analyses.semantic_score exists after embedding branch merge."""
from alembic import op
import sqlalchemy as sa

revision = "20261206_semantic_score"
down_revision = "20261206_candidate_embeddings"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("analyses")}
    if "semantic_score" not in columns:
        op.add_column("analyses", sa.Column("semantic_score", sa.Float(), nullable=True))


def downgrade():
    bind = op.get_bind()
    columns = {col["name"] for col in sa.inspect(bind).get_columns("analyses")}
    if "semantic_score" in columns:
        op.drop_column("analyses", "semantic_score")
