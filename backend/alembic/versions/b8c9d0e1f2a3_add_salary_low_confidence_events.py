"""Persist low-confidence salary estimates (AUD-37).

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa

revision = "b8c9d0e1f2a3"
down_revision = "a7b8c9d0e1f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("salary_low_confidence_events"):
        return
    op.create_table(
        "salary_low_confidence_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("role_family", sa.String(120), nullable=True),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("seniority", sa.String(50), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("logged_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "ix_salary_low_confidence_events_logged_at",
        "salary_low_confidence_events",
        ["logged_at"],
    )


def downgrade() -> None:
    if sa.inspect(op.get_bind()).has_table("salary_low_confidence_events"):
        op.drop_table("salary_low_confidence_events")
