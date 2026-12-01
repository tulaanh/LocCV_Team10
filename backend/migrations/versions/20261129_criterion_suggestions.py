"""Store the private, precomputed criterion index by industry."""
import sqlalchemy as sa
from alembic import op

revision = "20261129_criterion_suggestions"
down_revision = "20261126_merge_notifications"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "criterion_suggestion_indexes",
        sa.Column("industry", sa.String(240), primary_key=True),
        sa.Column("total_jobs", sa.Integer(), nullable=False),
        sa.Column("model_version", sa.String(120), nullable=False),
        sa.Column("items", sa.JSON(), nullable=False),
        sa.Column("vectors", sa.LargeBinary(), nullable=False),
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE criterion_suggestion_indexes ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON TABLE criterion_suggestion_indexes FROM PUBLIC")
        op.execute("""
            DO $$
            DECLARE api_role text;
            BEGIN
                FOR api_role IN SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated', 'service_role')
                LOOP
                    EXECUTE format('REVOKE ALL ON TABLE criterion_suggestion_indexes FROM %I', api_role);
                END LOOP;
            END;
            $$
        """)


def downgrade():
    op.drop_table("criterion_suggestion_indexes")
