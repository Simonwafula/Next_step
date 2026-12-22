"""Make user_analytics.user_id nullable for public events (T-620).

Revision ID: 0f3a9b7d1b4d
Revises: 9c1d7c3b6a21
Create Date: 2026-02-10
"""

from alembic import op
import sqlalchemy as sa


revision = "0f3a9b7d1b4d"
down_revision = "9c1d7c3b6a21"
branch_labels = None
depends_on = None


def _alter_user_id(*, nullable: bool) -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("user_analytics") as batch_op:
            batch_op.alter_column(
                "user_id", existing_type=sa.Integer(), nullable=nullable
            )
    else:
        op.alter_column(
            "user_analytics",
            "user_id",
            existing_type=sa.Integer(),
            nullable=nullable,
        )


def upgrade() -> None:
    _alter_user_id(nullable=True)


def downgrade() -> None:
    _alter_user_id(nullable=False)
