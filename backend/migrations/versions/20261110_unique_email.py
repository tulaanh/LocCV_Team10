"""Enforce one local account per email, ignoring case and outer spaces."""
from alembic import context, op
import sqlalchemy as sa

revision = "20261110_unique_email"
down_revision = ("20261109_analysis_debug_output", "20261108_database_cv_text")
branch_labels = None
depends_on = None


def upgrade():
    if not context.is_offline_mode():
        connection = op.get_bind()
        duplicates = connection.execute(sa.text(
            "SELECT count(*) FROM (SELECT lower(trim(email)) FROM users "
            "GROUP BY lower(trim(email)) HAVING count(*) > 1) AS duplicates"
        )).scalar()
        if duplicates:
            raise RuntimeError(
                "Có email trùng trong users. Hãy đối chiếu tài khoản và hồ sơ liên quan "
                "trước khi chạy lại migration; dữ liệu chưa bị xóa hoặc gộp tự động."
            )
    op.create_index("uq_users_normalized_email", "users", [sa.text("lower(trim(email))")], unique=True)


def downgrade():
    op.drop_index("uq_users_normalized_email", table_name="users")
