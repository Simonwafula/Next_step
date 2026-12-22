"""DS-02: salary estimates come from stored salary rows.

Acceptance checks:
- the response includes the sample size and an interval;
- a small-sample role is marked low confidence;
- numbers move when test rows change.
"""

from datetime import datetime

from app.db.models import JobPost, TitleNorm
from app.services.salary_service import salary_service
from app.services.search import build_salary_fields, search_jobs


def _add_jobs(
    db,
    title_norm_id,
    count,
    start,
    step,
    *,
    seniority="senior",
    prefix="job",
):
    jobs = []
    for i in range(count):
        value = start + step * i
        jobs.append(
            JobPost(
                source="test",
                url=f"https://example.test/salary/{prefix}-{i}",
                title_raw=f"Senior Accountant {prefix} {i}",
                title_norm_id=title_norm_id,
                seniority=seniority,
                salary_min=value,
                salary_max=value,
                currency="KES",
                first_seen=datetime(2026, 6, 1),
                last_seen=datetime(2026, 6, 1),
                is_active=True,
            )
        )
    db.add_all(jobs)
    return jobs


def _finance_title_norm(db):
    title_norm = TitleNorm(family="finance", canonical_title="Accountant", aliases={})
    db.add(title_norm)
    db.flush()
    return title_norm


def test_estimate_uses_stored_rows_for_role_and_seniority(db_session_factory):
    db = db_session_factory()
    title_norm = _finance_title_norm(db)
    _add_jobs(db, title_norm.id, 10, 300000, 10000)
    # A low-salary role in another family, to prove the group filter works.
    other = TitleNorm(family="technology", canonical_title="Developer", aliases={})
    db.add(other)
    db.flush()
    _add_jobs(db, other.id, 10, 80000, 1000, prefix="tech")
    db.commit()

    estimate = salary_service.estimate_salary_range(
        title="Senior Accountant",
        seniority="senior",
        location_text="Nairobi, Kenya",
        db=db,
    )

    assert estimate["method"] == "market_data"
    assert estimate["sample_size"] == 10
    assert estimate["low_confidence"] is False
    assert estimate["confidence"] > 0.5
    assert estimate["min"] < estimate["max"]
    # Ten values from 300k to 390k: p25=322.5k, p75=367.5k.
    assert estimate["min"] == 322500
    assert estimate["max"] == 367500
    db.close()


def test_estimate_moves_when_salary_rows_change(db_session_factory):
    db = db_session_factory()
    title_norm = _finance_title_norm(db)
    _add_jobs(db, title_norm.id, 10, 300000, 10000, prefix="low")
    db.commit()

    before = salary_service.estimate_salary_range(
        title="Senior Accountant",
        seniority="senior",
        location_text="Nairobi, Kenya",
        db=db,
    )

    _add_jobs(db, title_norm.id, 20, 700000, 10000, prefix="high")
    db.commit()

    after = salary_service.estimate_salary_range(
        title="Senior Accountant",
        seniority="senior",
        location_text="Nairobi, Kenya",
        db=db,
    )

    assert after["sample_size"] == 30
    assert after["min"] > before["max"]
    assert after["median"] > before["median"]
    db.close()


def test_small_sample_role_is_low_confidence_and_shrunk(db_session_factory):
    db = db_session_factory()
    finance = _finance_title_norm(db)
    _add_jobs(db, finance.id, 10, 300000, 10000, prefix="finance")

    tech = TitleNorm(family="technology", canonical_title="Developer", aliases={})
    db.add(tech)
    db.flush()
    # Only two rows for this role: 100k and 150k.
    _add_jobs(db, tech.id, 1, 100000, 0, prefix="small-low")
    _add_jobs(db, tech.id, 1, 150000, 0, prefix="small-high")
    db.commit()

    estimate = salary_service.estimate_salary_range(
        title="Senior Software Developer",
        seniority="senior",
        location_text="Nairobi, Kenya",
        db=db,
    )

    assert estimate["method"] == "role_seniority_shrunk"
    assert estimate["sample_size"] == 2
    assert estimate["low_confidence"] is True
    assert estimate["confidence"] < 0.5
    # Raw group band is 112.5k to 137.5k; the global median is ~335k.
    # Shrinkage pulls the band toward the global median.
    assert estimate["min"] > 137500
    assert estimate["max"] > estimate["min"]
    assert estimate["max"] < 335000
    db.close()


def test_estimate_falls_back_to_heuristic_with_no_salary_rows(db_session_factory):
    db = db_session_factory()

    estimate = salary_service.estimate_salary_range(
        title="Senior Accountant",
        seniority="senior",
        location_text="Nairobi, Kenya",
        db=db,
    )

    assert estimate["method"] == "heuristic"
    assert estimate["sample_size"] == 0
    assert estimate["low_confidence"] is True
    assert estimate["min"] > 0
    assert estimate["max"] > estimate["min"]
    db.close()


def test_build_salary_fields_reports_sample_size_and_interval(db_session_factory):
    db = db_session_factory()
    title_norm = _finance_title_norm(db)
    _add_jobs(db, title_norm.id, 10, 300000, 10000, prefix="seed")
    db.commit()

    market = salary_service.load_market_sample(db)
    unposted_job = JobPost(
        source="test",
        url="https://example.test/salary/unposted",
        title_raw="Senior Accountant",
        title_norm_id=title_norm.id,
        seniority="senior",
        currency="KES",
    )

    fields = build_salary_fields(
        unposted_job, None, role_family="finance", market=market
    )

    assert fields["salary_estimated"] is True
    assert fields["salary_sample_size"] == 10
    assert fields["salary_confidence"] > 0.5
    assert fields["salary_range"] == "KES 322,500 - 367,500"

    posted_job = JobPost(
        source="test",
        url="https://example.test/salary/posted",
        title_raw="Senior Accountant",
        title_norm_id=title_norm.id,
        seniority="senior",
        salary_min=250000,
        salary_max=350000,
        currency="KES",
    )
    posted_fields = build_salary_fields(
        posted_job, None, role_family="finance", market=market
    )
    assert posted_fields["salary_estimated"] is False
    assert posted_fields["salary_sample_size"] is None
    db.close()


def test_search_jobs_result_includes_salary_sample_size(db_session_factory):
    db = db_session_factory()
    title_norm = _finance_title_norm(db)
    _add_jobs(db, title_norm.id, 10, 300000, 10000, prefix="seed")
    # One open job with no posted salary: the card must show the data estimate.
    db.add(
        JobPost(
            source="test",
            url="https://example.test/salary/target",
            title_raw="Senior Accountant Target",
            title_norm_id=title_norm.id,
            seniority="senior",
            currency="KES",
            first_seen=datetime(2026, 6, 1),
            last_seen=datetime(2026, 6, 1),
            is_active=True,
        )
    )
    db.commit()

    payload = search_jobs(db, q="accountant", limit=20, offset=0)
    results = payload["results"]
    result = next(
        item for item in results if item["title"] == "Senior Accountant Target"
    )
    assert result["salary_estimated"] is True
    assert result["salary_sample_size"] == 10
    assert result["salary_range"] == "KES 322,500 - 367,500"
    assert result["salary_confidence"] > 0.5
    db.close()
