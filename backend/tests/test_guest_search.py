from datetime import datetime, timedelta

from app.db.models import JobPost, Location
from app.services.search import search_jobs


def test_rank_before_paging_and_filter_override(db_session_factory):
    with db_session_factory() as db:
        for index, (city, skill) in enumerate(
            [("Nairobi", "Excel"), ("Nairobi", "Excellent"), ("Kisumu", "Excel")]
        ):
            db.add(
                JobPost(
                    id=index + 1,
                    title_raw="Data Analyst",
                    requirements_raw=skill,
                    location=Location(city=city),
                    first_seen=datetime(2026, 1, 1) + timedelta(days=index),
                    source="fixture",
                    url=f"https://example.org/{index}",
                )
            )
        db.commit()

        def first(query, **filters):
            return search_jobs(db, q=query, limit=1, **filters)["results"][0]["id"]

        for query in (
            "economics degree, Excel, Nairobi",
            "data analyst, Excel, Nairobi",
        ):
            assert first(query) == 1
            assert first(query, offset=1) == 2
            assert first(query, location="Kisumu") == 3
            assert first(query, county="Kisumu") == 3
        assert first("economics degree") == 3
        assert first("Data Analyst") == 3
        assert first("I studied economics with Excel in Nairobi") == 1
        assert not search_jobs(db, q="economics degree", location="Nakuru")["results"]


def test_both_paths_use_only_supported_evidence(db_session_factory):
    from app.db.models import JobEntities

    with db_session_factory() as db:
        job = JobPost(
            title_raw="Data Analyst",
            source="fixture",
            url="https://example.org/job",
            description_raw="Excellent communication",
        )
        db.add(job)
        db.flush()
        source = JobEntities(job_id=job.id, entities={"posted_date": "unknown"})
        db.add(source)
        db.commit()
        queries = ("economics degree, Excel, Nairobi", "data analyst, Excel, Nairobi")
        for query in queries:
            result = search_jobs(db, q=query)["results"][0]
            assert "Excel" not in (result["why_match"] or "")
            assert "Nairobi" not in (result["why_match"] or "")
            assert not result["posted_at"] and result["first_seen"]

        job.requirements_raw = "Advanced Excel"
        job.location = Location(city="Nairobi")
        source.entities = {"datePosted": "2026-01-15T00:15:00+03:00"}
        db.commit()
        for query in queries:
            result = search_jobs(db, q=query)["results"][0]
            assert result["why_match"] == "Lists Excel · based in Nairobi"
            assert result["posted_at"] == "2026-01-15"


def test_rss_date_survives_processing(db_session_factory, monkeypatch):
    from app.ingestion.connectors import rss
    from app.services.post_ingestion_processing_service import _upsert_job_entities

    xml = """<item><title>Data Analyst</title><link>https://example.org/ad</link>
    <pubDate>Thu, 15 Jan 2026 00:15:00 +0300</pubDate></item>"""
    monkeypatch.setattr(
        rss.httpx, "get", lambda *a, **k: rss.httpx.Response(200, text=xml)
    )
    with db_session_factory() as db:
        assert rss.ingest_rss(db, url="https://example.org/feed") == 1
        assert rss.ingest_rss(db, url="https://example.org/feed") == 0
        job = db.query(JobPost).one()
        _upsert_job_entities(db, job.id, {"skills": []})
        db.commit()
        result = search_jobs(db, q="economics degree")["results"][0]
        assert result["posted_at"] == "2026-01-15"
