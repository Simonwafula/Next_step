"""Allow SHA-256 job URL fingerprints alongside legacy hashes (M-07)."""

from alembic import op
import sqlalchemy as sa

revision = "d0e1f2a3b4c5"
down_revision = "c9d0e1f2a3b4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # SQLite does not enforce VARCHAR length. Avoid rebuilding a referenced table.
    if op.get_bind().dialect.name != "sqlite":
        op.alter_column(
            "job_post", "url_hash", existing_type=sa.String(32), type_=sa.String(64)
        )


def downgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        if op.get_bind().scalar(
            sa.text("SELECT 1 FROM job_post WHERE length(url_hash) > 32 LIMIT 1")
        ):
            raise RuntimeError(
                "Restore legacy job fingerprints before narrowing url_hash"
            )
        op.alter_column(
            "job_post", "url_hash", existing_type=sa.String(64), type_=sa.String(32)
        )
