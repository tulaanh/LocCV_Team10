"""Add opt-in Gemini embeddings for recruiter candidate search."""
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

revision = "20261206_candidate_embeddings"
down_revision = "20261204_job_recommendations"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        embedding_type = Vector(768)
    else:
        embedding_type = sa.JSON()
    op.add_column(
        "cvs",
        sa.Column("discoverable", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_table(
        "cv_embeddings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("cv_id", sa.String(36), sa.ForeignKey("cvs.id", ondelete="CASCADE"),
                  nullable=False, unique=True),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("embedding", embedding_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_cv_embeddings_cv_id", "cv_embeddings", ["cv_id"], unique=True)
    op.create_table(
        "job_embeddings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("job_id", sa.String(100), sa.ForeignKey("jobs.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("embedding", embedding_type, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("job_id", "revision", "model",
                            name="uq_job_embedding_revision_model"),
    )
    op.create_index("ix_job_embeddings_job_id", "job_embeddings", ["job_id"])
    if bind.dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX ix_cv_embeddings_vector ON cv_embeddings "
            "USING hnsw (embedding vector_cosine_ops)"
        )
        op.execute(
            "CREATE INDEX ix_job_embeddings_vector ON job_embeddings "
            "USING hnsw (embedding vector_cosine_ops)"
        )
        for table in ("cv_embeddings", "job_embeddings"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
            op.execute(f"""
                DO $$
                BEGIN
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                        REVOKE ALL ON TABLE {table} FROM anon;
                    END IF;
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                        REVOKE ALL ON TABLE {table} FROM authenticated;
                    END IF;
                END $$;
            """)


def downgrade():
    op.drop_index("ix_job_embeddings_job_id", table_name="job_embeddings")
    op.drop_table("job_embeddings")
    op.drop_index("ix_cv_embeddings_cv_id", table_name="cv_embeddings")
    op.drop_table("cv_embeddings")
    op.drop_column("cvs", "discoverable")
