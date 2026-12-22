from datetime import datetime

from app.db.models import JobPost, Location, Organization
from app.services.search import search_jobs


def test_search_jobs_no_match_fallback_returns_canonical_results_payload(
    db_session_factory,
):
    db = db_session_factory()

    payload = search_jobs(db, q="zzzxxyy-unmatched-query", limit=5, offset=0)

    assert payload["results"] == payload["jobs"]
    assert payload["results"] == []
    assert payload["total"] == 0
    assert payload["has_more"] is False
    assert payload["title_clusters"] == []
    assert payload["companies_hiring"] == []
    assert payload["meta"]["message"] == "No exact matches found"

    db.close()


def test_degree_and_regular_pages_respect_filters(db_session_factory, monkeypatch):
    monkeypatch.setattr(
        "app.services.search.get_careers_for_degree", lambda _: ["Analyst"]
    )
    monkeypatch.setattr("app.services.search.is_hash_fallback_active", lambda: True)
    with db_session_factory() as db:
        org = Organization(name="Example", sector="tech")
        loc = Location(raw="Nakuru", region="Nakuru")
        db.add_all([org, loc])
        db.flush()
        for index, score in enumerate([0.9, 0.9, 0.1]):
            db.add(
                JobPost(
                    source="example",
                    url=f"https://example.org/{index}",
                    url_hash=f"example-{index}",
                    title_raw="Data Analyst",
                    org_id=org.id,
                    location_id=loc.id,
                    seniority="mid",
                    first_seen=datetime(2026, 1, 1),
                    quality_score=score,
                    is_active=True,
                )
            )
        db.commit()
        for query in ("I studied statistics", "Analyst"):
            filters = dict(q=query, limit=1, high_confidence_only=True, seniority="mid")
            first = search_jobs(db, county="Nakuru", **filters)
            second = search_jobs(db, county="Nakuru", offset=1, **filters)
            assert first["has_more"] and not second["has_more"]
            assert first["results"][0]["id"] != second["results"][0]["id"]
            assert search_jobs(db, county="Mombasa", **filters)["results"] == []
            assert search_jobs(db, sector="finance", **filters)["results"] == []
