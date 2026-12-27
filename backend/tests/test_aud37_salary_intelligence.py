"""AUD-37: salary intelligence uses one currency, max-only rows, and persisted events."""

from datetime import datetime

from app.db.models import JobPost, TitleNorm
from app.services.intelligence_products import (
    _record_low_confidence_salary,
    get_salary_confidence_summary,
    get_salary_low_confidence_log,
    get_salary_with_market_context,
)


def _seed(db, rows, family="finance"):
    title_norm = TitleNorm(family=family, canonical_title="Accountant", aliases={})
    db.add(title_norm)
    db.flush()
    for i, (smin, smax, currency) in enumerate(rows):
        db.add(
            JobPost(
                source="test",
                url=f"https://example.test/si/{family}/{currency}/{i}",
                title_raw=f"Accountant {i}",
                title_norm_id=title_norm.id,
                salary_min=smin,
                salary_max=smax,
                currency=currency,
                first_seen=datetime.utcnow(),
                last_seen=datetime.utcnow(),
                is_active=True,
            )
        )
    db.commit()


def test_estimate_uses_one_currency_only(db_session_factory):
    db = db_session_factory()
    _seed(
        db,
        [(50000 + i * 1000, 50000 + i * 1000, "KES") for i in range(12)]
        + [(900000 + i * 1000, 900000 + i * 1000, "USD") for i in range(12)],
    )
    result = get_salary_with_market_context(db, role_family="finance", currency="KES")
    db.close()

    assert result["salary"]["sample_size"] == 12
    assert result["salary"]["currency"] == "KES"
    assert result["salary"]["max"] < 100000


def test_max_only_postings_count_as_salary_evidence(db_session_factory):
    db = db_session_factory()
    _seed(db, [(None, 80000 + i * 1000, "KES") for i in range(12)])
    result = get_salary_with_market_context(db, role_family="finance", currency="KES")
    summary = get_salary_confidence_summary(db)
    db.close()

    assert result["confidence"]["data_source"] == "market_data"
    assert result["salary"]["sample_size"] == 12
    finance = next(
        r for r in summary["by_role_family"] if r["role_family"] == "finance"
    )
    assert finance["postings_with_salary"] == 12


def test_low_confidence_events_persist_across_sessions(db_session_factory):
    db = db_session_factory()
    _record_low_confidence_salary(db, "finance", "Nairobi", "senior", 0.2)
    db.close()

    fresh = db_session_factory()
    entries = get_salary_low_confidence_log(fresh, limit=10)
    fresh.close()

    assert len(entries) == 1
    assert entries[0]["role_family"] == "finance"
    assert entries[0]["confidence_score"] == 0.2
