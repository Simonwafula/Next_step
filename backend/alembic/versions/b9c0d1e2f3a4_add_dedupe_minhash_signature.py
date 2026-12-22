"""Persist MinHash signatures on job_dedupe_map for incremental dedupe.

PIPE-02: rebuilding MinHash signatures from every baseline job description on
each dedupe run is O(corpus) hashing work. Store the 128-permutation signature
alongside the dedupe map row so later runs only load and index it.

Revision ID: b9c0d1e2f3a4
Revises: a8b9c0d1e2f3
Create Date: 2026-12-20
"""

from alembic import op
import sqlalchemy as sa


revision = "b9c0d1e2f3a4"
down_revision = "a8b9c0d1e2f3"
branch_labels = None
depends_on = None

COLUMN_NAME = "minhash_signature"


def _column_names(bind) -> set[str]:
    return {column["name"] for column in sa.inspect(bind).get_columns("job_dedupe_map")}


def upgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("job_dedupe_map"):
        return
    if COLUMN_NAME in _column_names(bind):
        return
    op.add_column(
        "job_dedupe_map",
        sa.Column(COLUMN_NAME, sa.LargeBinary(), nullable=True),
    )


def downgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("job_dedupe_map"):
        return
    if COLUMN_NAME not in _column_names(bind):
        return
    with op.batch_alter_table("job_dedupe_map") as batch_op:
        batch_op.drop_column(COLUMN_NAME)
