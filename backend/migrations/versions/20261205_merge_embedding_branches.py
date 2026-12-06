"""Merge the main and candidate-search migration branches."""

revision = "20261205_merge_embedding_branches"
down_revision = ("20261204_job_recommendations", "20261112_embeddings")
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
