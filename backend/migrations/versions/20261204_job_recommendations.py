"""Add private career profiles, recommendation data and optional job metadata."""
from alembic import op
import sqlalchemy as sa

revision = "20261204_job_recommendations"
down_revision = "20261130_skill_suggestions"
branch_labels = None
depends_on = None

TABLES = ("career_profiles", "job_recommendation_vectors", "recommendation_dismissals")


def upgrade():
    op.add_column("jobs", sa.Column("work_mode", sa.String(10)))
    op.add_column("jobs", sa.Column("salary_min", sa.Integer()))
    op.add_column("jobs", sa.Column("salary_max", sa.Integer()))
    op.add_column("jobs", sa.Column("expires_on", sa.Date()))
    op.add_column("jobs", sa.Column("recommendation_key", sa.String(36)))
    op.create_index("ix_jobs_open_expiry", "jobs", ["is_open", "expires_on"])
    op.create_table(
        "career_profiles",
        sa.Column("candidate_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("embedding_allowed", sa.Boolean(), nullable=False),
        sa.Column("embedding_version", sa.String(120)),
        sa.Column("embedding_hash", sa.String(64)),
        sa.Column("embedding", sa.LargeBinary()),
    )
    op.create_index("ix_career_profiles_embedding_allowed", "career_profiles", ["embedding_allowed"])
    op.create_table(
        "job_recommendation_vectors",
        sa.Column("job_id", sa.String(100), sa.ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("version", sa.String(120), nullable=False),
        sa.Column("source_key", sa.String(36)),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("embedding", sa.LargeBinary(), nullable=False),
    )
    op.create_table(
        "recommendation_dismissals",
        sa.Column("candidate_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("job_id", sa.String(100), sa.ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_index("ix_recommendation_dismissals_job_id", "recommendation_dismissals", ["job_id"])
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
            # Supabase roles are absent on stock PostgreSQL.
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
    for table in reversed(TABLES):
        op.drop_table(table)
    op.drop_index("ix_jobs_open_expiry", table_name="jobs")
    for column in ("recommendation_key", "expires_on", "salary_max", "salary_min", "work_mode"):
        op.drop_column("jobs", column)
