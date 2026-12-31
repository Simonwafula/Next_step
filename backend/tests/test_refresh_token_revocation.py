"""AUD-37: refresh tokens stay out of JSON/localStorage and revoke server-side."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.auth_routes import router as auth_router
from app.core.config import settings
from app.core import rate_limiter
from app.db.database import get_db


def _make_client(db_session_factory, monkeypatch) -> TestClient:
    monkeypatch.setattr(settings, "AUTH_COOKIE_SECURE", False)
    app = FastAPI()
    app.include_router(auth_router, prefix="/api/auth")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def _register(client, email):
    resp = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "correct-horse-battery-staple",
            "full_name": "Revocation User",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "refresh_token" not in body
    refresh_cookie = client.cookies.get(settings.AUTH_COOKIE_REFRESH_NAME)
    assert refresh_cookie
    return body, refresh_cookie


def test_logout_revokes_copied_refresh_and_access_tokens(
    db_session_factory, monkeypatch
):
    client = _make_client(db_session_factory, monkeypatch)
    body, refresh_token = _register(client, "revoke.logout@example.com")
    access_token = body["access_token"]
    assert (
        client.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {access_token}"}
        ).status_code
        == 200
    )

    assert client.post("/api/auth/logout").status_code == 200

    # A copied refresh token and access token both stop working after logout.
    attacker = _make_client(db_session_factory, monkeypatch)
    reused_refresh = attacker.post(
        "/api/auth/refresh", data={"refresh_token": refresh_token}
    )
    assert reused_refresh.status_code == 401, reused_refresh.text
    reused_access = attacker.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {access_token}"}
    )
    assert reused_access.status_code == 401, reused_access.text

    # The legitimate user can sign in again after logging out.
    client.cookies.clear()
    login = client.post(
        "/api/auth/login",
        data={
            "username": "revoke.logout@example.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert login.status_code == 200, login.text
    assert client.get("/api/auth/me").status_code == 200


def test_password_change_revokes_old_sessions_and_reset_token_reuse(
    db_session_factory, monkeypatch
):
    client = _make_client(db_session_factory, monkeypatch)
    body, refresh_token = _register(client, "revoke.reset@example.com")
    access_token = body["access_token"]

    forgot = client.post(
        "/api/auth/forgot-password", json={"email": "revoke.reset@example.com"}
    )
    assert forgot.status_code == 200, forgot.text
    reset_token = forgot.json()["reset_token"]
    reset = client.post(
        "/api/auth/reset-password",
        json={"token": reset_token, "new_password": "brand-new-password-9"},
    )
    assert reset.status_code == 200, reset.text

    fresh = _make_client(db_session_factory, monkeypatch)
    assert (
        fresh.get(
            "/api/auth/me", headers={"Authorization": f"Bearer {access_token}"}
        ).status_code
        == 401
    )
    assert (
        fresh.post(
            "/api/auth/refresh", data={"refresh_token": refresh_token}
        ).status_code
        == 401
    )
    reuse = fresh.post(
        "/api/auth/reset-password",
        json={"token": reset_token, "new_password": "another-password-10"},
    )
    assert reuse.status_code == 401, reuse.text
    old_password = fresh.post(
        "/api/auth/login",
        data={
            "username": "revoke.reset@example.com",
            "password": "correct-horse-battery-staple",
        },
    )
    assert old_password.status_code == 401
    new_password = fresh.post(
        "/api/auth/login",
        data={
            "username": "revoke.reset@example.com",
            "password": "brand-new-password-9",
        },
    )
    assert new_password.status_code == 200, new_password.text


def test_rotation_rejects_replay_but_keeps_other_logins(
    db_session_factory, monkeypatch
):
    client = _make_client(db_session_factory, monkeypatch)
    _, first = _register(client, "rotation@example.com")
    other = _make_client(db_session_factory, monkeypatch)
    assert (
        other.post(
            "/api/auth/login",
            data={
                "username": "rotation@example.com",
                "password": "correct-horse-battery-staple",
            },
        ).status_code
        == 200
    )
    assert client.post("/api/auth/refresh").status_code == 200
    second = client.cookies.get(settings.AUTH_COOKIE_REFRESH_NAME)
    assert first != second
    stale = _make_client(db_session_factory, monkeypatch)
    assert (
        stale.post(
            "/api/auth/logout", headers={"Authorization": f"Bearer {first}"}
        ).status_code
        == 200
    )
    assert (
        client.post("/api/auth/refresh", data={"refresh_token": first}).status_code
        == 401
    )
    assert client.post("/api/auth/refresh").status_code == 200
    assert other.post("/api/auth/refresh").status_code == 200


def test_stale_logout_and_reset_cannot_revoke_new_login(
    db_session_factory, monkeypatch
):
    client = _make_client(db_session_factory, monkeypatch)
    body, _ = _register(client, "stale@example.com")
    assert client.post("/api/auth/logout").status_code == 200
    assert (
        client.post(
            "/api/auth/login",
            data={
                "username": "stale@example.com",
                "password": "correct-horse-battery-staple",
            },
        ).status_code
        == 200
    )
    reset = client.post(
        "/api/auth/forgot-password", json={"email": "stale@example.com"}
    ).json()["reset_token"]
    other = _make_client(db_session_factory, monkeypatch)
    for token in (body["access_token"], reset):
        assert (
            other.post(
                "/api/auth/logout", headers={"Authorization": f"Bearer {token}"}
            ).status_code
            == 200
        )
        assert client.get("/api/auth/me").status_code == 200


def test_reset_reports_unavailable_mail_for_all_addresses(
    db_session_factory, monkeypatch
):
    monkeypatch.setattr(rate_limiter, "rate_limiter", rate_limiter.RateLimiter())
    client = _make_client(db_session_factory, monkeypatch)
    _register(client, "mailtest@example.org")
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "SMTP_USER", "")
    for email in ("mailtest@example.org", "absent@example.org"):
        response = client.post("/api/auth/forgot-password", json={"email": email})
        assert response.status_code == 503
        assert "unavailable" in response.json()["detail"]
        assert "reset_token" not in response.json()


def test_reset_email_contains_usable_link_without_token_in_response(
    db_session_factory, monkeypatch
):
    from email import message_from_string
    from unittest.mock import MagicMock
    from urllib.parse import parse_qs, urlsplit

    monkeypatch.setattr(rate_limiter, "rate_limiter", rate_limiter.RateLimiter())
    client = _make_client(db_session_factory, monkeypatch)
    address = "reset@example.org"
    _register(client, address)
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "SMTP_USER", "sender")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "test-only")
    monkeypatch.setattr(
        settings, "PASSWORD_RESET_URL", "https://example.org/reset.html"
    )
    smtp = MagicMock()
    monkeypatch.setattr("app.services.email_service.smtplib.SMTP", smtp)
    response = client.post("/api/auth/forgot-password", json={"email": address})
    assert response.status_code == 200 and "reset_token" not in response.json()
    assert (
        response.json()
        == client.post(
            "/api/auth/forgot-password", json={"email": "unknown@example.org"}
        ).json()
    )
    send = smtp.return_value.__enter__.return_value.sendmail
    send.assert_called_once()
    _, recipients, raw = send.call_args.args
    assert recipients == [address]
    body = message_from_string(raw).get_payload(decode=True).decode()
    (link,) = [
        line
        for line in body.splitlines()
        if line.startswith("https://example.org/reset.html?")
    ]
    token = parse_qs(urlsplit(link).query)["token"][0]
    assert (
        client.post(
            "/api/auth/reset-password",
            json={"token": token, "new_password": "replacement-password-11"},
        ).status_code
        == 200
    )
