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
    JobSkill,
    Location,
    Organization,
    Skill,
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


COMPANIES = "/api/management/companies"


@pytest.mark.parametrize("role", ["viewer", "finance", "ordinary"])
def test_directory_denied_even_with_direct_link(staff, monkeypatch, role):
    client, _, user = staff
    monkeypatch.setattr(settings, "MANAGEMENT_ROLES", json.dumps({user.uuid: role}))
    for suffix in ("", "/1", "/1/vacancies"):
        assert client.get(COMPANIES + suffix).status_code == 403
    del client.headers["Authorization"]
    assert client.get(COMPANIES).status_code == 401


@pytest.fixture()
def directory(staff, monkeypatch):
    client, db, user = staff
    monkeypatch.setattr(
        settings, "MANAGEMENT_ROLES", json.dumps({user.uuid: "manager"})
    )
    db.add_all(
        [
            Organization(id=1, name="Example 100%", sector="Energy", verified=True),
            Organization(id=2, name="Dormant"),
            Organization(id=3, name="Unknown Company"),
            Organization(id=4, name="Other"),
            TitleNorm(id=1, canonical_title="Analyst", family="Data"),
            Skill(id=1, name="SQL"),
            Location(id=1, city="Nakuru"),
        ]
    )
    db.flush()
    db.add(EmployerAccount(org_id=1, plan="growth", is_verified=False))
    for i in range(1, 8):
        db.add(
            JobPost(
                id=i,
                source="example",
                title_raw="Data Analyst",
                url=f"https://example.org/{i}",
                title_norm_id=1,
                education="Degree",
                org_id=1 if i <= 4 else {5: 3, 6: 4, 7: None}[i],
                is_active=i != 3,
                location_id=1 if i == 1 else None,
                salary_min=50000,
                currency="KES",
            )
        )
    db.flush()
    db.add_all([JobSkill(job_post_id=1, skill_id=1) for _ in range(2)])
    for i, status in ((2, "pending"), (4, "merged")):
        db.add(
            JobDedupeMap(
                job_id=i, canonical_job_id=1, similarity_score=0.92, status=status
            )
        )
    db.commit()
    return client, user


def test_directory_filters_counts_and_pagination(directory):
    client, _ = directory
    overview = client.get(URL).json()
    metrics = overview["metrics"]
    rows = client.get(COMPANIES).json()["items"]
    assert overview["unlinked"] == {"total": 1, "active": 1}
    assert sum(r["active"] for r in rows) + 1 == metrics["active"]["count"]
    retained = metrics["indexed"]["count"] - metrics["merged"]["count"]
    assert sum(r["total"] for r in rows) + overview["unlinked"]["total"] == retained
    for group, metric, expected in (
        ("all", "companies", 4),
        ("registered", "employers", 1),
        ("hiring", "hiring", 2),
    ):
        response = client.get(COMPANIES, params={"group": group})
        assert response.status_code == 200
        assert response.json()["total"] == metrics[metric]["count"] == expected
    for params in (
        {"q": "%"},
        {"sector": "ENER"},
        {"location": "nakuru"},
        {"verified": True},
    ):
        (row,) = client.get(COMPANIES, params=params).json()["items"]
        assert row["id"] == 1 and row["active"] == 2 and row["total"] == 3
    assert client.get(COMPANIES + "?group=no_active").json()["items"][0]["id"] == 2
    assert client.get(COMPANIES + "?group=captured").json()["total"] == 3
    assert client.get(COMPANIES + "?q=absent").json()["total"] == 0
    ids = [
        client.get(COMPANIES, params={"limit": 1, "offset": i}).json()["items"][0]["id"]
        for i in range(4)
    ]
    assert ids == [1, 4, 3, 2]
    assert client.get(COMPANIES + "?offset=8").json()["total"] == 4
    assert client.get(COMPANIES + "?limit=101").status_code == 422
    assert client.get(COMPANIES + "?sort=invalid").status_code == 422


def test_profile_evidence_and_account_visibility(directory, monkeypatch):
    client, user = directory
    response = client.get(COMPANIES + "/1")
    assert "no-store" in response.headers["cache-control"]
    data = response.json()
    assert data["verified"] and not data["account_verified"]
    assert "plan" not in data and "growth" not in response.text
    assert len(data["history"]) == 12
    assert sum(p["count"] for p in data["history"]) == 3
    assert data["breakdown"]["skills"] == [{"label": "SQL", "count": 1}]
    assert data["breakdown"]["roles"] == [{"label": "Analyst", "count": 3}]
    assert client.get(COMPANIES + "/2").json()["total"] == 0
    assert client.get(COMPANIES + "/999").status_code == 404
    monkeypatch.setattr(settings, "ADMIN_EMAILS", user.email)
    assert client.get(COMPANIES + "/1").json()["plan"] == "growth"


def test_vacancies_exclude_merged_and_other_companies(directory):
    client, _ = directory
    path = COMPANIES + "/1/vacancies"
    for state, ids in (("all", {1, 2, 3}), ("active", {1, 2}), ("inactive", {3})):
        payload = client.get(path, params={"state": state}).json()
        assert {row["id"] for row in payload["items"]} == ids
        assert payload["total"] == len(ids)
        for item in payload["items"]:
            assert item["listing_url"] == f"https://example.org/{item['id']}"
            assert "url" not in item and "source_url" not in item
    assert client.get(path + "?limit=1&offset=1").json()["items"][0]["id"] == 2
    assert client.get(COMPANIES + "/2/vacancies").json()["items"] == []
    assert client.get(COMPANIES + "/99/vacancies").status_code == 404
