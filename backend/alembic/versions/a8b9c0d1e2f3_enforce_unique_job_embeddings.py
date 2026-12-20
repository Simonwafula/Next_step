"""Enforce one embedding per job and model; merge Alembic heads.

The old schema allowed duplicate ``(job_id, model_name)`` rows, which made
incremental refreshes and search results nondeterministic. Existing duplicates
keep the newest row (highest id) before the unique index is created.

Revision ID: a8b9c0d1e2f3
Revises: f6a7b8c9d0e1, 7e3a2b1c8d5f
Create Date: 2026-12-20
"""

from alembic import op
import sqlalchemy as sa

revision = "a8b9c0d1e2f3"
down_revision = ("f6a7b8c9d0e1", "7e3a2b1c8d5f")
branch_labels = None
depends_on = None

UNIQUE_INDEX = "uq_job_embeddings_job_model"
MODEL_INDEX = "ix_job_embeddings_model_name"


def _index_names(bind) -> set[str]:
    return {idx["name"] for idx in sa.inspect(bind).get_indexes("job_embeddings")}


def upgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("job_embeddings"):
        return

    op.execute(
        sa.text(
            "DELETE FROM job_embeddings "
            "WHERE id NOT IN ("
            "SELECT MAX(id) FROM job_embeddings GROUP BY job_id, model_name"
            ")"
        )
    )

    index_names = _index_names(bind)
    if UNIQUE_INDEX not in index_names:
        op.create_index(
            UNIQUE_INDEX,
            "job_embeddings",
            ["job_id", "model_name"],
            unique=True,
        )

    if MODEL_INDEX not in _index_names(bind):
        op.create_index(
            MODEL_INDEX,
            "job_embeddings",
            ["model_name"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("job_embeddings"):
        return

    index_names = _index_names(bind)
    if MODEL_INDEX in index_names:
        op.drop_index(MODEL_INDEX, table_name="job_embeddings")
    if UNIQUE_INDEX in index_names:
        op.drop_index(UNIQUE_INDEX, table_name="job_embeddings")
