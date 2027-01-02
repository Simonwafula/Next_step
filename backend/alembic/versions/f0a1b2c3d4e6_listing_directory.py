"""Keep confirmed listing-to-directory redirects separate from expiry."""

from alembic import op
import sqlalchemy as sa

revision = "f0a1b2c3d4e6"
down_revision = "e4f5a6b7c8d9"
branch_labels = None
depends_on = None


def _columns():
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("job_post"):
        return set()
    return {col["name"] for col in inspector.get_columns("job_post")}


def upgrade() -> None:
    columns = _columns()
    if columns and "directory_observed_at" not in columns:
        op.add_column(
            "job_post", sa.Column("directory_observed_at", sa.DateTime(), nullable=True)
        )


def downgrade() -> None:
    if "directory_observed_at" in _columns():
        with op.batch_alter_table("job_post") as batch:
            batch.drop_column("directory_observed_at")
