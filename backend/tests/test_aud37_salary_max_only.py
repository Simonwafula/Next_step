"""AUD-37: max-only salary postings count as evidence; midpoints use both bounds."""

from datetime import datetime

from app.db.models import JobPost, TitleNorm
from app.services.salary_service import SalaryService, _salary_value


def _seed(db, rows):
    title_norm = TitleNorm(family="finance", canonical_title="Accountant", aliases={})
    db.add(title_norm)
    db.flush()
    for i, (smin, smax) in enumerate(rows):
        db.add(
            JobPost(
                source="test",
                url=f"https://example.test/salary-max/{i}",
                title_raw=f"Senior Accountant {i}",
                title_norm_id=title_norm.id,
                seniority="senior",
                salary_min=smin,
                salary_max=smax,
                currency="KES",
                first_seen=datetime(2026, 6, 1),
                last_seen=datetime(2026, 6, 1),
                is_active=True,
            )
        )
    db.commit()


def test_value_uses_midpoint_or_the_stored_bound():
    assert _salary_value(100.0, 200.0) == 150.0
    assert _salary_value(None, 200.0) == 200.0
    assert _salary_value(100.0, None) == 100.0
    assert _salary_value(None, None) is None


def test_max_only_rows_are_loaded(db_session_factory):
    db = db_session_factory()
    _seed(db, [(None, 300000 + i * 1000) for i in range(10)])
    sample = SalaryService().load_market_sample(db, "KES")
    db.close()

    assert len(sample._rows) == 10
    assert all(value >= 300000 for value in sample.values())
