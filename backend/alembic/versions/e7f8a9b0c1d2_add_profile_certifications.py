"""Add user_profiles.certifications (TODO-F02).

Nullable JSON list of certification names entered on the profile form. Rows
created before this revision read as NULL and are treated as an empty list.

Revision ID: e7f8a9b0c1d2
Revises: d0e1f2a3b4c5
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "e7f8a9b0c1d2"
down_revision = "d0e1f2a3b4c5"
branch_labels = None
depends_on = None


def _is_postgresql() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "user_profiles" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("user_profiles")}
    if "certifications" in existing:
        return
    column_type = postgresql.JSONB() if _is_postgresql() else sa.JSON()
    op.add_column(
        "user_profiles",
        sa.Column("certifications", column_type, nullable=True),
    )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "user_profiles" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("user_profiles")}
    if "certifications" not in existing:
        return
    with op.batch_alter_table("user_profiles") as batch_op:
        batch_op.drop_column("certifications")
