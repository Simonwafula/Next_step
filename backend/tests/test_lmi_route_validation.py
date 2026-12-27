"""Validation tests for public LMI/insights route parameters (H-06)."""

from app.api.routes import api_router
from app.db.database import get_db
from fastapi import FastAPI
from fastapi.testclient import TestClient


def _make_app(db_session_factory):
    app = FastAPI()
    app.include_router(api_router, prefix="/api")

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return app


def test_trending_skills_rejects_out_of_range_days(db_session_factory):
    app = _make_app(db_session_factory)
    with TestClient(app) as client:
        too_low = client.get("/api/lmi/trending-skills?days=0")
        too_high = client.get("/api/lmi/trending-skills?days=400")
        ok = client.get("/api/lmi/trending-skills?days=7")

    assert too_low.status_code == 422, too_low.text
    assert too_high.status_code == 422, too_high.text
    assert ok.status_code == 200, ok.text


def test_market_trends_rejects_out_of_range_days(db_session_factory):
    app = _make_app(db_session_factory)
    with TestClient(app) as client:
        assert client.get("/api/lmi/market-trends?days=0").status_code == 422
        assert client.get("/api/lmi/market-trends?days=400").status_code == 422
        assert client.get("/api/lmi/market-trends?days=30").status_code == 200


def test_trending_transitions_rejects_out_of_range_days(db_session_factory):
    app = _make_app(db_session_factory)
    with TestClient(app) as client:
        assert client.get("/api/trending-transitions?days=0").status_code == 422
        assert client.get("/api/trending-transitions?days=400").status_code == 422
        assert client.get("/api/trending-transitions?days=30").status_code == 200
