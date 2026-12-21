"""Management totals and authorization using the application's access tokens."""

import json
from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.management_routes import router
from app.core.config import settings
from app.db.database import get_db
from app.db.models import (
    EmployerAccount,
    JobDedupeMap,
    JobPost,
    Location,
    Organization,
    TitleNorm,
    User,
)
from app.services.auth_service import auth_service, is_admin_user
from app.services.management_access import management_role
from app.services.management_metrics import catalogue_snapshot


def test_empty_inventory(db_session_factory):
    with db_session_factory() as db:
        result = catalogue_snapshot(db, include_audit=True)
        assert all(item["count"] == 0 for item in result["metrics"].values())
        assert result["last_seen"] is None
        assert result["coverage"]["salary"]["percent"] is None


def test_inventory_reconciles(db_session_factory):
    with db_session_factory() as db:
        db.add_all(
            [
                Organization(id=1, name="Example"),
                Organization(id=2, name="Unknown Company"),
                Organization(id=3, name="Dormant"),
                TitleNorm(id=1, family="IT", canonical_title="Developer"),
                TitleNorm(id=2, family="IT", canonical_title=" developer "),
                Location(id=1, city="Eldoret"),
                Location(id=2, country="Kenya"),
            ]
        )
        db.flush()
        db.add(EmployerAccount(org_id=3))
        for i in range(1, 7):
            db.add(
                JobPost(
                    id=i,
                    source="test",
                    title_raw="Developer",
                    url=f"https://example.org/{i}",
                    org_id={1: 1, 2: 1, 3: 2, 4: 3, 5: 3}.get(i),
                    title_norm_id=i if i < 3 else None,
                    location_id=i if i < 3 else None,
                    salary_min=100 if i in (1, 4, 5) else None,
                    last_seen=datetime(2026, 1, i),
                    is_active=i != 5,
                )
            )
        db.flush()
        for i, state in enumerate(["pending", "pending", "dismissed", "merged"], 1):
            db.add(
                JobDedupeMap(
                    job_id=i, canonical_job_id=1, similarity_score=0.9, status=state
                )
            )
        db.commit()
        report = catalogue_snapshot(db, include_audit=True)
        counts = {k: v["count"] for k, v in report["metrics"].items()}
        assert counts == {
            "companies": 3,
            "hiring": 1,
            "employers": 1,
            "roles": 1,
            "indexed": 6,
            "merged": 1,
            "pending": 1,
            "active": 4,
            "inactive": 1,
        }
        assert report["last_seen"] == "2026-01-06T00:00:00+00:00"
        assert {k: v["percent"] for k, v in report["coverage"].items()} == {
            "company": 50,
            "role": 50,
            "place": 25,
            "salary": 25,
        }
        assert all(
            row["present"] + row["missing"] == 4 for row in report["coverage"].values()
        )


@pytest.fixture()
def staff(db_session_factory, monkeypatch):
    app = FastAPI()
    app.include_router(router)
    monkeypatch.setattr(settings, "ADMIN_EMAILS", "")
    monkeypatch.setattr(settings, "MANAGEMENT_ROLES", "{}")

    def session():
        with db_session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = session
    with db_session_factory() as db, TestClient(app) as client:
        user = User(
            full_name="Test",
            email="staff@example.org",
            hashed_password="!",
            is_verified=True,
        )
        db.add(user)
        db.commit()
        token = auth_service.create_access_token({"sub": user.id})
        client.headers["Authorization"] = f"Bearer {token}"
        yield client, db, user


URL = "/api/management/overview"


@pytest.mark.parametrize(
    "role", ["manager", "analyst", "data_quality", "viewer", "finance"]
)
def test_scoped_staff_access(staff, monkeypatch, role):
    client, _, user = staff
    monkeypatch.setattr(settings, "MANAGEMENT_ROLES", json.dumps({user.uuid: role}))
    assert not is_admin_user(user)
    response = client.get(URL, params={"role": "admin", "include_audit": "true"})
    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]
    assert user.email not in response.text and user.uuid not in response.text
    data = response.json()
    assert data["role"] == role
    audit = role in {"manager", "analyst", "data_quality"}
    assert ("coverage" in data) == audit
    assert ("pending" in data["metrics"]) == audit
    monkeypatch.setattr(settings, "MANAGEMENT_ROLES", "{}")
    assert client.get(URL).status_code == 403


def test_permissions_fail_closed(staff, monkeypatch):
    client, db, user = staff
    for config in [
        "{}",
        "{",
        "[]",
        json.dumps({user.uuid: "admin"}),
        json.dumps({user.uuid: ["manager"]}),
    ]:
        monkeypatch.setattr(settings, "MANAGEMENT_ROLES", config)
        assert client.get(URL).status_code == 403
    monkeypatch.setattr(settings, "ADMIN_EMAILS", user.email)
    assert client.get(URL).json()["role"] == "admin"
    user.is_verified = False
    db.commit()
    assert client.get(URL).status_code == 403
    user.is_active = False
    user.is_verified = True
    assert management_role(user) is None
    del client.headers["Authorization"]
    assert client.get(URL).status_code == 401


def test_offline_audit_reports_schema_without_writes(tmp_path):
    import sqlite3

    from sqlalchemy import create_engine

    from app.db.models import Base
    from app.management_audit import audit

    path = tmp_path / "test catalogue.sqlite"
    with pytest.raises(FileNotFoundError):
        audit(path)
    assert not path.exists()
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE organization (id INTEGER PRIMARY KEY)")
    connection.close()
    before = path.read_bytes()
    missing = audit(path)["missing_schema"]
    assert "job_post" in missing and "organization.name" in missing
    assert path.read_bytes() == before

    complete = tmp_path / "full.sqlite"
    engine = create_engine(f"sqlite:///{complete}")
    Base.metadata.create_all(engine)
    engine.dispose()
    before = complete.read_bytes()
    assert audit(complete)["metrics"]["active"]["count"] == 0
    assert complete.read_bytes() == before
