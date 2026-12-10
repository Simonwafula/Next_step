"""AUD-13: public health reflects backend availability without diagnostics."""

import pytest
from fastapi.testclient import TestClient

from app import main as main_module

SECRET_DETAIL = "could not connect to host db-internal user=nextstep password=hunter2"


@pytest.fixture()
def client():
    with TestClient(main_module.app) as c:
        yield c


class _BrokenSession:
    def execute(self, *a, **k):
        raise RuntimeError(SECRET_DETAIL)

    def close(self):
        pass


def test_public_health_ok(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert set(body) == {"status", "database", "timestamp"}
    assert body["status"] == "ok" and body["database"] == "ok"
    assert resp.headers["cache-control"] == "no-store"


def test_public_health_reports_database_outage_without_details(client, monkeypatch):
    monkeypatch.setattr(main_module, "SessionLocal", lambda: _BrokenSession())
    resp = client.get("/api/health")
    assert resp.status_code == 503
    assert resp.json()["status"] == "degraded"
    assert resp.json()["database"] == "unavailable"
    for fragment in ("db-internal", "password", "hunter2", "RuntimeError"):
        assert fragment not in resp.text


def test_detailed_health_does_not_echo_driver_errors(client, monkeypatch):
    monkeypatch.setattr(main_module, "SessionLocal", lambda: _BrokenSession())
    resp = client.get("/health/detailed")
    assert resp.json()["status"] == "unhealthy"
    assert "hunter2" not in resp.text and "db-internal" not in resp.text


def test_basic_local_health_unchanged(client):
    resp = client.get("/health")
    assert resp.status_code == 200 and resp.json()["ok"] is True
