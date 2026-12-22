"""Management totals and authorization using the application's access tokens."""

import json
from datetime import datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.management_routes import router
from app.core.config import settings
from app.db.database import get_db
from app.db.models import (
    EmployerAccount,
    JobDedupeMap,
    JobEntities,
    JobPost,
    JobSkill,
    Location,
    Organization,
    Skill,
    TitleAdjacency,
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
    assert audit(complete, directories=True)["metrics"]["active"]["count"] == 0
    assert complete.read_bytes() == before
    with sqlite3.connect(complete) as connection:
        connection.execute("DROP TABLE job_entities")
    assert "job_entities" in audit(complete, directories=True)["missing_schema"]
    assert "missing_schema" not in audit(complete)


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


POSTINGS = "/api/management/vacancies"


@pytest.mark.parametrize("role", ["ordinary", "viewer", "finance"])
def test_posting_access(staff, monkeypatch, role):
    client, _, user = staff
    monkeypatch.setattr(settings, "MANAGEMENT_ROLES", json.dumps({user.uuid: role}))
    for url in (POSTINGS, POSTINGS + "/1"):
        assert client.get(url).status_code == 403
    del client.headers["Authorization"]
    assert client.get(POSTINGS + "/1").status_code == 401


def test_posting_totals(directory):
    client, _ = directory
    overview = client.get(URL).json()
    for state in ("active", "inactive", "indexed", "merged", "pending"):
        response = client.get(POSTINGS, params={"state": state})
        assert "no-store" in response.headers["cache-control"]
        assert response.json()["total"] == overview["metrics"][state]["count"]
    for key, value in overview["coverage"].items():
        params = {"state": "active", "missing": key}
        assert client.get(POSTINGS, params=params).json()["total"] == value["missing"]
    data = client.get(POSTINGS).json()
    assert {item["id"] for item in data["items"]} == {1, 2, 3, 5, 6, 7}
    assert client.get(POSTINGS + "?missing=unlinked").json()["total"] == 1
    assert client.get(POSTINGS + "?missing=company").json()["total"] == 2
    assert client.get(POSTINGS + "?q=%25").json()["total"] == 3
    assert client.get(POSTINGS + "?offset=10").json()["total"] == 6
    assert client.get(POSTINGS + "?limit=1&offset=1").json()["items"][0]["id"] == 6
    assert client.get(POSTINGS + "?limit=101").status_code == 422
    assert client.get(POSTINGS + "?state=expired").status_code == 422
    assert (
        client.get(POSTINGS + "?since=2026-02-01&until=2026-01-01").status_code == 422
    )


def test_posting_search_and_detail(directory, staff):
    client, _ = directory
    _, db, _ = staff
    post = db.get(JobPost, 1)
    post.first_seen = datetime(2024, 7, 2, 23, 59, 59)
    post.description_raw = "A <script>test</script> advert"
    post.description_clean = "A test advert"
    post.requirements_raw = "Forecasting"
    post.application_url = "https://example.org/form"
    post.seniority = "Junior"
    db.add(JobEntities(job_id=1, experience={"value": 0, "evidence": "irrelevant"}))
    db.get(JobPost, 2).salary_min = 0
    db.get(JobPost, 2).application_url = "javascript:void(0)"
    db.commit()
    params = dict(
        q="sql",
        sector="energy",
        location="nakuru",
        source="EXAMPLE",
        seniority="jun",
        years=0,
        currency="kes",
        paid=True,
        since="2024-07-02",
        until="2024-07-02",
        title=" analyst ",
    )
    (item,) = client.get(POSTINGS, params=params).json()["items"]
    assert item["id"] == 1 and not item["missing"]
    assert "description_raw" not in item
    assert client.get(POSTINGS + "?q=forecast").json()["total"] == 1
    assert client.get(POSTINGS + "?years=2").json()["total"] == 0
    assert client.get(POSTINGS + "?paid=false").json()["total"] == 1
    assert client.get(POSTINGS + "?currency=KES").json()["total"] == 5
    response = client.get(POSTINGS + "/1")
    assert "no-store" in response.headers["cache-control"]
    data = response.json()
    assert data["title_id"] == 1
    assert data["skills"] == ["SQL"] and data["experience_years"] == 0
    assert data["description_raw"] == post.description_raw
    assert data["application_url"] == post.application_url
    assert data["listing_url"] == post.url and "apply_url" not in data
    assert "irrelevant" not in response.text and "growth" not in response.text
    for job_id, state in ((2, "pending"), (4, "merged")):
        item = client.get(f"{POSTINGS}/{job_id}").json()
        assert item["duplicate"] == state and item["canonical_job_id"] == 1
        assert item["application_url"] is None
    assert client.get(POSTINGS + "/999").status_code == 404


ROLES = "/api/management/roles"


@pytest.mark.parametrize("role", ["ordinary", "viewer", "finance"])
def test_role_directory_permissions(staff, monkeypatch, role):
    client, _, user = staff
    monkeypatch.setattr(settings, "MANAGEMENT_ROLES", json.dumps({user.uuid: role}))
    for path in (ROLES, ROLES + "/1"):
        assert client.get(path).status_code == 403
    del client.headers["Authorization"]
    assert client.get(ROLES).status_code == 401


def test_occupations_reconcile_variants_and_drilldown(directory, staff):
    client, _ = directory
    _, db, _ = staff
    db.add_all(
        [
            TitleNorm(id=2, family="Finance", canonical_title=" analyst "),
            TitleNorm(id=3, family="Legal", canonical_title="Counsel"),
            TitleNorm(id=4, family="Other", canonical_title="N/A"),
            TitleNorm(id=5, family="Data", canonical_title="Unused"),
            TitleAdjacency(title_a="Counsel", title_b=" ANALYST ", similarity=0.8),
            TitleAdjacency(title_a="Analyst", title_b="counsel", similarity=0.7),
            TitleAdjacency(title_a="Analyst", title_b="analyst", similarity=1),
            JobEntities(job_id=1, experience={"value": 0}),
        ]
    )
    db.flush()
    db.get(JobPost, 1).seniority = "Entry"
    db.get(JobPost, 2).title_norm_id = 2
    db.get(JobPost, 2).title_raw = "Budget officer 100%"
    db.get(JobPost, 2).currency = "usd"
    db.get(JobPost, 3).title_norm_id = 3
    db.get(JobPost, 5).title_norm_id = 4
    db.get(JobPost, 7).salary_min = None
    db.commit()
    overview = client.get(URL).json()
    data = client.get(ROLES).json()
    assert data["total"] == overview["metrics"]["roles"]["count"] == 1
    (item,) = data["items"]
    assert item["active"] == 4 and item["employers"] == 2
    assert item["entry"] == 1 and item["entry_percent"] == 25
    assert item["families"] == 2
    for params in ({"family": "finance"}, {"q": "%"}, {"q": "BUDGET"}):
        assert client.get(ROLES, params=params).json()["items"] == [item]
    assert client.get(ROLES + "?q=unused").json()["total"] == 0
    assert client.get(ROLES + "?state=all&offset=10").json()["total"] == 2
    assert (
        client.get(ROLES + "?state=all&limit=1&offset=1").json()["items"][0]["id"] == 3
    )
    (historical,) = client.get(ROLES + "?state=historical").json()["items"]
    assert historical["entry_percent"] is None
    assert client.get(ROLES + "?sort=invalid").status_code == 422
    assert client.get(ROLES + "?limit=101").status_code == 422
    for i in (4, 5, 999):
        assert client.get(f"{ROLES}/{i}").status_code == 404
    response = client.get(ROLES + "/2")
    assert "no-store" in response.headers["cache-control"]
    profile = response.json()
    assert profile["id"] == 1 and profile["total"] == 4
    assert len(profile["history"]) == 12
    assert sum(month["count"] for month in profile["history"]) == 4
    assert profile["related"] == [{"id": 3, "title": "Counsel"}]
    assert [r["count"] for r in profile["employer_list"]] == [2, 1]
    breakdown = profile["breakdown"]
    assert breakdown["skills"] == [{"label": "SQL", "count": 1}]
    assert breakdown["years"] == [{"label": "0", "count": 1}]
    assert breakdown["pay"] == [
        {"label": "KES", "count": 2},
        {"label": "USD", "count": 1},
    ]
    jobs = client.get(POSTINGS, params={"title": profile["title"], "state": "active"})
    assert jobs.json()["total"] == profile["active"]


def test_role_history_excludes_merged_records(directory):
    client, _ = directory
    profile = client.get(ROLES + "/1").json()
    assert profile["active"] == 5 and profile["total"] == 6
    assert sum(month["count"] for month in profile["history"]) == 6
    assert profile["related"] == []
    assert profile["breakdown"]["education"] == [{"label": "Degree", "count": 6}]


REQUIREMENTS = "/api/management/requirements"


@pytest.mark.parametrize("role", ["ordinary", "viewer", "finance"])
def test_requirement_permissions(staff, monkeypatch, role):
    client, _, user = staff
    monkeypatch.setattr(settings, "MANAGEMENT_ROLES", json.dumps({user.uuid: role}))
    for url in (REQUIREMENTS, REQUIREMENTS + "/profile?kind=skill&name=SQL"):
        assert client.get(url).status_code == 403
    del client.headers["Authorization"]
    assert client.get(REQUIREMENTS).status_code == 401


def test_requirement_counts_and_exact_filters(directory, staff):
    client, _ = directory
    _, db, _ = staff
    db.add_all(
        [
            Skill(id=2, name=" sql "),
            Skill(id=3, name="SQL Server"),
            Skill(id=4, name="C++"),
            Skill(id=5, name="Unknown"),
        ]
    )
    db.flush()
    for job, skill in ((1, 2), (1, 3), (2, 2), (3, 4), (4, 1), (5, 3), (7, 5)):
        db.add(JobSkill(job_post_id=job, skill_id=skill))
    db.get(JobPost, 2).education = " degree "
    db.get(JobPost, 7).education = "N/A"
    db.commit()
    page = client.get(REQUIREMENTS).json()
    assert page["total"] == 2
    assert client.get(REQUIREMENTS + "?q=%25").json()["total"] == 0
    assert client.get(REQUIREMENTS + "?state=all&offset=9").json()["total"] == 3
    assert client.get(REQUIREMENTS + "?limit=101").status_code == 422
    assert client.get(REQUIREMENTS + "?kind=other").status_code == 422
    assert (
        client.get(REQUIREMENTS + "?state=historical").json()["items"][0]["name"]
        == "C++"
    )
    for kind, name, active, total in (
        ("skill", "SQL", 2, 2),
        ("education", "Degree", 4, 5),
    ):
        response = client.get(
            REQUIREMENTS + "/profile", params={"kind": kind, "name": name}
        )
        assert "no-store" in response.headers["cache-control"]
        result = response.json()
        assert result["total"] == total and result["active"] == active
        assert sum(m["count"] for m in result["history"]) == total
        assert result["roles"] == 1
        assert result["breakdown"]["roles"] == [{"label": "Analyst", "count": active}]
        assert result["breakdown"]["employers"][0]["count"] == 2
        params = {kind: name, "state": "active"}
        assert client.get(POSTINGS, params=params).json()["total"] == active
        if kind == "skill":
            assert result["breakdown"]["skills"] == [
                {"label": "SQL Server", "count": 1}
            ]
            assert result["breakdown"]["education"] == [{"label": "Degree", "count": 2}]
    both = client.get(POSTINGS, params={"skill": " sql ", "education": "degree"})
    assert both.json()["total"] == 2
    pair = client.get(POSTINGS, params={"skill": "SQL", "also_skill": "SQL Server"})
    assert pair.json()["total"] == 1
    assert (
        client.get(REQUIREMENTS + "/profile?kind=skill&name=unknown").status_code == 404
    )


MARKET = "/api/management/market"


@pytest.mark.parametrize("role", ["ordinary", "viewer", "finance"])
def test_market_permissions(staff, monkeypatch, role):
    client, _, user = staff
    monkeypatch.setattr(settings, "MANAGEMENT_ROLES", json.dumps({user.uuid: role}))
    assert client.get(MARKET).status_code == 403
    del client.headers["Authorization"]
    assert client.get(MARKET).status_code == 401


def test_market_windows_and_rankings(directory, staff):
    client, _ = directory
    _, db, _ = staff
    for i, observed in enumerate(
        [
            datetime(2024, 2, 29, 23, 59, 59),
            datetime(2024, 2, 1),
            datetime(2024, 1, 1),
            datetime(2024, 2, 4),
            datetime(2024, 3, 1),
            datetime(2024, 1, 31, 23, 59),
            datetime(2023, 12, 31),
        ],
        1,
    ):
        db.get(JobPost, i).first_seen = observed
    db.get(JobPost, 6).source = "Another"
    db.get(JobPost, 1).seniority = "Entry"
    db.get(JobPost, 2).salary_min = None
    db.commit()
    params = {"through": "2024-02", "months": 1}
    response = client.get(MARKET, params=params)
    assert "no-store" in response.headers["cache-control"]
    data = response.json()
    assert data["recent"]["until"] == "2024-02-29"
    assert data["recent"]["postings"] == data["prior"]["postings"] == 2
    assert data["recent"]["companies"] == data["recent"]["roles"] == 1
    assert data["recent"]["entry"] == data["recent"]["salary"] == 1
    assert len(data["history"]) == 12
    assert [m["count"] for m in data["history"][-3:]] == [1, 2, 2]
    assert data["rankings"]["skill"] == [{"label": "SQL", "recent": 1, "prior": 0}]
    assert data["rankings"]["title"] == [{"label": "Analyst", "recent": 2, "prior": 2}]
    for sort, label in (("rising", "example"), ("falling", "Another")):
        ranked = client.get(MARKET, params={**params, "sort": sort}).json()["rankings"]
        assert ranked["source"][0]["label"] == label
        assert ranked["title"] == []
    filters = {"location": "nakuru", "sector": "energy", "source": "EXAMPLE"}
    result = client.get(MARKET, params={**params, **filters}).json()
    assert result["recent"]["postings"] == 1 and not result["prior"]["postings"]
    for period in ("recent", "prior"):
        window = result[period]
        query = {**filters, "since": window["since"], "until": window["until"]}
        assert client.get(POSTINGS, params=query).json()["total"] == window["postings"]


def test_market_rejects_partial_periods_and_handles_empty(directory):
    client, _ = directory
    for query in (
        "months=0",
        "months=7",
        "through=2024-13",
        "through=9999-12",
        "sort=other",
    ):
        assert client.get(MARKET + "?" + query).status_code == 422
    data = client.get(MARKET + "?months=6&through=2020-01").json()
    assert data["prior"]["since"] == "2019-02-01"
    assert data["recent"]["postings"] == 0 and not any(data["rankings"].values())
    assert client.get(MARKET).json()["through"] < datetime.utcnow().strftime("%Y-%m")


def test_midnight_without_fractional_seconds(directory, staff):
    client, _ = directory
    _, db, _ = staff
    db.execute(text("UPDATE job_post SET first_seen='2024-02-01 00:00:00'"))
    db.commit()
    report = client.get(MARKET + "?through=2024-02&months=1").json()
    assert report["recent"]["postings"] == 6
    assert report["prior"]["postings"] == 0
    assert report["rankings"]["title"][0]["recent"] == 6
    assert client.get(POSTINGS + "?since=2024-02-01").json()["total"] == 6
    assert client.get(POSTINGS + "?until=2024-01-31").json()["total"] == 0
