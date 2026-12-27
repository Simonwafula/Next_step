import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
PREVIOUS_REVISION = "a8b9c0d1e2f3"


def _alembic_config(db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_dedupe_minhash_signature_migration_round_trip(
    expected_alembic_head, tmp_path, monkeypatch
):
    db_file = tmp_path / "dedupe_signature_migration.sqlite"
    con = sqlite3.connect(db_file)
    con.executescript(
        """
        CREATE TABLE job_dedupe_map (
            job_id INTEGER PRIMARY KEY,
            canonical_job_id INTEGER NOT NULL,
            similarity_score FLOAT NOT NULL
        );
        CREATE TABLE alembic_version (
            version_num VARCHAR(32) NOT NULL PRIMARY KEY
        );
        INSERT INTO alembic_version VALUES ('a8b9c0d1e2f3');
        INSERT INTO job_dedupe_map (job_id, canonical_job_id, similarity_score)
            VALUES (1, 1, 1.0);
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
        columns = {
            col["name"]: col for col in inspect(engine).get_columns("job_dedupe_map")
        }
        assert "minhash_signature" in columns
        assert columns["minhash_signature"]["nullable"] is True
        with engine.connect() as conn:
            version = conn.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            assert version == expected_alembic_head
            existing = conn.execute(
                text("SELECT job_id, minhash_signature FROM job_dedupe_map")
            ).one()
            assert existing.job_id == 1
            assert existing.minhash_signature is None
            conn.execute(
                text(
                    "UPDATE job_dedupe_map SET minhash_signature = :sig "
                    "WHERE job_id = 1"
                ),
                {"sig": b"abc"},
            )
            conn.commit()
            stored = conn.execute(
                text("SELECT minhash_signature FROM job_dedupe_map WHERE job_id = 1")
            ).scalar_one()
            assert bytes(stored) == b"abc"

        # Upgrade is idempotent even if the column already exists.
        command.upgrade(cfg, "head")

        command.downgrade(cfg, PREVIOUS_REVISION)
        columns = {col["name"] for col in inspect(engine).get_columns("job_dedupe_map")}
        assert "minhash_signature" not in columns

        command.upgrade(cfg, "head")
        columns = {col["name"] for col in inspect(engine).get_columns("job_dedupe_map")}
        assert "minhash_signature" in columns
    finally:
        engine.dispose()
