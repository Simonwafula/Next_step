"""AUD-37: relevance ranking runs over candidates before the page is cut."""

from datetime import datetime, timedelta

from sqlalchemy import select

from app.db.models import JobPost, TitleNorm
from app.services.search import search_jobs

STRONG_INDEX = 25  # oldest-but-one: outside the first SQL page of recent rows


def _seed(db, count=30):
    title_norm = TitleNorm(family="finance", canonical_title="Accountant", aliases={})
    db.add(title_norm)
    db.flush()
    base = datetime(2026, 6, 1)
    for i in range(count):
        db.add(
            JobPost(
                source="greenhouse" if i == STRONG_INDEX else "test",
                url=f"https://example.test/rank/{i}",
                title_raw=f"Accountant role {i}",
                title_norm_id=title_norm.id,
                seniority="mid",
                currency="KES",
                first_seen=base - timedelta(days=i),
                last_seen=base,
                is_active=True,
            )
        )
    db.commit()


def _ids(payload):
    return [r["id"] for r in payload["results"]]


def test_first_page_is_the_top_of_the_full_ranking(db_session_factory):
    db = db_session_factory()
    _seed(db)
    full = search_jobs(db, q="accountant", limit=30, offset=0)
    page = search_jobs(db, q="accountant", limit=5, offset=0)
    strong = db.execute(
        select(JobPost.id).where(
            JobPost.url == f"https://example.test/rank/{STRONG_INDEX}"
        )
    ).scalar_one()
    db.close()

    assert len(_ids(full)) == 30
    assert _ids(full)[0] == strong
    assert _ids(page) == _ids(full)[:5]
    assert strong in _ids(page)


def test_offset_pages_are_consistent_with_the_full_ranking(db_session_factory):
    db = db_session_factory()
    _seed(db)
    full = search_jobs(db, q="accountant", limit=30, offset=0)
    second = search_jobs(db, q="accountant", limit=5, offset=5)
    db.close()

    assert _ids(second) == _ids(full)[5:10]
    assert second["has_more"] is True


def test_pages_cross_candidate_window_without_duplicates(
    db_session_factory, monkeypatch
):
    from app.services import search

    monkeypatch.setattr(search, "RANK_CANDIDATE_LIMIT", 10)
    with db_session_factory() as db:
        _seed(db, count=22)
        pages = [
            search_jobs(db, q="accountant", limit=7, offset=i) for i in (0, 7, 14, 21)
        ]
    assert [p["has_more"] for p in pages] == [True, True, True, False]
    assert len({job for p in pages for job in _ids(p)}) == 22
