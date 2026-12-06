"""Switch pgvector embedding columns to Jina 1024 dimensions."""
from alembic import op

revision = "20261207_jina_embeddings_1024"
down_revision = "20261206_semantic_score"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    op.execute("DELETE FROM cv_embeddings")
    op.execute("DELETE FROM job_embeddings")
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_cv_embeddings_vector")
        op.execute("DROP INDEX IF EXISTS ix_job_embeddings_vector")
        op.execute("ALTER TABLE cv_embeddings ALTER COLUMN embedding TYPE vector(1024)")
        op.execute("ALTER TABLE job_embeddings ALTER COLUMN embedding TYPE vector(1024)")
        op.execute("CREATE INDEX ix_cv_embeddings_vector ON cv_embeddings USING hnsw (embedding vector_cosine_ops)")
        op.execute("CREATE INDEX ix_job_embeddings_vector ON job_embeddings USING hnsw (embedding vector_cosine_ops)")


def downgrade():
    bind = op.get_bind()
    op.execute("DELETE FROM cv_embeddings")
    op.execute("DELETE FROM job_embeddings")
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_cv_embeddings_vector")
        op.execute("DROP INDEX IF EXISTS ix_job_embeddings_vector")
        op.execute("ALTER TABLE cv_embeddings ALTER COLUMN embedding TYPE vector(768)")
        op.execute("ALTER TABLE job_embeddings ALTER COLUMN embedding TYPE vector(768)")
        op.execute("CREATE INDEX ix_cv_embeddings_vector ON cv_embeddings USING hnsw (embedding vector_cosine_ops)")
        op.execute("CREATE INDEX ix_job_embeddings_vector ON job_embeddings USING hnsw (embedding vector_cosine_ops)")
