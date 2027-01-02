"""Index the same cleaned-or-raw advert text used in guest search."""

from alembic import op
import sqlalchemy as sa

revision = "e4f5a6b7c8d9"
down_revision = "e3f4a5b6c7d8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    with op.get_context().autocommit_block():
        op.execute("""
            CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_job_post_advert_trgm
            ON job_post USING gin ((coalesce(description_clean, description_raw)) gin_trgm_ops)
        """)
        valid = op.get_bind().scalar(
            sa.text("""
            SELECT indisvalid FROM pg_index
            WHERE indexrelid = 'idx_job_post_advert_trgm'::regclass
              AND indrelid = 'job_post'::regclass
        """)
        )
        if not valid:
            raise RuntimeError(
                "Invalid idx_job_post_advert_trgm. Inspect before retrying."
            )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            op.execute("DROP INDEX CONCURRENTLY IF EXISTS idx_job_post_advert_trgm")
