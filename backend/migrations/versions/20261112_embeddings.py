"""Add Gemini embeddings backed by Supabase pgvector."""
from alembic import context, op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

revision = "20261112_embeddings"
down_revision = "20261108_analysis_leases"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        embedding_type = Vector(768)
    else:
        embedding_type = sa.JSON()
    op.create_table(
        "cv_embeddings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("cv_id", sa.String(36), sa.ForeignKey("cvs.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("embedding", embedding_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_cv_embeddings_cv_id", "cv_embeddings", ["cv_id"], unique=True)
    op.create_table(
        "job_embeddings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(100), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("embedding", embedding_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("job_id", "revision", "model", name="uq_job_embedding_revision_model"),
    )
    op.create_index("ix_job_embeddings_job_id", "job_embeddings", ["job_id"])
    if context.is_offline_mode():
        op.add_column("analyses", sa.Column("semantic_score", sa.Float(), nullable=True))
    else:
        columns = {col["name"] for col in sa.inspect(bind).get_columns("analyses")}
        if "semantic_score" not in columns:
            op.add_column("analyses", sa.Column("semantic_score", sa.Float(), nullable=True))
    if bind.dialect.name == "postgresql":
        op.execute("CREATE INDEX ix_cv_embeddings_vector ON cv_embeddings USING hnsw (embedding vector_cosine_ops)")
        op.execute("CREATE INDEX ix_job_embeddings_vector ON job_embeddings USING hnsw (embedding vector_cosine_ops)")


def downgrade():
    bind = op.get_bind()
    if context.is_offline_mode():
        op.drop_column("analyses", "semantic_score")
    else:
        columns = {col["name"] for col in sa.inspect(bind).get_columns("analyses")}
        if "semantic_score" in columns:
            op.drop_column("analyses", "semantic_score")
    op.drop_index("ix_job_embeddings_job_id", table_name="job_embeddings")
    op.drop_table("job_embeddings")
    op.drop_index("ix_cv_embeddings_cv_id", table_name="cv_embeddings")
    op.drop_table("cv_embeddings")
