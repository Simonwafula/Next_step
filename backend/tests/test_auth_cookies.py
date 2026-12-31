from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.auth_routes import router as auth_router
from app.core.config import settings
from app.db.database import get_db


def test_auth_cookie_flow(db_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_COOKIE_SECURE", False)

    app = FastAPI()
    app.include_router(auth_router, prefix="/auth")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        payload = {
            "email": "cookie.user@example.com",
            "password": "correct-horse-battery-staple",
            "full_name": "Cookie User",
        }
        resp = client.post("/auth/register", json=payload)
        assert resp.status_code == 200, resp.text

        data = resp.json()
        assert data["token_type"] == "bearer"
        assert data["access_token"]
        assert "refresh_token" not in data

        # Cookies should be set for browser clients.
        assert client.cookies.get(settings.AUTH_COOKIE_ACCESS_NAME)
        assert client.cookies.get(settings.AUTH_COOKIE_REFRESH_NAME)

        me = client.get("/auth/me")
        assert me.status_code == 200, me.text
        assert me.json()["email"] == payload["email"]

        # Refresh should work from cookie (no form body required).
        refreshed = client.post("/auth/refresh")
        assert refreshed.status_code == 200, refreshed.text
        refreshed_payload = refreshed.json()
        assert refreshed_payload["access_token"]

        # Logout should clear cookies and make /me unauthenticated.
        logout = client.post("/auth/logout")
        assert logout.status_code == 200, logout.text

        # Some clients may keep cookies until the jar processes deletions.
        assert (
            client.cookies.get(settings.AUTH_COOKIE_ACCESS_NAME) is None
            or client.cookies.get(settings.AUTH_COOKIE_ACCESS_NAME) == ""
        )

        me_after = client.get("/auth/me")
        assert me_after.status_code == 401


def test_bearer_token_still_supported(db_session_factory):
    app = FastAPI()
    app.include_router(auth_router, prefix="/auth")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    payload = {
        "email": "bearer.user@example.com",
        "password": "correct-horse-battery-staple",
        "full_name": "Bearer User",
    }

    with TestClient(app) as client:
        resp = client.post("/auth/register", json=payload)
        assert resp.status_code == 200, resp.text
        access_token = resp.json()["access_token"]

    # New client with no cookies.
    with TestClient(app) as bare_client:
        me = bare_client.get(
            "/auth/me", headers={"Authorization": f"Bearer {access_token}"}
        )
        assert me.status_code == 200, me.text
        assert me.json()["email"] == payload["email"]


def test_registration_login_and_profile_edits(db_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_COOKIE_SECURE", False)
    app = FastAPI()
    app.include_router(auth_router, prefix="/seeker")

    def override_get_db():
        with db_session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    signup = {
        "email": "Example.User@example.org",
        "full_name": "  Test Seeker  ",
        "password": "sample-password-1",
        "skills": {"SQL": 0.95},
        "preferred_locations": ["Nairobi", "Kisumu"],
    }
    with TestClient(app) as client:
        bad = client.post("/seeker/register", json={**signup, "full_name": " "})
        assert bad.status_code == 422
        created = client.post("/seeker/register", json=signup)
        assert created.status_code == 200, created.text
        assert created.json()["new_account"]
        assert created.json()["user"]["full_name"] == "Test Seeker"
        assert client.get("/seeker/profile").json()["skills"] == signup["skills"]
        assert client.post("/seeker/logout").status_code == 200
        duplicate = {**signup, "email": signup["email"].lower()}
        assert client.post("/seeker/register", json=duplicate).status_code == 400
        login = {"username": signup["email"].upper(), "password": signup["password"]}
        wrong = client.post("/seeker/login", data={**login, "password": "wrong"})
        assert wrong.status_code == 401
        assert client.get("/seeker/profile").status_code == 401
        signed_in = client.post("/seeker/login", data=login)
        assert signed_in.status_code == 200, signed_in.text
        assert not signed_in.json()["new_account"]
        assert signed_in.json()["user"]["id"] == created.json()["user"]["id"]
        edited = client.put(
            "/seeker/profile", json={"full_name": "Updated Name", "education": "BSc"}
        )
        assert edited.status_code == 200, edited.text
        assert client.post("/seeker/refresh").status_code == 200
        assert client.get("/seeker/me").json()["full_name"] == "Updated Name"
        profile = client.get("/seeker/profile").json()
        assert profile["skills"] == signup["skills"]
        assert profile["preferred_locations"] == signup["preferred_locations"]
        assert profile["education"] == "BSc"
        # TODO-F02: 12 fields now count (certifications and an online link added).
        assert profile["profile_completeness"] == 41.7
        assert client.post("/seeker/logout").status_code == 200
        assert client.get("/seeker/profile").status_code == 401


def test_profile_failure_rolls_back_signup(db_session_factory):
    import pytest
    from sqlalchemy import event, select
    from sqlalchemy.exc import IntegrityError

    from app.db.models import User, UserProfile
    from app.services.auth_service import auth_service

    def reject_profile(mapper, connection, target):
        raise IntegrityError("synthetic profile failure", {}, ValueError())

    event.listen(UserProfile, "before_insert", reject_profile)
    try:
        with db_session_factory() as db:
            with pytest.raises(IntegrityError):
                auth_service.create_user(
                    db, "rollback@example.org", "sample-password", "Test"
                )
            assert db.scalar(select(User)) is None
    finally:
        event.remove(UserProfile, "before_insert", reject_profile)
