import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

BACKEND_DIR = Path(__file__).resolve().parents[1]
MERGE_REVISION = "a8b9c0d1e2f3"


def _alembic_config(db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_embedding_unique_migration_round_trip(
    expected_alembic_head, tmp_path, monkeypatch
):
    db_file = tmp_path / "embedding_migration.sqlite"
    con = sqlite3.connect(db_file)
    con.executescript(
        """
        CREATE TABLE job_post (id INTEGER PRIMARY KEY);
        CREATE TABLE job_embeddings (
            id INTEGER PRIMARY KEY,
            job_id INTEGER NOT NULL,
            model_name VARCHAR(100) NOT NULL,
            vector_json JSON
        );
        CREATE TABLE alembic_version (
            version_num VARCHAR(32) NOT NULL PRIMARY KEY
        );
        INSERT INTO alembic_version
            VALUES ('f6a7b8c9d0e1'), ('7e3a2b1c8d5f');
        INSERT INTO job_post VALUES (1);
        INSERT INTO job_embeddings (id, job_id, model_name, vector_json)
            VALUES
                (10, 1, 'e5-small-v2', '[1]'),
                (11, 1, 'e5-small-v2', '[2]'),
                (12, 1, 'other-model', '[3]');
        """
    )
    con.commit()
    con.close()

    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    cfg = _alembic_config(db_url)

    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    try:
        indexes = {
            idx["name"]: idx for idx in inspect(engine).get_indexes("job_embeddings")
        }
        assert indexes["uq_job_embeddings_job_model"]["unique"] == 1
        assert indexes["uq_job_embeddings_job_model"]["column_names"] == [
            "job_id",
            "model_name",
        ]
        assert "ix_job_embeddings_model_name" in indexes

        with engine.connect() as conn:
            rows = (
                conn.execute(text("SELECT id FROM job_embeddings ORDER BY id"))
                .scalars()
                .all()
            )
            assert rows == [11, 12]
            versions = (
                conn.execute(text("SELECT version_num FROM alembic_version"))
                .scalars()
                .all()
            )
            assert versions == [expected_alembic_head]

        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO job_embeddings (job_id, model_name, vector_json) "
                        "VALUES (1, 'e5-small-v2', '[4]')"
                    )
                )

        # Downgrade drops the indexes and re-allows a duplicate row.
        command.downgrade(cfg, "f6a7b8c9d0e1")
        assert inspect(engine).get_indexes("job_embeddings") == []
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO job_embeddings (job_id, model_name, vector_json) "
                    "VALUES (1, 'e5-small-v2', '[4]')"
                )
            )

        # Re-upgrade deduplicates again and restores both indexes.
        command.upgrade(cfg, "head")
        indexes = {
            idx["name"]: idx for idx in inspect(engine).get_indexes("job_embeddings")
        }
        assert indexes["uq_job_embeddings_job_model"]["unique"] == 1
        assert "ix_job_embeddings_model_name" in indexes
        with engine.connect() as conn:
            e5_count = conn.execute(
                text(
                    "SELECT COUNT(*) FROM job_embeddings "
                    "WHERE job_id = 1 AND model_name = 'e5-small-v2'"
                )
            ).scalar_one()
            assert e5_count == 1
    finally:
        engine.dispose()
