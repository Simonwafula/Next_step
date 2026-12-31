"""Keep confirmed expiry separate from catalogue inclusion."""

from alembic import op
import sqlalchemy as sa

revision = "e3f4a5b6c7d8"
down_revision = "e2f3a4b5c6d7"
branch_labels = None
depends_on = None


def _columns() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("job_post"):
        return set()
    return {c["name"] for c in inspector.get_columns("job_post")}


def upgrade() -> None:
    columns = _columns()
    if not columns:
        return
    if "expiry_observed_at" not in columns:
        op.add_column(
            "job_post", sa.Column("expiry_observed_at", sa.DateTime(), nullable=True)
        )
    if "expiry_evidence" not in columns:
        op.add_column(
            "job_post", sa.Column("expiry_evidence", sa.Text(), nullable=True)
        )


def downgrade() -> None:
    columns = _columns()
    if columns:
        with op.batch_alter_table("job_post") as batch:
            for name in ("expiry_evidence", "expiry_observed_at"):
                if name in columns:
                    batch.drop_column(name)
