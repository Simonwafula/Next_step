# ruff: noqa: E402

import os
import sys
from pathlib import Path

# Ensure SQLAlchemy models choose SQLite-friendly types (JSON instead of JSONB)
# during import time.
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("APP_ENV", "dev")

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import Base


@pytest.fixture(scope="session")
def expected_alembic_head() -> str:
    """The release revision expected by both the runtime and migration tests."""
    return "e3f4a5b6c7d8"


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session_factory(db_engine):
    return sessionmaker(bind=db_engine, autocommit=False, autoflush=False)


@pytest.fixture(autouse=True)
def isolate_scheduler_and_ranker(monkeypatch, tmp_path):
    """Keep tests away from shared scheduler locks and persisted ranking data."""
    monkeypatch.setenv("NEXTSTEP_LOCK_DIR", str(tmp_path / "locks"))
    for name in (
        "NEXTSTEP_WRITE_LOCK_PATH",
        "NEXTSTEP_PIPELINE_LOCK_PATH",
        "NEXTSTEP_WRITE_LOCK_HELD",
    ):
        monkeypatch.delenv(name, raising=False)
    model = tmp_path / "ranking_model.pkl"
    monkeypatch.setattr("app.services.ranking.MODEL_PATH", model)
    monkeypatch.setattr("app.services.ranking_trainer.MODEL_PATH", model)
    monkeypatch.setattr(
        "app.ml.model_registry._REGISTRY_PATH", tmp_path / "algorithm_registry.json"
    )
