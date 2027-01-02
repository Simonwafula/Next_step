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


def test_both_paths_report_only_usable_destinations(db_session_factory):
    from app.services.job_links import destination

    with db_session_factory() as db:
        job = JobPost(
            title_raw="Data Analyst",
            source="fixture",
            url="https://example.org/role",
            source_url="https://example.org/listing",
        )
        db.add(job)
        db.commit()
        for value, action in (
            ("https://example.org/apply", "apply"),
            ("https://example.org/listing/", "listing"),
            ("javascript:invalid", "listing"),
            ("https:///missing-host", "listing"),
            ("https://example.org:bad", "listing"),
            (None, "listing"),
        ):
            job.application_url = value
            db.commit()
            assert destination(job) == (
                value if action == "apply" else job.source_url,
                action,
            )
            for q in ("economics degree", "analyst"):
                row = search_jobs(db, q=q)["results"][0]
                assert row["action"] == action
                assert row["apply_url"] == f"/r/apply/{job.id}"
        job.url = "unavailable"
        job.source_url = None
        db.commit()
        for q in ("economics degree", "analyst"):
            row = search_jobs(db, q=q)["results"][0]
            assert row["action"] is row["apply_url"] is None


def test_lever_form_is_retained_on_refresh(db_session_factory, monkeypatch):
    from app.ingestion.connectors import lever

    post = {"hostedUrl": "https://example.org/job", "text": "Auditor"}
    monkeypatch.setattr(
        lever.httpx, "get", lambda *a, **k: lever.httpx.Response(200, json=[post])
    )
    with db_session_factory() as db:
        assert lever.ingest_lever(db, board_token="fixture") == 1
        assert search_jobs(db, q="Auditor")["results"][0]["action"] == "listing"
        post["applyUrl"] = "https://example.org/form"
        assert lever.ingest_lever(db, board_token="fixture") == 0
        result = search_jobs(db, q="accounting degree")["results"][0]
        assert result["action"] == "apply"
        assert result["application_url"] == post["applyUrl"]


def test_combined_keyword_paths_keep_all_eligible_matches_once(db_session_factory):
    from app.db.models import TitleNorm

    with db_session_factory() as db:
        for index, fields in enumerate(
            [
                {"description_raw": "auditor"},
                {"description_clean": "auditor Excel", "description_raw": "old"},
                {"requirements_raw": "auditor"},
                {"title_norm": TitleNorm(canonical_title="Auditor", family="finance")},
                {"title_raw": "Auditor", "requirements_raw": "auditor Excel"},
                {"description_raw": "auditor", "description_clean": "unrelated"},
                {"title_raw": "Auditor", "expiry_observed_at": datetime(2026, 1, 1)},
            ],
            1,
        ):
            db.add(
                JobPost(
                    id=index,
                    source="fixture",
                    url=f"https://example.org/{index}",
                    title_raw=fields.pop("title_raw", "Assistant"),
                    **fields,
                )
            )
        db.commit()

        def page(offset):
            result = search_jobs(
                db, q="auditor, Excel, Mombasa", limit=2, offset=offset
            )
            return [job["id"] for job in result["results"]]

        assert set(page(0)) == {2, 5}
        assert sorted(page(2) + page(4)) == [1, 3, 4]
