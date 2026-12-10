"""AUD-02: beta participants see and change only their own data."""

from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.beta_routes import router as beta_router
from app.core.config import settings
from app.db.database import _HybridSession, get_db
from app.db.models import BetaActivity, BetaSignup, User
from app.services.auth_service import auth_service

ADMIN = "beta-admin@example.com"


@pytest.fixture()
def world(db_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", ADMIN)
    db = db_session_factory()
    ids, headers = {}, {}
    for key, verified in (
        ("alice", True),
        ("bob", True),
        ("nonparticipant", True),
        ("beta-admin", True),
        ("squatter", False),
    ):
        email = f"{key}@example.com"
        user = User(
            uuid=f"uuid-{key}",
            email=email,
            hashed_password="x",
            full_name=key,
            is_active=True,
            is_verified=verified,
        )
        db.add(user)
        db.flush()
        headers[key] = {
            "Authorization": "Bearer "
            + auth_service.create_access_token({"sub": str(user.id)})
        }
    for key in ("alice", "bob", "carol"):
        signup = BetaSignup(
            full_name=key,
            email=f"{key}@example.com" if key != "carol" else "squatter@example.com",
            phone="0700000000",
            university="U",
            year_of_study="4",
            field_of_study="F",
            skills="",
            career_goals="",
            status="pending",
            signed_up_at=datetime.utcnow(),
        )
        db.add(signup)
        db.flush()
        ids[key] = signup.id
    db.commit()
    db.close()

    app = FastAPI()
    app.include_router(beta_router, prefix="/api")

    async def override_get_db():
        session = db_session_factory()
        try:
            yield _HybridSession(session)
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), ids, headers


def _signup(db_session_factory, beta_id):
    db = db_session_factory()
    try:
        return db.get(BetaSignup, beta_id)
    finally:
        db.close()


def _activity_count(db_session_factory):
    db = db_session_factory()
    try:
        return db.execute(select(func.count()).select_from(BetaActivity)).scalar_one()
    finally:
        db.close()


@pytest.mark.parametrize(
    "path",
    ["/api/beta/users", "/api/beta/activity", "/api/beta/stats", "/api/beta/metrics"],
)
def test_roster_and_reports_are_admin_only(world, path):
    client, _, headers = world
    assert client.get(path).status_code == 401
    assert client.get(path, headers=headers["alice"]).status_code == 403
    assert client.get(path, headers=headers["beta-admin"]).status_code == 200


def test_each_participant_sees_only_their_own_progress(world):
    client, ids, headers = world
    alice = client.get("/api/beta/me", headers=headers["alice"])
    bob = client.get("/api/beta/me", headers=headers["bob"])
    assert alice.status_code == 200 and alice.json()["id"] == ids["alice"]
    assert bob.status_code == 200 and bob.json()["id"] == ids["bob"]
    assert "email" not in alice.json() and "phone" not in alice.json()
    assert (
        client.get("/api/beta/me", headers=headers["nonparticipant"]).status_code == 404
    )
    # An unverified account cannot claim a signup by email.
    assert client.get("/api/beta/me", headers=headers["squatter"]).status_code == 404
    assert client.get("/api/beta/me").status_code == 401


def test_activity_writes_are_bound_to_the_participant(world, db_session_factory):
    client, ids, headers = world
    ok = client.post(
        "/api/beta/track", params={"event_type": "job_view"}, headers=headers["alice"]
    )
    assert ok.status_code == 200, ok.text
    assert _signup(db_session_factory, ids["alice"]).jobs_viewed == 1

    forged = client.post(
        "/api/beta/track",
        params={"event_type": "job_view", "beta_id": ids["bob"]},
        headers=headers["alice"],
    )
    assert forged.status_code == 403
    outsider = client.post(
        "/api/beta/track",
        params={"event_type": "job_view"},
        headers=headers["nonparticipant"],
    )
    assert outsider.status_code == 403
    anon = client.post(
        "/api/beta/track", params={"event_type": "job_view", "beta_id": ids["bob"]}
    )
    assert anon.status_code == 401
    unknown = client.post(
        "/api/beta/track", params={"event_type": "probe"}, headers=headers["alice"]
    )
    assert unknown.status_code == 422

    assert _signup(db_session_factory, ids["bob"]).jobs_viewed == 0
    assert _activity_count(db_session_factory) == 1


def test_admin_can_record_activity_for_a_participant(world, db_session_factory):
    client, ids, headers = world
    resp = client.post(
        "/api/beta/track",
        params={"event_type": "job_apply", "beta_id": ids["bob"]},
        headers=headers["beta-admin"],
    )
    assert resp.status_code == 200
    assert _signup(db_session_factory, ids["bob"]).jobs_applied == 1
