"""Allow CV text to be stored in the database without a storage object."""
from alembic import op
import sqlalchemy as sa

revision = "20261108_database_cv_text"
down_revision = "20261108_analysis_leases"
branch_labels = None
depends_on = None


def upgrade():
    set_storage_path_nullable(True)


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM cvs WHERE storage_path IS NULL LIMIT 1")).first():
        raise RuntimeError("Export database-only CVs to private storage before downgrading.")
    set_storage_path_nullable(False)


def set_storage_path_nullable(nullable):
    connection = op.get_bind()
    if connection.dialect.name != "sqlite":
        op.alter_column("cvs", "storage_path", existing_type=sa.String(500), nullable=nullable)
        return
    # SQLite rebuilds the table to change nullability. Existing applications reference it.
    with op.get_context().autocommit_block():
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.exec_driver_sql("BEGIN")
        try:
            with op.batch_alter_table("cvs") as batch:
                batch.alter_column("storage_path", existing_type=sa.String(500), nullable=nullable)
            connection.exec_driver_sql("COMMIT")
        except Exception:
            connection.exec_driver_sql("ROLLBACK")
            raise
        finally:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
