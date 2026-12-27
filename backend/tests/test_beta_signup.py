"""AUD-11: beta signup works through the hybrid session and confirms after commit."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.beta_routes import router as beta_router
from app.db.database import _HybridSession, get_db
from app.db.models import BetaSignup

PAYLOAD = {
    "full_name": "Wanjiku Test",
    "email": "wanjiku@example.com",
    "phone": "0700000000",
    "university": "Test University",
    "year_of_study": "4",
    "field_of_study": "Economics",
    "skills": "",
    "career_goals": "",
}


@pytest.fixture()
def client(db_session_factory):
    app = FastAPI()
    app.include_router(beta_router, prefix="/api")

    async def override_get_db():
        session = db_session_factory()
        try:
            yield _HybridSession(session)
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def _rows(db_session_factory):
    db = db_session_factory()
    try:
        return db.execute(select(func.count()).select_from(BetaSignup)).scalar_one()
    finally:
        db.close()


def test_first_signup_and_retry(client, db_session_factory):
    first = client.post("/api/beta/signup", json=PAYLOAD)
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["beta_id"] > 0
    assert body["spots_remaining"] == 49
    assert "email" not in body["message"].lower()  # no email is actually sent
    assert _rows(db_session_factory) == 1

    retry = client.post("/api/beta/signup", json=PAYLOAD)
    assert retry.status_code == 400
    assert "already registered" in retry.json()["detail"]
    assert _rows(db_session_factory) == 1


@pytest.mark.asyncio
async def test_hybrid_session_awaits_refresh_get_and_flush(db_session_factory):
    session = _HybridSession(db_session_factory())
    row = BetaSignup(**PAYLOAD, status="pending")
    session.add(row)
    await session.flush()
    await session.commit()
    await session.refresh(row)
    assert (await session.get(BetaSignup, row.id)).email == PAYLOAD["email"]
    session.close()


def test_email_normalized_to_lowercase(client, db_session_factory):
    mixed = {**PAYLOAD, "email": "Wanjiku@Example.COM"}
    first = client.post("/api/beta/signup", json=mixed)
    assert first.status_code == 200, first.text
    # Case-variant of the same address is rejected as a duplicate.
    retry = client.post("/api/beta/signup", json=PAYLOAD)
    assert retry.status_code == 400
    assert "already registered" in retry.json()["detail"]
    assert _rows(db_session_factory) == 1
