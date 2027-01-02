"""DS-14: model registry and evaluation reports are administrator-only."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.intelligence_routes import router as intelligence_router
from app.core.config import settings
from app.db.database import get_db
from app.db.models import User
from app.services.auth_service import auth_service

ADMIN_EMAIL = "ds-reports-admin@test.local"

REPORT_CALLS = [
    "/api/intelligence/export/market-snapshot",
    "/api/intelligence/export/skills-gap",
    "/api/intelligence/export/market-snapshot?fmt=csv",
    "/api/intelligence/export/skills-gap?fmt=csv",
    "/api/intelligence/algorithm-registry",
    "/api/intelligence/feature-contract",
    "/api/intelligence/metric-registry",
    "/api/intelligence/embedding-mode",
    "/api/intelligence/quality-dashboard",
    "/api/intelligence/evaluation/search?days_back=30",
    "/api/intelligence/evaluation/recommendations?days_back=30",
    "/api/intelligence/evaluation/ranking-quality?days_back=30",
]


@pytest.fixture()
def env(db_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", ADMIN_EMAIL)
    db = db_session_factory()
    users = {}
    for key, email in (("ordinary", "user@test.local"), ("admin", ADMIN_EMAIL)):
        user = User(
            uuid=f"ds-reports-{key}",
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
    return TestClient(app), users


@pytest.mark.parametrize("path", REPORT_CALLS)
def test_anonymous_is_denied(env, path):
    client, _ = env
    resp = client.get(path)
    assert resp.status_code == 401, (path, resp.text)


@pytest.mark.parametrize("path", REPORT_CALLS)
def test_ordinary_user_is_denied(env, path):
    client, users = env
    resp = client.get(path, headers=users["ordinary"])
    assert resp.status_code == 403, (path, resp.text)


@pytest.mark.parametrize("path", REPORT_CALLS)
def test_admin_can_read_reports(env, path):
    client, users = env
    resp = client.get(path, headers=users["admin"])
    assert resp.status_code == 200, (path, resp.text)
