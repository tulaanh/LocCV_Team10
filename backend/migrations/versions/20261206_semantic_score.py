"""Ensure analyses.semantic_score exists after embedding branch merge."""
from alembic import context, op
import sqlalchemy as sa

revision = "20261206_semantic_score"
down_revision = "20261206_candidate_embeddings"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if context.is_offline_mode():
        if bind.dialect.name == "postgresql":
            op.execute("ALTER TABLE analyses ADD COLUMN IF NOT EXISTS semantic_score DOUBLE PRECISION")
        return
    columns = {col["name"] for col in sa.inspect(bind).get_columns("analyses")}
    if "semantic_score" not in columns:
        op.add_column("analyses", sa.Column("semantic_score", sa.Float(), nullable=True))


def downgrade():
    bind = op.get_bind()
    if context.is_offline_mode():
        return
    columns = {col["name"] for col in sa.inspect(bind).get_columns("analyses")}
    if "semantic_score" in columns:
        op.drop_column("analyses", "semantic_score")
