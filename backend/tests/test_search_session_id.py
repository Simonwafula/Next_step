"""DS-13: search logs and apply events share one visitor session id.

The offline evaluation harness joins `SearchServingLog.session_id` with
`UserAnalytics.session_id`. Before this fix the search route passed
`session_id=None`, so every evaluation returned zero examples.
"""

from datetime import datetime

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.redirect_routes import router as redirect_router
from app.api.routes import api_router
from app.db.database import get_db
from app.db.models import JobPost, SearchServingLog, UserAnalytics
from app.services.auth_service import get_current_user_optional
from app.services.evaluation_service import evaluate_search_offline


def _build_app(db_session_factory):
    app = FastAPI()
    app.include_router(api_router, prefix="/api")
    app.include_router(redirect_router)

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    async def override_current_user_optional():
        return None

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user_optional] = override_current_user_optional
    return app


def _seed_job(db_session_factory) -> int:
    db = db_session_factory()
    job = JobPost(
        source="test",
        url="https://example.test/jobs/ds13",
        url_hash="hash-ds13",
        application_url="https://example.test/apply/ds13",
        title_raw="Data Analyst",
        first_seen=datetime.utcnow(),
        is_active=True,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    job_id = job.id
    db.close()
    return job_id


def test_search_log_and_apply_event_share_session_id(db_session_factory, monkeypatch):
    job_id = _seed_job(db_session_factory)

    monkeypatch.setattr(
        "app.api.routes.search_jobs",
        lambda *args, **kwargs: {
            "results": [
                {
                    "id": job_id,
                    "title": "Data Analyst",
                    "similarity_score": 90.0,
                }
            ],
            "title_clusters": [],
            "companies_hiring": [],
            "total": 1,
            "limit": 20,
            "offset": 0,
            "has_more": False,
        },
    )

    app = _build_app(db_session_factory)
    with TestClient(app) as client:
        search_resp = client.get("/api/search", params={"q": "data analyst"})
        assert search_resp.status_code == 200
        session_id = search_resp.cookies.get("ns_session")
        assert session_id, "search must set the ns_session cookie"

        apply_resp = client.get(f"/r/apply/{job_id}", follow_redirects=False)
        assert apply_resp.status_code == 307

    db = db_session_factory()
    search_log = db.execute(select(SearchServingLog)).scalars().one()
    assert search_log.session_id == session_id

    apply_event = (
        db.execute(select(UserAnalytics).where(UserAnalytics.event_type == "apply"))
        .scalars()
        .one()
    )
    assert apply_event.session_id == session_id

    evaluation = evaluate_search_offline(db, days_back=30, k=10)
    db.close()

    assert evaluation["searches_with_positive_feedback"] == 1
    assert evaluation["metrics"]["hit_rate_at_k"] == 1.0


def test_search_reuses_existing_session_cookie(db_session_factory, monkeypatch):
    job_id = _seed_job(db_session_factory)

    monkeypatch.setattr(
        "app.api.routes.search_jobs",
        lambda *args, **kwargs: {
            "results": [{"id": job_id, "title": "Data Analyst"}],
            "title_clusters": [],
            "companies_hiring": [],
            "total": 1,
            "limit": 20,
            "offset": 0,
            "has_more": False,
        },
    )

    app = _build_app(db_session_factory)
    with TestClient(app) as client:
        resp = client.get(
            "/api/search",
            params={"q": "data analyst"},
            cookies={"ns_session": "00000000-0000-0000-0000-000000000001"},
        )
        assert resp.status_code == 200
        assert "ns_session" not in resp.cookies

    db = db_session_factory()
    search_log = db.execute(select(SearchServingLog)).scalars().one()
    assert search_log.session_id == "00000000-0000-0000-0000-000000000001"
    db.close()
