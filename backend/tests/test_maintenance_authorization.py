"""AUD-05: scraper, migration, and workflow controls are administrator-only."""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import routes, workflow_routes
from app.core.config import settings
from app.db.database import get_db
from app.db.models import User
from app.services.auth_service import auth_service

ADMIN_EMAIL = "ops-admin@test.local"

SCRAPER_CALLS = [
    ("get", "/api/scrapers/status"),
    ("post", "/api/scrapers/run/myjobmag"),
    ("post", "/api/scrapers/run-all"),
    ("post", "/api/scrapers/migrate"),
    ("get", "/api/scrapers/recent-jobs"),
]
WORKFLOW_CALLS = [
    ("post", "/api/workflow/schedule-workflow"),
    ("post", "/api/workflow/run-complete"),
    ("post", "/api/workflow/run-scraper-stage"),
    ("post", "/api/workflow/run-processing-stage"),
    ("post", "/api/workflow/run-learning-stage"),
    ("post", "/api/workflow/test-scrapers"),
    ("post", "/api/workflow/generate-insights"),
    ("get", "/api/workflow/workflow-status"),
    ("get", "/api/workflow/scraper-configs"),
]


@pytest.fixture()
def env(db_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", ADMIN_EMAIL)
    calls = []

    async def record(*args, **kwargs):
        calls.append(kwargs or args)
        return {"status": "ok"}

    for name in (
        "get_scraper_status",
        "run_scraper_for_site",
        "run_all_scrapers",
        "migrate_sqlite_to_postgres",
        "get_recent_jobs",
    ):
        monkeypatch.setattr(routes.scraper_service, name, record)
    monkeypatch.setattr(
        workflow_routes.automated_workflow_service, "run_complete_workflow", record
    )

    async def fake_log(*args, **kwargs):
        return SimpleNamespace(id=1)

    monkeypatch.setattr(workflow_routes, "log_processing_event_async", fake_log)

    db = db_session_factory()
    users = {}
    for key, email in (("ordinary", "user@test.local"), ("admin", ADMIN_EMAIL)):
        user = User(
            uuid=f"uuid-{key}",
            email=email,
            hashed_password="x",
            full_name=key,
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        users[key] = {
            "Authorization": "Bearer "
            + auth_service.create_access_token({"sub": str(user.id)})
        }

    app = FastAPI()
    app.include_router(routes.api_router, prefix="/api")
    app.include_router(workflow_routes.router)

    def override_get_db():
        session = db_session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app), users, calls
    db.close()


@pytest.mark.parametrize(("method", "path"), SCRAPER_CALLS + WORKFLOW_CALLS)
def test_non_admins_are_denied_before_any_job(env, method, path):
    client, users, calls = env
    anon = getattr(client, method)(path)
    assert anon.status_code == 401, (path, anon.text)
    ordinary = getattr(client, method)(path, headers=users["ordinary"])
    assert ordinary.status_code == 403, (path, ordinary.text)
    assert calls == []


def test_admin_queues_each_scraper_action_once(env):
    client, users, calls = env
    resp = client.post("/api/scrapers/run/myjobmag", headers=users["admin"])
    assert resp.status_code == 200, resp.text
    assert len(calls) == 1


def test_admin_queues_complete_workflow_once(env):
    client, users, calls = env
    resp = client.post("/api/workflow/run-complete", headers=users["admin"])
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "started"
    assert len(calls) == 1


def test_retired_scheduler_never_reports_success(env):
    client, users, calls = env
    resp = client.post(
        "/api/workflow/schedule-workflow",
        headers=users["admin"],
        json={"interval": 60},
    )
    assert resp.status_code == 410
    assert "systemd" in resp.json()["detail"]
    assert calls == []


def test_workflow_reports_degraded_pipeline(env, monkeypatch):
    client, users, _ = env
    monkeypatch.setattr(
        workflow_routes,
        "get_pipeline_status",
        lambda db: {"status": "degraded", "pipeline": {"last_success": None}},
    )
    resp = client.get("/api/workflow/workflow-status", headers=users["admin"])
    assert resp.status_code == 200
    assert resp.json()["status"] == "degraded"
    assert resp.json()["pipeline"]["last_success"] is None


def test_ingestion_metrics_are_admin_only(env, monkeypatch):
    from app.main import app

    client, users, _ = env
    monkeypatch.setitem(
        app.dependency_overrides, get_db, client.app.dependency_overrides[get_db]
    )
    api = TestClient(app)
    path = "/api/ingestion/status"
    assert api.get(path).status_code == 401
    assert api.get(path, headers=users["ordinary"]).status_code == 403
    response = api.get(path, headers=users["admin"])
    assert response.status_code == 200
    assert response.json()["totals"]["jobs"] == 0
