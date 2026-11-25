"""Allow multiple applications and identical CVs per job."""
from alembic import context, op
import sqlalchemy as sa

revision = "20261125_multi_applications"
down_revision = "20261125_hr_screening"
branch_labels = None
depends_on = None


def alter_unique_constraint(drop: bool):
    dialect = op.get_context().dialect.name
    if dialect != "sqlite":
        if drop:
            op.drop_constraint("uq_application_candidate_job", "applications", type_="unique")
        else:
            op.create_unique_constraint("uq_application_candidate_job", "applications", ["job_id", "candidate_id"])
        return
    connection = op.get_bind()
    with op.get_context().autocommit_block():
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.exec_driver_sql("BEGIN")
        try:
            with op.batch_alter_table("applications") as batch:
                if drop:
                    batch.drop_constraint("uq_application_candidate_job", type_="unique")
                else:
                    batch.create_unique_constraint("uq_application_candidate_job", ["job_id", "candidate_id"])
            connection.exec_driver_sql("COMMIT")
        except Exception:
            connection.exec_driver_sql("ROLLBACK")
            raise
        finally:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")


def upgrade():
    alter_unique_constraint(drop=True)


def downgrade():
    if not context.is_offline_mode():
        duplicates = op.get_bind().execute(sa.text(
            "SELECT count(*) FROM (SELECT job_id, candidate_id FROM applications "
            "WHERE candidate_id IS NOT NULL GROUP BY job_id, candidate_id HAVING count(*) > 1) AS duplicates"
        )).scalar()
        if duplicates:
            raise RuntimeError(
                "Có ứng viên nộp nhiều hồ sơ vào cùng một tin tuyển dụng; hãy xử lý dữ liệu trùng trước khi downgrade."
            )
    alter_unique_constraint(drop=False)
