"""TODO-F04: saved-search preview uses delivery rules and writes nothing."""

from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.user_routes import router as user_router
from app.db.database import get_db
from app.db.models import (
    JobAlert,
    JobAlertDelivery,
    ProcessingLog,
    User,
    UserNotification,
)
from app.services.auth_service import get_current_user
from app.services.job_alert_service import process_job_alerts


def _create_user(db_session_factory, *, email="preview@example.com") -> int:
    db = db_session_factory()
    user = User(
        uuid=f"preview-user-{email}",
        email=email,
        hashed_password="not-used",
        full_name="Preview Seeker",
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    user_id = user.id
    db.close()
    return user_id


def _create_test_app(db_session_factory, current_user_id: int) -> FastAPI:
    app = FastAPI()
    app.include_router(user_router, prefix="/api/users")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    async def override_get_current_user():
        db = db_session_factory()
        try:
            return db.execute(
                select(User).where(User.id == current_user_id)
            ).scalar_one()
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    return app


def _job_payload(
    job_id: int,
    title: str,
    *,
    first_seen: datetime,
    organization="Acme",
    location="Nairobi",
) -> dict:
    return {
        "id": job_id,
        "title": title,
        "organization": organization,
        "location": location,
        "url": f"https://example.org/jobs/{job_id}",
        "apply_url": f"/r/apply/{job_id}",
        "first_seen": first_seen.isoformat(),
    }


def _row_counts(db_session_factory) -> dict[str, int]:
    db = db_session_factory()
    try:
        return {
            "alerts": db.scalar(select(func.count()).select_from(JobAlert)),
            "deliveries": db.scalar(select(func.count()).select_from(JobAlertDelivery)),
            "notifications": db.scalar(
                select(func.count()).select_from(UserNotification)
            ),
            "logs": db.scalar(select(func.count()).select_from(ProcessingLog)),
        }
    finally:
        db.close()


def test_preview_returns_count_top_results_and_creates_no_rows(
    db_session_factory, monkeypatch
):
    user_id = _create_user(db_session_factory)
    app = _create_test_app(db_session_factory, user_id)
    now = datetime.utcnow()
    jobs = [
        _job_payload(
            job_id,
            f"Data Analyst {job_id}",
            first_seen=now - timedelta(minutes=10),
        )
        for job_id in range(101, 108)
    ]
    observed: list[dict] = []

    def fake_search_jobs(_db, **kwargs):
        observed.append(dict(kwargs))
        return {"results": jobs}

    monkeypatch.setattr("app.services.search.search_jobs", fake_search_jobs)
    before = _row_counts(db_session_factory)

    with TestClient(app) as client:
        response = client.post(
            "/api/users/job-alerts/preview",
            json={
                "query": "  data analyst  ",
                "filters": {
                    "location": "Nairobi",
                    "high_confidence_only": True,
                    "not_a_filter": "ignored",
                },
                "frequency": "daily",
            },
        )
        assert response.status_code == 200
        payload = response.json()

        second = client.post(
            "/api/users/job-alerts/preview",
            json={
                "query": "data analyst",
                "filters": {"location": "Nairobi"},
                "frequency": "daily",
            },
        )
        assert second.status_code == 200

        blank = client.post(
            "/api/users/job-alerts/preview",
            json={"query": "   ", "filters": {}, "frequency": "daily"},
        )
        assert blank.status_code == 422

        bad_frequency = client.post(
            "/api/users/job-alerts/preview",
            json={"query": "analyst", "filters": {}, "frequency": "hourly"},
        )
        assert bad_frequency.status_code == 422

    assert payload["count"] == 7
    assert [job["id"] for job in payload["results"]] == [101, 102, 103, 104, 105]
    assert payload["reason"] is None
    assert payload["window_hours"] == 24
    assert payload["is_capped"] is False
    assert "7 matching jobs" in payload["message"]
    assert payload["filters_applied"] == {"location": "Nairobi"}
    assert observed[0] == {
        "q": "data analyst",
        "high_confidence_only": True,
        "location": "Nairobi",
    }
    assert observed[1] == {
        "q": "data analyst",
        "high_confidence_only": False,
        "location": "Nairobi",
    }
    assert _row_counts(db_session_factory) == before


def test_preview_requires_authentication(db_session_factory):
    app = FastAPI()
    app.include_router(user_router, prefix="/api/users")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        response = client.post(
            "/api/users/job-alerts/preview",
            json={"query": "analyst", "filters": {}, "frequency": "daily"},
        )
    assert response.status_code == 401


def test_preview_and_delivery_share_matching_rules_and_results(
    db_session_factory, monkeypatch
):
    user_id = _create_user(db_session_factory)
    app = _create_test_app(db_session_factory, user_id)
    now = datetime.utcnow()
    jobs = [
        _job_payload(11, "Data Analyst", first_seen=now - timedelta(minutes=10)),
        _job_payload(12, "Reporting Analyst", first_seen=now - timedelta(minutes=5)),
    ]
    observed: list[dict] = []

    def fake_search_jobs(_db, **kwargs):
        observed.append(dict(kwargs))
        return {"results": jobs}

    monkeypatch.setattr("app.services.search.search_jobs", fake_search_jobs)
    criteria = {
        "query": "analyst",
        "filters": {"location": "Nairobi", "seniority": "mid", "unused": "x"},
        "frequency": "daily",
    }

    with TestClient(app) as client:
        preview = client.post("/api/users/job-alerts/preview", json=criteria)
        assert preview.status_code == 200
        preview_payload = preview.json()
        assert preview_payload["count"] == 2
        assert [job["id"] for job in preview_payload["results"]] == [11, 12]
        assert _row_counts(db_session_factory)["alerts"] == 0

        created = client.post(
            "/api/users/job-alerts",
            json={
                "name": "Analyst roles",
                "query": criteria["query"],
                "filters": criteria["filters"],
                "frequency": criteria["frequency"],
                "delivery_methods": [],
            },
        )
        assert created.status_code == 200

    result = process_job_alerts(
        "daily",
        session_factory=db_session_factory,
        now=now,
        email_enabled=False,
    )
    assert result["notifications_created"] == 1
    assert result["jobs_alerted"] == 2
    assert (
        observed[0]
        == observed[1]
        == {
            "q": "analyst",
            "high_confidence_only": False,
            "location": "Nairobi",
            "seniority": "mid",
        }
    )

    db = db_session_factory()
    notification = db.execute(select(UserNotification)).scalar_one()
    assert notification.data["job_ids"] == [
        job["id"] for job in preview_payload["results"]
    ]
    db.close()


def test_preview_empty_states_explain_no_match_window_and_confidence(
    db_session_factory, monkeypatch
):
    user_id = _create_user(db_session_factory)
    app = _create_test_app(db_session_factory, user_id)
    now = datetime.utcnow()
    state = {"jobs": []}

    def fake_search_jobs(_db, **kwargs):
        if kwargs.get("high_confidence_only") and state.get("hide_high_confidence"):
            return {"results": []}
        return {"results": list(state["jobs"])}

    monkeypatch.setattr("app.services.search.search_jobs", fake_search_jobs)

    with TestClient(app) as client:
        state["jobs"] = []
        empty = client.post(
            "/api/users/job-alerts/preview",
            json={
                "query": "astronaut",
                "filters": {"location": "Mars"},
                "frequency": "daily",
            },
        )
        assert empty.status_code == 200
        empty_payload = empty.json()
        assert empty_payload["count"] == 0
        assert empty_payload["results"] == []
        assert empty_payload["reason"] == "no_matches"
        assert "astronaut" in empty_payload["message"]
        assert "location: Mars" in empty_payload["message"]
        assert "Try broader keywords" in empty_payload["message"]

        old_job = _job_payload(
            21,
            "Old Analyst",
            first_seen=now - timedelta(days=3),
        )
        state["jobs"] = [old_job]
        stale = client.post(
            "/api/users/job-alerts/preview",
            json={"query": "analyst", "filters": {}, "frequency": "daily"},
        )
        assert stale.status_code == 200
        stale_payload = stale.json()
        assert stale_payload["count"] == 0
        assert stale_payload["total_matches"] == 1
        assert stale_payload["reason"] == "outside_window"
        assert "24 hours" in stale_payload["message"]
        assert "wider frequency" in stale_payload["message"]

        weekly = client.post(
            "/api/users/job-alerts/preview",
            json={"query": "analyst", "filters": {}, "frequency": "weekly"},
        )
        assert weekly.status_code == 200
        weekly_payload = weekly.json()
        assert weekly_payload["count"] == 1
        assert weekly_payload["window_hours"] == 168
        assert weekly_payload["results"][0]["id"] == 21

        recent_job = _job_payload(
            22,
            "Recent Analyst",
            first_seen=now - timedelta(minutes=15),
        )
        state["jobs"] = [recent_job]
        state["hide_high_confidence"] = True
        confidence = client.post(
            "/api/users/job-alerts/preview",
            json={
                "query": "analyst",
                "filters": {"high_confidence_only": True},
                "frequency": "daily",
            },
        )
        assert confidence.status_code == 200
        confidence_payload = confidence.json()
        assert confidence_payload["count"] == 0
        assert confidence_payload["total_matches"] == 1
        assert confidence_payload["reason"] == "high_confidence_only"
        assert "High confidence only" in confidence_payload["message"]

    # Preview never inserts alerts, notifications, deliveries or processing logs.
    assert _row_counts(db_session_factory) == {
        "alerts": 0,
        "deliveries": 0,
        "notifications": 0,
        "logs": 0,
    }


def test_preview_ui_contract():
    frontend = Path(__file__).resolve().parents[2] / "frontend"
    index_html = (frontend / "index.html").read_text(encoding="utf-8")
    main_js = (frontend / "js" / "main.js").read_text(encoding="utf-8")
    css = (frontend / "styles" / "seeker.css").read_text(encoding="utf-8")

    assert "onclick=" not in index_html
    assert 'id="jobAlertPreviewBtn"' in index_html
    assert 'type="button" id="jobAlertPreviewBtn"' in index_html
    assert 'id="jobAlertPreview"' in index_html
    assert "/users/job-alerts/preview" in main_js
    assert "renderJobAlertPreview" in main_js
    assert "escapeHtml(item.title" in main_js
    assert "safeUrl(item.apply_url" in main_js
    assert ".alert-preview-empty" in css
