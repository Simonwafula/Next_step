"""AUD-12: Google sign-in round trip, state validation, and fixed callback."""

from urllib.parse import parse_qs, urlparse

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import auth_routes
from app.core.config import settings
from app.db.database import get_db

CALLBACK = "https://nextstep.test/auth-callback.html"


class _FakeResponse:
    def __init__(self, payload):
        self.status_code = 200
        self._payload = payload

    def json(self):
        return self._payload


@pytest.fixture()
def google(monkeypatch):
    """Configure Google OAuth and record what is sent to Google."""
    sent = {}

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def post(self, url, data=None, **k):
            sent["token_request"] = data
            return _FakeResponse({"access_token": "google-token"})

        async def get(self, *a, **k):
            return _FakeResponse(
                {"email": "seeker@test.local", "email_verified": True, "name": "S"}
            )

    monkeypatch.setattr(auth_routes.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(settings, "AUTH_COOKIE_SECURE", False)
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "cid", raising=False)
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_CLIENT_SECRET", "cs", raising=False)
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_REDIRECT_URI", CALLBACK, raising=False)
    return sent


@pytest.fixture()
def client(db_session_factory):
    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/api/auth")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c


def _start(client):
    resp = client.get("/api/auth/google/url")
    assert resp.status_code == 200, resp.text
    query = parse_qs(urlparse(resp.json()["authorization_url"]).query)
    return query


def test_valid_round_trip_signs_in(client, google):
    query = _start(client)
    assert query["redirect_uri"] == [CALLBACK]
    state = query["state"][0]
    assert client.cookies.get(auth_routes.OAUTH_STATE_COOKIE) == state

    resp = client.get("/api/auth/google/callback", params={"code": "c", "state": state})
    assert resp.status_code == 200, resp.text
    assert resp.json()["access_token"]
    assert resp.json()["new_account"] is True
    assert client.get("/api/auth/profile").status_code == 200
    assert google["token_request"]["redirect_uri"] == CALLBACK
    assert client.cookies.get(settings.AUTH_COOKIE_ACCESS_NAME)
    assert client.get("/api/auth/me").json()["email"] == "seeker@test.local"


@pytest.mark.parametrize("state", [None, "", "forged-state"])
def test_invalid_state_is_rejected(client, google, state):
    _start(client)
    params = {"code": "c"}
    if state is not None:
        params["state"] = state
    resp = client.get("/api/auth/google/callback", params=params)
    assert resp.status_code == 403
    assert "token_request" not in google
    assert not client.cookies.get(settings.AUTH_COOKIE_ACCESS_NAME)


def test_missing_state_cookie_is_rejected(client, google):
    query = _start(client)
    client.cookies.clear()
    resp = client.get(
        "/api/auth/google/callback",
        params={"code": "c", "state": query["state"][0]},
    )
    assert resp.status_code == 403
    assert "token_request" not in google


def test_foreign_redirect_uri_is_rejected(client, google):
    evil = "https://evil.test/cb"
    assert (
        client.get("/api/auth/google/url", params={"redirect_uri": evil}).status_code
        == 400
    )
    state = _start(client)["state"][0]
    resp = client.get(
        "/api/auth/google/callback",
        params={"code": "c", "state": state, "redirect_uri": evil},
    )
    assert resp.status_code == 400
    assert "token_request" not in google


def test_unconfigured_google_reports_unavailable(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_CLIENT_ID", None, raising=False)
    assert client.get("/api/auth/google/url").status_code == 503
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_CLIENT_ID", "cid", raising=False)
    monkeypatch.setattr(settings, "GOOGLE_OAUTH_REDIRECT_URI", None, raising=False)
    assert client.get("/api/auth/google/url").status_code == 503
