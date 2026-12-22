"""PIPE-05: production startup must not evolve schema with create_all."""

from __future__ import annotations

from app.db import database


def test_startup_create_all_disabled_for_postgres_by_default(monkeypatch):
    monkeypatch.setattr(database, "DATABASE_URL", "postgresql://user@db/nextstep")
    monkeypatch.delenv("NEXTSTEP_STARTUP_CREATE_ALL", raising=False)

    class _NoConnectEngine:
        def connect(self):  # pragma: no cover - should never run
            raise AssertionError("init_db connected to PostgreSQL")

    monkeypatch.setattr(database, "engine", _NoConnectEngine())
    assert database._startup_create_all_enabled() is False
    database.init_db()


def test_startup_create_all_can_be_explicitly_enabled(monkeypatch):
    monkeypatch.setattr(database, "DATABASE_URL", "postgresql://user@db/nextstep")
    for value in ("1", "true", "YES", "on"):
        monkeypatch.setenv("NEXTSTEP_STARTUP_CREATE_ALL", value)
        assert database._startup_create_all_enabled() is True
    monkeypatch.setenv("NEXTSTEP_STARTUP_CREATE_ALL", "0")
    assert database._startup_create_all_enabled() is False


def test_startup_create_all_remains_enabled_for_sqlite(monkeypatch):
    monkeypatch.setattr(database, "DATABASE_URL", "sqlite://")
    monkeypatch.delenv("NEXTSTEP_STARTUP_CREATE_ALL", raising=False)
    assert database._startup_create_all_enabled() is True


def test_scraper_postgres_connect_does_not_create_schema(monkeypatch):
    from app.scrapers import postgres_db

    calls = []

    class _Session:
        pass

    def fake_session():
        calls.append("session")
        return _Session()

    monkeypatch.setattr(postgres_db, "SessionLocal", fake_session)
    db = postgres_db.PostgresJobDatabase()
    db.connect()
    assert isinstance(db.session, _Session)
    assert calls == ["session"]
