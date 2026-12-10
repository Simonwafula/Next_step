"""AUD-04: each JWT purpose is accepted only by its own flow."""

from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import auth_routes
from app.db.database import get_db
from app.db.models import User
from app.services.auth_service import auth_service


@pytest.fixture()
def setup(db_session_factory):
    db = db_session_factory()
    user = User(
        uuid="uuid-session",
        email="session@test.local",
        hashed_password=auth_service.get_password_hash("Original-pass-1"),
        full_name="Session User",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/api/auth")

    def override_get_db():
        session = db_session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    tokens = {
        "access": auth_service.create_access_token({"sub": str(user.id)}),
        "refresh": auth_service.create_refresh_token({"sub": str(user.id)}),
        "reset": auth_service.create_password_reset_token(user),
        "expired": auth_service.create_access_token(
            {"sub": str(user.id)}, expires_delta=timedelta(seconds=-5)
        ),
    }
    yield TestClient(app), tokens
    db.close()


def _me(client, token):
    client.cookies.clear()
    return client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})


def test_only_access_tokens_authorize_requests(setup):
    client, tokens = setup
    assert _me(client, tokens["access"]).status_code == 200
    assert _me(client, tokens["refresh"]).status_code == 401
    assert _me(client, tokens["reset"]).status_code == 401
    assert _me(client, tokens["expired"]).status_code == 401


def test_refresh_flow_accepts_only_refresh_tokens(setup):
    client, tokens = setup
    for kind in ("access", "reset"):
        client.cookies.clear()
        resp = client.post("/api/auth/refresh", data={"refresh_token": tokens[kind]})
        assert resp.status_code == 401, kind
    client.cookies.clear()
    resp = client.post("/api/auth/refresh", data={"refresh_token": tokens["refresh"]})
    assert resp.status_code == 200, resp.text
    assert _me(client, resp.json()["access_token"]).status_code == 200


def test_reset_flow_accepts_only_reset_tokens(setup):
    client, tokens = setup
    for kind in ("access", "refresh"):
        resp = client.post(
            "/api/auth/reset-password",
            json={"token": tokens[kind], "new_password": "New-pass-123"},
        )
        assert resp.status_code == 401, kind
    resp = client.post(
        "/api/auth/reset-password",
        json={"token": tokens["reset"], "new_password": "New-pass-123"},
    )
    assert resp.status_code == 200, resp.text
