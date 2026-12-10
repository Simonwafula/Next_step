"""AUD-03: administrator rights require an explicitly provisioned, verified account."""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import auth_routes
from app.api.admin_routes import router as admin_router
from app.core.config import settings
from app.db.database import get_db
from app.db.models import User
from app.services.auth_service import auth_service, is_admin_user

ADMIN_EMAIL = "owner@test.local"


@pytest.fixture(autouse=True)
def _admin_emails(monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", f" {ADMIN_EMAIL.upper()} ,x@y.z")


@pytest.mark.parametrize(
    ("email", "verified", "active", "expected"),
    [
        (ADMIN_EMAIL, True, True, True),
        (ADMIN_EMAIL, False, True, False),  # password signup, never verified
        (ADMIN_EMAIL, True, False, False),  # deactivated
        ("someone@test.local", True, True, False),  # ordinary verified user
    ],
)
def test_is_admin_user_matrix(email, verified, active, expected):
    user = SimpleNamespace(email=email, is_verified=verified, is_active=active)
    assert is_admin_user(user) is expected


def test_no_provisioned_admins_means_no_admins(monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "")
    user = SimpleNamespace(email=ADMIN_EMAIL, is_verified=True, is_active=True)
    assert is_admin_user(user) is False


def _make_user(db, uid, email, verified):
    user = User(
        uuid=f"uuid-{uid}",
        email=email,
        hashed_password=auth_service.get_password_hash("Original-pass-1"),
        full_name=uid,
        is_active=True,
        is_verified=verified,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def app(db_session_factory):
    application = FastAPI()
    application.include_router(admin_router)
    application.include_router(auth_routes.router, prefix="/api/auth")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    application.dependency_overrides[get_db] = override_get_db
    return application


def test_admin_endpoint_authorization(app, db_session_factory):
    db = db_session_factory()
    ordinary = _make_user(db, "ordinary", "someone@test.local", True)
    squatter = _make_user(db, "squatter", ADMIN_EMAIL, False)

    def bearer(user):
        token = auth_service.create_access_token({"sub": str(user.id)})
        return {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        assert client.get("/api/admin/quality").status_code == 401
        assert (
            client.get("/api/admin/quality", headers=bearer(ordinary)).status_code
            == 403
        )
        assert (
            client.get("/api/admin/quality", headers=bearer(squatter)).status_code
            == 403
        )
        squatter.is_verified = True
        db.commit()
        assert (
            client.get("/api/admin/quality", headers=bearer(squatter)).status_code
            == 200
        )
    db.close()


class _FakeResponse:
    def __init__(self, payload):
        self.status_code = 200
        self._payload = payload

    def json(self):
        return self._payload


def _fake_google(monkeypatch, userinfo):
    class FakeClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, *a, **k):
            return _FakeResponse({"access_token": "google-token"})

        async def get(self, *a, **k):
            return _FakeResponse(userinfo)

    monkeypatch.setattr(auth_routes.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "cid", raising=False)
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", "cs", raising=False)
    monkeypatch.setattr(
        settings, "GOOGLE_OAUTH_REDIRECT_URI", "https://x/cb", raising=False
    )


def _callback(client):
    client.cookies.set(auth_routes.OAUTH_STATE_COOKIE, "state-1")
    return client.get(
        "/api/auth/google/callback",
        params={"code": "c", "state": "state-1", "redirect_uri": "https://x/cb"},
    )


def test_google_rejects_unverified_google_email(app, monkeypatch):
    _fake_google(monkeypatch, {"email": ADMIN_EMAIL, "email_verified": False})
    with TestClient(app) as client:
        assert _callback(client).status_code == 401


def test_google_link_revokes_presquatted_password(app, db_session_factory, monkeypatch):
    db = db_session_factory()
    squatter = _make_user(db, "squatter", ADMIN_EMAIL, False)
    _fake_google(monkeypatch, {"email": ADMIN_EMAIL, "email_verified": True})

    with TestClient(app) as client:
        assert _callback(client).status_code == 200, _callback

    db.expire_all()
    user = db.get(User, squatter.id)
    assert user.is_verified is True
    assert not auth_service.verify_password("Original-pass-1", user.hashed_password)
    db.close()
