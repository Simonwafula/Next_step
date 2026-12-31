"""Track delivered job-alert matches for idempotent reruns (TODO-F03).

Revision ID: e1f2a3b4c5d6
Revises: e7f8a9b0c1d2
Create Date: 2026-12-29
"""

from alembic import op
import sqlalchemy as sa

revision = "e1f2a3b4c5d6"
down_revision = "e7f8a9b0c1d2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    # Partial SQLite migration fixtures may contain only the jobs catalogue.
    if op.get_bind().dialect.name == "sqlite" and not inspector.has_table("job_alerts"):
        return
    if "delivery_opted_in_at" not in {
        c["name"] for c in inspector.get_columns("job_alerts")
    }:
        op.add_column(
            "job_alerts",
            sa.Column("delivery_opted_in_at", sa.DateTime(), nullable=True),
        )
    if inspector.has_table("job_alert_delivery"):
        return
    op.create_table(
        "job_alert_delivery",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "alert_id",
            sa.Integer(),
            sa.ForeignKey("job_alerts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_post_id",
            sa.Integer(),
            sa.ForeignKey("job_post.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "notification_id",
            sa.Integer(),
            sa.ForeignKey("user_notifications.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("frequency", sa.String(50), nullable=False),
        sa.Column("notified_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_job_alert_delivery_alert_id", "job_alert_delivery", ["alert_id"]
    )
    op.create_index(
        "ix_job_alert_delivery_job_post_id", "job_alert_delivery", ["job_post_id"]
    )
    op.create_index(
        "uq_job_alert_delivery_alert_job",
        "job_alert_delivery",
        ["alert_id", "job_post_id"],
        unique=True,
    )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if op.get_bind().dialect.name == "sqlite" and not inspector.has_table("job_alerts"):
        return
    if inspector.has_table("job_alert_delivery"):
        op.drop_table("job_alert_delivery")
    if "delivery_opted_in_at" in {
        c["name"] for c in inspector.get_columns("job_alerts")
    }:
        with op.batch_alter_table("job_alerts") as batch:
            batch.drop_column("delivery_opted_in_at")
