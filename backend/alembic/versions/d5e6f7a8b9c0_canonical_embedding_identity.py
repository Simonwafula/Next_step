"""EMB-01: canonical embedding identity and metadata registry.

Revision ID: d5e6f7a8b9c0
Revises: b9c0d1e2f3a4
Create Date: 2026-12-20

Adds the ``embedding_models`` metadata table with a single active canonical
model (``e5-small-v2`` v1, ``intfloat/e5-small-v2``, 384 dimensions) and removes
legacy stray ``intfloat/e5-small-v2`` rows from ``job_embeddings``. Affected
jobs are re-embedded under the canonical id by ``backfill-embeddings`` or the
next incremental embedding run.

The removed legacy rows are not restored on downgrade.
"""

from datetime import datetime

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "d5e6f7a8b9c0"
down_revision = "b9c0d1e2f3a4"
branch_labels = None
depends_on = None

CANONICAL_MODEL_NAME = "e5-small-v2"
CANONICAL_MODEL_VERSION = "v1"
CANONICAL_MODEL_HF_ID = "intfloat/e5-small-v2"
CANONICAL_MODEL_DIMENSION = 384
LEGACY_MODEL_ALIASES = ("intfloat/e5-small-v2",)


def upgrade() -> None:
    op.create_table(
        "embedding_models",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("version", sa.String(length=20), nullable=False),
        sa.Column("hf_model_id", sa.String(length=255), nullable=False),
        sa.Column("dimension", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("activated_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "uq_embedding_models_name",
        "embedding_models",
        ["name"],
        unique=True,
    )
    op.create_index(
        "uq_embedding_models_single_active",
        "embedding_models",
        ["is_active"],
        unique=True,
        postgresql_where=sa.text("is_active"),
        sqlite_where=sa.text("is_active = 1"),
    )

    now = datetime.utcnow()
    embedding_models = sa.table(
        "embedding_models",
        sa.column("id", sa.Integer()),
        sa.column("name", sa.String()),
        sa.column("version", sa.String()),
        sa.column("hf_model_id", sa.String()),
        sa.column("dimension", sa.Integer()),
        sa.column("is_active", sa.Boolean()),
        sa.column("notes", sa.Text()),
        sa.column("created_at", sa.DateTime()),
        sa.column("activated_at", sa.DateTime()),
    )
    op.bulk_insert(
        embedding_models,
        [
            {
                "id": 1,
                "name": CANONICAL_MODEL_NAME,
                "version": CANONICAL_MODEL_VERSION,
                "hf_model_id": CANONICAL_MODEL_HF_ID,
                "dimension": CANONICAL_MODEL_DIMENSION,
                "is_active": True,
                "notes": (
                    "Canonical active embedding model (EMB-01). "
                    "intfloat/e5-small-v2 via transformers; hash fallback is degraded."
                ),
                "created_at": now,
                "activated_at": now,
            }
        ],
    )

    bind = op.get_bind()
    if sa.inspect(bind).has_table("job_embeddings"):
        legacy_placeholders = ", ".join(
            f":alias_{index}" for index in range(len(LEGACY_MODEL_ALIASES))
        )
        bind.execute(
            sa.text(
                f"DELETE FROM job_embeddings "
                f"WHERE model_name IN ({legacy_placeholders})"
            ),
            {
                f"alias_{index}": alias
                for index, alias in enumerate(LEGACY_MODEL_ALIASES)
            },
        )


def downgrade() -> None:
    op.drop_index("uq_embedding_models_single_active", table_name="embedding_models")
    op.drop_index("uq_embedding_models_name", table_name="embedding_models")
    op.drop_table("embedding_models")
