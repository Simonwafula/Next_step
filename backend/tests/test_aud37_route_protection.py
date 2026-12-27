"""AUD-37: intelligence, salary, export, and ingestion routes are administrator-only."""

from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.intelligence_routes import router as intelligence_router
from app.core.config import settings
from app.db.database import get_db
from app.db.models import User
from app.main import app as main_app
from app.services.auth_service import auth_service

ADMIN_EMAIL = "aud37-admin@test.local"

PROTECTED = [
    "/api/intelligence/baseline-health",
    "/api/intelligence/skill-baseline/software_engineering",
    "/api/intelligence/reports/university",
    "/api/intelligence/reports/employer",
    "/api/intelligence/reports/county",
    "/api/intelligence/reports/training-provider",
    "/api/intelligence/salary/software_engineering",
    "/api/intelligence/salary/confidence-summary",
    "/api/intelligence/salary/low-confidence-log",
    "/api/intelligence/export/skills-gap?fmt=json",
    "/api/intelligence/export/skills-gap?fmt=csv",
    "/api/intelligence/export/market-snapshot?fmt=json",
    "/api/intelligence/export/market-snapshot?fmt=csv",
]


@pytest.fixture()
def env(db_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", ADMIN_EMAIL)
    db = db_session_factory()
    headers = {}
    for key, email in (("ordinary", "aud37-user@test.local"), ("admin", ADMIN_EMAIL)):
        user = User(
            uuid=f"aud37-{key}-{uuid4()}",
            email=email,
            hashed_password="x",
            full_name=key,
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token = auth_service.create_access_token({"sub": str(user.id)})
        headers[key] = {"Authorization": f"Bearer {token}"}
    db.close()

    app = FastAPI()
    app.include_router(intelligence_router)

    def override_get_db():
        session = db_session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    return app, headers


@pytest.mark.parametrize("path", PROTECTED)
def test_anonymous_denied(env, path):
    app, _ = env
    with TestClient(app) as client:
        resp = client.get(path)
    assert resp.status_code == 401, (path, resp.text)


@pytest.mark.parametrize("path", PROTECTED)
def test_ordinary_user_denied(env, path):
    app, headers = env
    with TestClient(app) as client:
        resp = client.get(path, headers=headers["ordinary"])
    assert resp.status_code == 403, (path, resp.text)


def test_admin_allowed_on_salary_route(env):
    app, headers = env
    with TestClient(app) as client:
        resp = client.get(
            "/api/intelligence/salary/confidence-summary", headers=headers["admin"]
        )
    assert resp.status_code == 200, resp.text


def test_ingestion_status_requires_admin_and_hides_errors(monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", ADMIN_EMAIL)
    with TestClient(main_app) as client:
        anon = client.get("/api/ingestion/status")
    assert anon.status_code == 401, anon.text


def test_ingestion_status_error_does_not_echo_exception(monkeypatch):
    from app import main as main_module
    from app.services.auth_service import get_current_user

    class _Broken:
        def execute(self, *a, **k):
            raise RuntimeError("password=hunter2 host=db-internal")

        def close(self):
            pass

    async def fake_admin():
        return User(
            id=1,
            email=ADMIN_EMAIL,
            uuid="aud37-admin",
            hashed_password="x",
            full_name="Admin",
            is_active=True,
            is_verified=True,
        )

    monkeypatch.setattr(settings, "ADMIN_EMAILS", ADMIN_EMAIL)
    monkeypatch.setattr(main_module, "SessionLocal", lambda: _Broken())
    main_app.dependency_overrides[get_current_user] = fake_admin
    try:
        with TestClient(main_app) as client:
            resp = client.get("/api/ingestion/status")
    finally:
        main_app.dependency_overrides.clear()
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "error"
    assert body["error"] == "Ingestion status is unavailable"
    assert "hunter2" not in resp.text
    assert "db-internal" not in resp.text
