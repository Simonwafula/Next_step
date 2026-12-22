"""Add dedup review status and moderation fields.

Revision ID: 7e3a2b1c8d5f
Revises: 6d2f1c9a0b3e
Create Date: 2026-02-12
"""

from alembic import op
import sqlalchemy as sa


revision = "7e3a2b1c8d5f"
down_revision = "6d2f1c9a0b3e"
branch_labels = None
depends_on = None


def _add_column(table: str, column: sa.Column) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table(table) as batch_op:
            batch_op.add_column(column)
    else:
        op.add_column(table, column)


def _drop_column(table: str, name: str) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_column(name)
    else:
        op.drop_column(table, name)


def upgrade() -> None:
    # JobDedupeMap: add review tracking columns
    _add_column(
        "job_dedupe_map",
        sa.Column(
            "status",
            sa.String(20),
            nullable=False,
            server_default="pending",
        ),
    )
    _add_column(
        "job_dedupe_map",
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
    )
    _add_column(
        "job_dedupe_map",
        sa.Column(
            "reviewed_by",
            sa.Integer(),
            sa.ForeignKey("users.id", name="fk_job_dedupe_map_reviewed_by_users"),
            nullable=True,
        ),
    )
    op.create_index("ix_job_dedupe_map_status", "job_dedupe_map", ["status"])

    # CompanyReview: add moderation workflow columns
    _add_column(
        "company_reviews",
        sa.Column(
            "moderation_status",
            sa.String(20),
            nullable=False,
            server_default="pending",
        ),
    )
    _add_column(
        "company_reviews",
        sa.Column("moderated_at", sa.DateTime(), nullable=True),
    )
    _add_column(
        "company_reviews",
        sa.Column(
            "moderated_by",
            sa.Integer(),
            sa.ForeignKey("users.id", name="fk_company_reviews_moderated_by_users"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_company_reviews_moderation_status",
        "company_reviews",
        ["moderation_status"],
    )


def downgrade() -> None:
    op.drop_index("ix_company_reviews_moderation_status", "company_reviews")
    _drop_column("company_reviews", "moderated_by")
    _drop_column("company_reviews", "moderated_at")
    _drop_column("company_reviews", "moderation_status")

    op.drop_index("ix_job_dedupe_map_status", "job_dedupe_map")
    _drop_column("job_dedupe_map", "reviewed_by")
    _drop_column("job_dedupe_map", "reviewed_at")
    _drop_column("job_dedupe_map", "status")
