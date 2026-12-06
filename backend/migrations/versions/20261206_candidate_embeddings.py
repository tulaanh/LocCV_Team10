"""Add opt-in Gemini embeddings for recruiter candidate search."""
from alembic import op
import sqlalchemy as sa

revision = "20261206_candidate_embeddings"
down_revision = "20261205_merge_embedding_branches"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    op.add_column(
        "cvs",
        sa.Column("discoverable", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    if bind.dialect.name == "postgresql":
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
    op.drop_column("cvs", "discoverable")
