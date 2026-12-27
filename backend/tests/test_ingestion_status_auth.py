"""M-04: /api/ingestion/status must require administrator authentication."""

from datetime import datetime
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.database import get_db
from app.db.models import User
from app.main import app as main_app
from app.services.auth_service import get_current_user


def _route():
    for route in main_app.routes:
        if getattr(route, "path", None) == "/api/ingestion/status":
            return route
    raise AssertionError("/api/ingestion/status route not registered")


def test_ingestion_status_route_has_admin_guard():
    """The route must be wired with an authorization dependency."""
    route = _route()
    assert (
        route.dependant.dependencies
    ), "ingestion_status must declare an auth dependency"


def test_ingestion_status_admin_access(db_session_factory, monkeypatch):
    admin_email = f"admin.ingest.{uuid4().hex[:8]}@example.com"
    admin_id = _create_user(db_session_factory, admin_email)
    monkeypatch.setattr("app.core.config.settings.ADMIN_EMAILS", admin_email)

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    async def override_get_current_user():
        db = db_session_factory()
        try:
            return db.execute(select(User).where(User.id == admin_id)).scalar_one()
        finally:
            db.close()

    main_app.dependency_overrides[get_db] = override_get_db
    main_app.dependency_overrides[get_current_user] = override_get_current_user
    try:
        with TestClient(main_app) as client:
            response = client.get("/api/ingestion/status")
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["status"] == "operational"
        assert "totals" in payload
    finally:
        main_app.dependency_overrides.pop(get_db, None)
        main_app.dependency_overrides.pop(get_current_user, None)


def test_ingestion_status_non_admin_rejected(db_session_factory, monkeypatch):
    user_id = _create_user(db_session_factory, "viewer@example.com")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    async def override_get_current_user():
        db = db_session_factory()
        try:
            return db.execute(select(User).where(User.id == user_id)).scalar_one()
        finally:
            db.close()

    main_app.dependency_overrides[get_db] = override_get_db
    main_app.dependency_overrides[get_current_user] = override_get_current_user
    try:
        with TestClient(main_app, raise_server_exceptions=False) as client:
            response = client.get("/api/ingestion/status")
        assert response.status_code in (401, 403), response.text
    finally:
        main_app.dependency_overrides.pop(get_db, None)
        main_app.dependency_overrides.pop(get_current_user, None)


def _create_user(db_session_factory, email: str) -> int:
    db = db_session_factory()
    user = User(
        uuid=f"test-{uuid4()}",
        email=email,
        hashed_password="not-used",
        full_name=email.split("@")[0],
        subscription_tier="professional",
        subscription_expires=datetime(2099, 1, 1),
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    return user_id
