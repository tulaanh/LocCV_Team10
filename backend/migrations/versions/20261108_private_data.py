"""Deny direct browser access to application tables; backend checks ownership."""
from alembic import op

revision = "20261108_private_data"
down_revision = "998875af2741"
branch_labels = None
depends_on = None
TABLES = ("users", "companies", "jobs", "cvs", "applications", "analyses", "saved_jobs", "ai_usage")


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            # No client policies: only the server DB connection accesses these tables.
            op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
