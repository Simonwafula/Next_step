"""AUD-03b: operator bootstrap for verified admin accounts."""

import pytest

from app.core.config import settings
from app.db.models import User
from app.services.auth_service import verify_provisioned_admin


@pytest.fixture()
def db(db_session_factory, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "Owner@Example.com")
    session = db_session_factory()
    for email, active in (("owner@example.com", True), ("other@example.com", True)):
        session.add(
            User(
                uuid=email,
                email=email,
                hashed_password="x",
                full_name=email,
                is_active=active,
                is_verified=False,
            )
        )
    session.commit()
    yield session
    session.close()


def _verified(db, email):
    db.expire_all()
    return db.query(User).filter(User.email == email).one().is_verified


def test_provisioned_registered_account_becomes_verified_admin(db):
    result = verify_provisioned_admin(db, " OWNER@example.com ")
    assert result == {"status": "ok", "already_verified": False, "is_admin": True}
    assert _verified(db, "owner@example.com") is True


def test_unprovisioned_email_is_refused(db):
    result = verify_provisioned_admin(db, "other@example.com")
    assert result["status"] == "refused"
    assert _verified(db, "other@example.com") is False


def test_missing_account_is_refused_and_nothing_created(db, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "ghost@example.com")
    before = db.query(User).count()
    assert verify_provisioned_admin(db, "ghost@example.com")["status"] == "refused"
    assert db.query(User).count() == before
