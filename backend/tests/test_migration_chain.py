"""PIPE-05: fresh migration chain upgrade/downgrade and single-head checks."""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _alembic_config(db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_script_directory_has_one_head(
    expected_alembic_head,
):
    cfg = _alembic_config("sqlite://")
    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == [expected_alembic_head]


def test_fresh_sqlite_upgrade_downgrade_round_trip(
    expected_alembic_head, tmp_path, monkeypatch
):
    db_file = tmp_path / "fresh_chain.sqlite"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    cfg = _alembic_config(db_url)

    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {
            "job_post",
            "job_dedupe_map",
            "job_embeddings",
            "embedding_models",
            "payment_orders",
            "salary_low_confidence_events",
            "consumed_refresh_tokens",
            "candidate_evidence",
            "assessment_session",
            "employer_account",
            "job_alert_delivery",
            "account_deletion_requests",
        } <= tables

        assert {"expiry_observed_at", "expiry_evidence", "directory_observed_at"} <= {
            c["name"] for c in inspector.get_columns("job_post")
        }
        assert "certifications" in {
            c["name"] for c in inspector.get_columns("user_profiles")
        }
        assert "delivery_opted_in_at" in {
            c["name"] for c in inspector.get_columns("job_alerts")
        }
        assert "token_version" in {
            col["name"] for col in inspector.get_columns("users")
        }

        dedupe_columns = {
            col["name"] for col in inspector.get_columns("job_dedupe_map")
        }
        assert "minhash_signature" in dedupe_columns
        assert {"status", "reviewed_at", "reviewed_by"} <= dedupe_columns

        embedding_indexes = {
            idx["name"]: idx for idx in inspector.get_indexes("job_embeddings")
        }
        assert embedding_indexes["uq_job_embeddings_job_model"]["unique"] == 1
        assert "ix_job_embeddings_model_name" in embedding_indexes

        embedding_model_indexes = {
            idx["name"]: idx for idx in inspector.get_indexes("embedding_models")
        }
        assert embedding_model_indexes["uq_embedding_models_name"]["unique"] == 1
        assert (
            embedding_model_indexes["uq_embedding_models_single_active"]["unique"] == 1
        )

        with engine.connect() as conn:
            active_models = conn.execute(
                text(
                    "SELECT name, version, hf_model_id, dimension, is_active "
                    "FROM embedding_models"
                )
            ).all()
            assert active_models == [
                ("e5-small-v2", "v1", "intfloat/e5-small-v2", 384, True)
            ]
            versions = (
                conn.execute(text("SELECT version_num FROM alembic_version"))
                .scalars()
                .all()
            )
            assert versions == [expected_alembic_head]

        command.downgrade(cfg, "base")
        remaining = set(inspect(engine).get_table_names())
        assert "job_post" not in remaining
        assert "job_embeddings" not in remaining
        assert "embedding_models" not in remaining
        assert "alembic_version" in remaining

        command.upgrade(cfg, "head")
        inspector = inspect(engine)
        assert "job_post" in inspector.get_table_names()
        with engine.connect() as conn:
            version = conn.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            assert version == expected_alembic_head
    finally:
        engine.dispose()
