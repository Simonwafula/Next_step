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
