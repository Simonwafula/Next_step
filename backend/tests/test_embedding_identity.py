"""EMB-01: canonical embedding identity, metadata registry, and backfill."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from typer.testing import CliRunner

from app.db.models import EmbeddingModel, JobEmbedding, JobPost
from app.ml import embeddings as embeddings_mod
from app.ml.model_registry import (
    CANONICAL_EMBEDDING_DIM,
    CANONICAL_EMBEDDING_MODEL_HF,
    CANONICAL_EMBEDDING_MODEL_SHORT,
    CANONICAL_EMBEDDING_MODEL_VERSION,
    LEGACY_EMBEDDING_MODEL_ALIASES,
    get_active_embedding_model,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]
PREVIOUS_REVISION = "b9c0d1e2f3a4"


def _alembic_config(db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _add_job(
    db,
    job_id: int,
    *,
    title: str | None = "Data Analyst",
    description: str | None = "Analyse data with SQL and Python",
    is_active: bool = True,
) -> JobPost:
    job = JobPost(
        id=job_id,
        source="test",
        url=f"https://example.com/jobs/{job_id}",
        url_hash=f"hash-{job_id}",
        title_raw=title if title is not None else "Untitled",
        description_raw=description,
        is_active=is_active,
    )
    db.add(job)
    return job


def _add_embedding(
    db,
    job_id: int,
    model_name: str,
    vector: list[float] | None = None,
) -> JobEmbedding:
    if vector is None:
        vector = [1.0] + [0.0] * (CANONICAL_EMBEDDING_DIM - 1)
    emb = JobEmbedding(job_id=job_id, model_name=model_name, vector_json=vector)
    db.add(emb)
    return emb


def _fake_vectors(texts: list[str]) -> list[list[float]]:
    return [
        [float(index + 1)] + [0.0] * (CANONICAL_EMBEDDING_DIM - 1)
        for index, _ in enumerate(texts)
    ]


def test_active_embedding_model_defaults_to_canonical_registry():
    metadata = get_active_embedding_model()
    assert metadata["name"] == CANONICAL_EMBEDDING_MODEL_SHORT
    assert metadata["version"] == CANONICAL_EMBEDDING_MODEL_VERSION
    assert metadata["hf_model_id"] == CANONICAL_EMBEDDING_MODEL_HF
    assert metadata["dimension"] == CANONICAL_EMBEDDING_DIM
    assert metadata["source"] == "algorithm_registry"


def test_get_active_embedding_model_prefers_db_metadata(db_session_factory):
    db = db_session_factory()
    db.add(
        EmbeddingModel(
            name=CANONICAL_EMBEDDING_MODEL_SHORT,
            version=CANONICAL_EMBEDDING_MODEL_VERSION,
            hf_model_id=CANONICAL_EMBEDDING_MODEL_HF,
            dimension=CANONICAL_EMBEDDING_DIM,
            is_active=True,
        )
    )
    db.add(
        EmbeddingModel(
            name="candidate-model",
            version="v2",
            hf_model_id="example/candidate",
            dimension=384,
            is_active=False,
        )
    )
    db.commit()

    metadata = get_active_embedding_model(db)
    assert metadata["name"] == CANONICAL_EMBEDDING_MODEL_SHORT
    assert metadata["source"] == "embedding_models"

    active = db.query(EmbeddingModel).filter_by(is_active=True).one()
    active.is_active = False
    db.flush()
    candidate = db.query(EmbeddingModel).filter_by(name="candidate-model").one()
    candidate.is_active = True
    db.commit()
    assert get_active_embedding_model(db)["name"] == "candidate-model"
    db.close()


def test_embedding_models_allows_only_one_active_row(db_session_factory):
    db = db_session_factory()
    db.add(
        EmbeddingModel(
            name="model-a",
            version="v1",
            hf_model_id="example/a",
            dimension=384,
            is_active=True,
        )
    )
    db.commit()
    db.add(
        EmbeddingModel(
            name="model-b",
            version="v1",
            hf_model_id="example/b",
            dimension=384,
            is_active=True,
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    db.add(
        EmbeddingModel(
            name="model-b",
            version="v1",
            hf_model_id="example/b",
            dimension=384,
            is_active=False,
        )
    )
    db.commit()
    assert db.query(EmbeddingModel).count() == 2
    with pytest.raises(IntegrityError):
        db.add(
            EmbeddingModel(
                name="model-a",
                version="v2",
                hf_model_id="example/a",
                dimension=384,
                is_active=False,
            )
        )
        db.commit()
    db.rollback()
    db.close()


def test_ensure_canonical_embedding_model_creates_and_reactivates(
    db_session_factory,
):
    db = db_session_factory()
    first = embeddings_mod.ensure_canonical_embedding_model(db)
    db.commit()
    assert first.name == CANONICAL_EMBEDDING_MODEL_SHORT
    assert first.is_active is True
    second = embeddings_mod.ensure_canonical_embedding_model(db)
    db.commit()
    assert second.id == first.id
    assert db.query(EmbeddingModel).count() == 1

    first.is_active = False
    db.flush()
    db.add(
        EmbeddingModel(
            name="other-active",
            version="v9",
            hf_model_id="example/other",
            dimension=384,
            is_active=True,
        )
    )
    db.commit()
    restored = embeddings_mod.ensure_canonical_embedding_model(db)
    db.commit()
    assert restored.name == CANONICAL_EMBEDDING_MODEL_SHORT
    assert restored.is_active is True
    assert (
        db.query(EmbeddingModel).filter_by(name="other-active").one().is_active is False
    )
    db.close()


def test_embedding_coverage_counts_active_usable_canonical_rows(
    db_session_factory,
):
    db = db_session_factory()
    _add_job(db, 1, description="Has canonical embedding")
    _add_job(db, 2, description="Missing canonical embedding")
    _add_job(db, 3, title="Title only", description=None)
    _add_job(db, 4, description="Inactive job", is_active=False)
    _add_job(db, 5, description="Legacy alias embedding")
    db.flush()
    _add_embedding(db, 1, CANONICAL_EMBEDDING_MODEL_SHORT)
    _add_embedding(db, 4, CANONICAL_EMBEDDING_MODEL_SHORT)
    _add_embedding(db, 5, LEGACY_EMBEDDING_MODEL_ALIASES[0])
    db.commit()

    coverage = embeddings_mod.embedding_coverage(db)
    assert coverage["model"]["name"] == CANONICAL_EMBEDDING_MODEL_SHORT
    assert coverage["total_active_jobs"] == 4
    assert coverage["usable_active_jobs"] == 3
    assert coverage["embedded_usable_jobs"] == 1
    assert coverage["missing_usable_jobs"] == 2
    assert coverage["legacy_alias_rows"] == 1
    assert coverage["rows_by_model"] == {
        CANONICAL_EMBEDDING_MODEL_SHORT: 2,
        LEGACY_EMBEDDING_MODEL_ALIASES[0]: 1,
    }
    assert coverage["coverage_pct"] == pytest.approx(33.33)
    db.close()


def test_backfill_dry_run_reports_without_mutating(db_session_factory):
    db = db_session_factory()
    _add_job(db, 1, description="Already embedded")
    _add_job(db, 2, description="Missing embedding")
    _add_job(db, 3, description="Legacy row")
    db.flush()
    _add_embedding(db, 1, CANONICAL_EMBEDDING_MODEL_SHORT)
    _add_embedding(db, 3, LEGACY_EMBEDDING_MODEL_ALIASES[0])
    db.commit()

    result = embeddings_mod.backfill_canonical_embeddings(db, apply=False)
    assert result["status"] == "dry_run"
    assert result["dry_run"] is True
    assert result["legacy_alias_rows_found"] == 1
    assert result["legacy_alias_job_ids"] == [3]
    assert result["legacy_alias_rows_deleted"] == 0
    assert result["processed"] == 0
    assert result["before"]["missing_usable_jobs"] == 2
    assert db.query(EmbeddingModel).count() == 0
    assert db.query(JobEmbedding).count() == 2
    assert (
        db.query(JobEmbedding)
        .filter_by(model_name=LEGACY_EMBEDDING_MODEL_ALIASES[0])
        .count()
        == 1
    )
    db.close()


def test_backfill_apply_removes_legacy_and_reembeds_under_canonical(
    db_session_factory, monkeypatch
):
    db = db_session_factory()
    _add_job(db, 1, title="Existing", description="Already canonical")
    _add_job(db, 2, title="Legacy", description="Was stored with legacy name")
    _add_job(db, 3, title="Fresh", description="Needs canonical embedding")
    _add_job(db, 4, title="Hidden", description="Inactive job", is_active=False)
    _add_job(db, 5, title="No description", description=None)
    db.flush()
    existing = [0.25] * CANONICAL_EMBEDDING_DIM
    _add_embedding(db, 1, CANONICAL_EMBEDDING_MODEL_SHORT, existing)
    _add_embedding(db, 2, LEGACY_EMBEDDING_MODEL_ALIASES[0])
    db.commit()

    seen_texts: list[str] = []

    def fake_generate(texts):
        seen_texts.extend(texts)
        return _fake_vectors(texts)

    monkeypatch.setattr(embeddings_mod, "generate_embeddings", fake_generate)

    result = embeddings_mod.backfill_canonical_embeddings(db, apply=True, batch_size=2)
    assert result["status"] == "success"
    assert result["applied"] is True
    assert result["legacy_alias_rows_deleted"] == 1
    assert result["processed"] == 2
    assert result["remaining_usable_missing"] == 0
    assert result["coverage_pct"] == 100.0
    assert result["after"]["embedded_usable_jobs"] == 3
    assert result["after"]["legacy_alias_rows"] == 0
    assert result["after"]["rows_by_model"] == {CANONICAL_EMBEDDING_MODEL_SHORT: 3}
    assert len(seen_texts) == 2
    assert "passage: Legacy Was stored with legacy name" in seen_texts
    assert "passage: Fresh Needs canonical embedding" in seen_texts

    rows = {emb.job_id: emb for emb in db.query(JobEmbedding).all()}
    assert set(rows) == {1, 2, 3}
    assert rows[1].model_name == CANONICAL_EMBEDDING_MODEL_SHORT
    assert rows[1].vector_json == existing
    assert rows[2].model_name == CANONICAL_EMBEDDING_MODEL_SHORT
    assert rows[3].model_name == CANONICAL_EMBEDDING_MODEL_SHORT
    assert db.query(JobEmbedding).filter_by(job_id=4).count() == 0
    assert db.query(JobEmbedding).filter_by(job_id=5).count() == 0
    metadata = db.query(EmbeddingModel).filter_by(is_active=True).one()
    assert metadata.name == CANONICAL_EMBEDDING_MODEL_SHORT
    assert metadata.version == CANONICAL_EMBEDDING_MODEL_VERSION

    seen_texts.clear()
    rerun = embeddings_mod.backfill_canonical_embeddings(db, apply=True)
    assert rerun["processed"] == 0
    assert seen_texts == []
    assert rerun["coverage_pct"] == 100.0
    db.close()


def test_backfill_apply_respects_limit(db_session_factory, monkeypatch):
    db = db_session_factory()
    for job_id in range(1, 4):
        _add_job(db, job_id, description=f"Job {job_id} description")
    db.commit()
    monkeypatch.setattr(
        embeddings_mod,
        "generate_embeddings",
        lambda texts: _fake_vectors(texts),
    )

    first = embeddings_mod.backfill_canonical_embeddings(
        db, apply=True, batch_size=2, limit=2
    )
    assert first["processed"] == 2
    assert first["remaining_usable_missing"] == 1
    assert db.query(JobEmbedding).count() == 2

    second = embeddings_mod.backfill_canonical_embeddings(db, apply=True)
    assert second["processed"] == 1
    assert second["remaining_usable_missing"] == 0
    assert db.query(JobEmbedding).count() == 3
    db.close()


def test_search_uses_metadata_model_and_ignores_legacy_vectors(
    db_session_factory, monkeypatch
):
    from app.services import search as search_mod

    db = db_session_factory()
    _add_job(db, 1, title="Data Analyst", description="Analyse data")
    _add_job(db, 2, title="Data Analyst", description="Legacy vector only")
    db.flush()
    _add_embedding(db, 1, CANONICAL_EMBEDDING_MODEL_SHORT)
    _add_embedding(db, 2, LEGACY_EMBEDDING_MODEL_ALIASES[0])
    db.commit()

    monkeypatch.setattr(search_mod, "is_hash_fallback_active", lambda: False)
    monkeypatch.setattr(
        search_mod,
        "embed_query",
        lambda text: [1.0] + [0.0] * (CANONICAL_EMBEDDING_DIM - 1),
    )

    payload = search_mod.search_jobs(db, q="data analyst", limit=5, offset=0)
    assert payload["embedding_model"]["name"] == CANONICAL_EMBEDDING_MODEL_SHORT
    assert payload["embedding_model"]["version"] == CANONICAL_EMBEDDING_MODEL_VERSION
    assert payload["embedding_model"]["dimension"] == CANONICAL_EMBEDDING_DIM
    by_id = {item["id"]: item for item in payload["results"]}
    assert by_id[1]["similarity_score"] == pytest.approx(100.0)
    assert by_id[2]["similarity_score"] in (None, 0.0)
    db.close()


def test_embedding_identity_migration_round_trip(
    expected_alembic_head, tmp_path, monkeypatch
):
    db_file = tmp_path / "embedding_identity_migration.sqlite"
    con = sqlite3.connect(db_file)
    con.executescript(
        """
        CREATE TABLE job_embeddings (
            id INTEGER PRIMARY KEY,
            job_id INTEGER NOT NULL,
            model_name VARCHAR(100) NOT NULL,
            vector_json JSON
        );
        CREATE TABLE alembic_version (
            version_num VARCHAR(32) NOT NULL PRIMARY KEY
        );
        INSERT INTO alembic_version VALUES ('b9c0d1e2f3a4');
        INSERT INTO job_embeddings (id, job_id, model_name, vector_json) VALUES
            (1, 1, 'e5-small-v2', '[1]'),
            (2, 2, 'intfloat/e5-small-v2', '[2]'),
            (3, 3, 'other-model', '[3]');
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
        inspector = inspect(engine)
        assert "embedding_models" in inspector.get_table_names()
        index_names = {idx["name"] for idx in inspector.get_indexes("embedding_models")}
        assert {
            "uq_embedding_models_name",
            "uq_embedding_models_single_active",
        } <= index_names

        with engine.connect() as conn:
            active = conn.execute(
                text(
                    "SELECT name, version, hf_model_id, dimension, is_active "
                    "FROM embedding_models WHERE is_active = 1"
                )
            ).all()
            assert active == [("e5-small-v2", "v1", "intfloat/e5-small-v2", 384, True)]
            rows = (
                conn.execute(text("SELECT id FROM job_embeddings ORDER BY id"))
                .scalars()
                .all()
            )
            assert rows == [1, 3]
            version = conn.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            assert version == expected_alembic_head

        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO embedding_models "
                        "(name, version, hf_model_id, dimension, is_active, "
                        "created_at) VALUES ('other', 'v1', 'example/other', "
                        "384, 1, CURRENT_TIMESTAMP)"
                    )
                )
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO embedding_models "
                    "(name, version, hf_model_id, dimension, is_active, "
                    "created_at) VALUES ('other', 'v1', 'example/other', "
                    "384, 0, CURRENT_TIMESTAMP)"
                )
            )

        command.downgrade(cfg, PREVIOUS_REVISION)
        inspector = inspect(engine)
        assert "embedding_models" not in inspector.get_table_names()
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO job_embeddings (id, job_id, model_name, "
                    "vector_json) VALUES (4, 4, 'intfloat/e5-small-v2', '[4]')"
                )
            )
        with engine.connect() as conn:
            assert (
                conn.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one()
                == PREVIOUS_REVISION
            )

        command.upgrade(cfg, "head")
        with engine.connect() as conn:
            rows = (
                conn.execute(text("SELECT id FROM job_embeddings ORDER BY id"))
                .scalars()
                .all()
            )
            assert rows == [1, 3]
            assert (
                conn.execute(
                    text(
                        "SELECT COUNT(*) FROM embedding_models "
                        "WHERE is_active = 1 AND name = 'e5-small-v2'"
                    )
                ).scalar_one()
                == 1
            )
            assert (
                conn.execute(
                    text("SELECT version_num FROM alembic_version")
                ).scalar_one()
                == expected_alembic_head
            )
    finally:
        engine.dispose()


def test_backfill_embeddings_cli_defaults_to_dry_run(db_session_factory, monkeypatch):
    import cli as cli_mod

    db = db_session_factory()
    _add_job(db, 1, description="Needs embedding")
    db.commit()
    monkeypatch.setattr(cli_mod, "SessionLocal", lambda: db)
    result = CliRunner().invoke(cli_mod.app, ["backfill-embeddings"])
    assert result.exit_code == 0, result.output
    assert "dry_run" in result.output
    assert "Needs embedding" not in result.output
    assert db.query(JobEmbedding).count() == 0
