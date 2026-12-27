"""Request and filter limits through the integrated application."""

from fastapi.testclient import TestClient

from app.db.models import JobPost
from app.main import app, MAX_REQUEST_BODY
from app.services.search import search_jobs


def test_cv_multipart_allowance_and_ordinary_body_limit():
    client = TestClient(app)
    large = b"x" * (MAX_REQUEST_BODY + 1)
    # A supported size reaches the authentication guard.
    assert (
        client.post(
            "/api/users/cv/preview", files={"file": ("cv.txt", large)}
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/users/cv/preview", files={"file": ("cv.txt", large * 3)}
        ).status_code
        == 413
    )
    assert client.post("/api/auth/login", content=large).status_code == 413
    assert client.post("/api/auth/login", content=iter([large])).status_code == 413


def test_search_limits():
    client = TestClient(app)
    for params in ({"q": "x" * 501}, {"limit": 0}, {"offset": -1}, {"limit": 51}):
        assert client.get("/api/search", params=params).status_code == 422


def test_wildcards_in_filters_are_literal(db_session_factory):
    with db_session_factory() as db:
        db.add(
            JobPost(
                source="test",
                url="https://example.test/1",
                title_raw="Analyst",
                seniority="junior",
                is_active=True,
            )
        )
        db.commit()
        assert len(search_jobs(db, seniority="junior")["results"]) == 1
        for value in ("jun_or", "jun%"):
            assert search_jobs(db, seniority=value)["results"] == []
