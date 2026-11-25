"""Allow an unresolved human review without inventing a score."""
from alembic import op
import sqlalchemy as sa

revision = "20261112_optional_review_score"
down_revision = "20261112_job_rubric"
branch_labels = None
depends_on = None


def set_nullable(nullable):
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("analysis_reviews") as batch:
            batch.alter_column("human_score", existing_type=sa.Float(), nullable=nullable)
    else:
        op.alter_column("analysis_reviews", "human_score", existing_type=sa.Float(), nullable=nullable)


def upgrade():
    set_nullable(True)


def downgrade():
    # Keep incomplete reviews intact instead of substituting a misleading zero.
    if op.get_bind().execute(sa.text("SELECT count(*) FROM analysis_reviews WHERE human_score IS NULL")).scalar():
        raise RuntimeError("Complete or remove unresolved reviews before downgrade; no scores were fabricated.")
    set_nullable(False)
